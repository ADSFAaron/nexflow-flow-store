"""Turn a "Submit a flow" issue into the files of a pull request.

    schema   work out which store the flow belongs to, as step outputs: the folder it goes in and
             the NexFlow commit whose tools check it
    prepare  read the issue body from $ISSUE_BODY, write the flow into a copy of the store,
             and record what happened in <out>/info.json
    comment  combine info.json with the validation report into the issue comment

The issue body is untrusted. It reaches this script only through an environment variable, never
through `${{ }}` in a shell line, and nothing in it is ever executed: it is parsed as Markdown
sections and JSON, and the one value that becomes a path (the slug) must match the slug pattern
first.

Run with `python3 -I`, from the default branch's checkout.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys

SLUG = re.compile(r"^[a-z0-9-]{3,50}$")
LANGUAGES = ["en", "zh-TW", "zh-CN", "ja"]
MAX_BODY = 200_000
SHA = re.compile(r"^[0-9a-f]{40}$")

# The flow formats taken as submissions: where such a flow lives, and which file under .github/ pins
# the tools that read it. Schema 1 (NexFlow 1.x) is closed: its tools no longer get rule fixes.
STORES = {
    2: ("v2/flows", "nexflow-tools-v2.ref"),
}

# Labels in .github/ISSUE_TEMPLATE/submit-flow.yml. Keep them in step.
FIELD_SLUG = "Slug"
FIELD_LANGUAGE = "Language"
FIELD_TITLE = "Title"
FIELD_DESCRIPTION = "Description"
FIELD_CHANGELOG = "What changed"
FIELD_TAGS = "Tags"
FIELD_FLOW = "Flow"

NO_RESPONSE = "_No response_"


def sections(body):
    """Issue forms render each field as `### Label` followed by its value."""
    found = {}
    current = None
    lines = []
    for line in body.splitlines():
        if line.startswith("### "):
            if current is not None:
                found[current] = "\n".join(lines).strip()
            current = line[4:].strip()
            lines = []
        elif current is not None:
            lines.append(line)
    if current is not None:
        found[current] = "\n".join(lines).strip()
    return {k: ("" if v == NO_RESPONSE else v) for k, v in found.items()}


def unfence(text):
    """A `render: json` textarea arrives wrapped in a code fence."""
    m = re.match(r"^```[a-zA-Z]*\n(.*)\n```$", text.strip(), re.S)
    return m.group(1) if m else text


def tool_error(output):
    """The tool's reason, as inline code. It can quote the submitted file, and the bot must not post
    a stranger's links or mentions as its own: Markdown inside a code span does nothing."""
    lines = output.strip().splitlines()
    if not lines:
        return ""
    # Only the first line: the ones after it repeat the input.
    reason = re.sub(r"[^\S ]|[\x00-\x1f\x7f\u200b-\u200f\u2028-\u202e\u2066-\u2069]", " ", lines[0])
    reason = reason.removeprefix("error: ").replace("`", "'").strip()[:300]
    return f"`{reason}`" if reason else ""


def write_json(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")


def read_flow(fields):
    """The Flow field as an object, or why it could not be read: (data, error)."""
    raw = unfence(fields.get(FIELD_FLOW, ""))
    if not raw.strip():
        return None, "The **Flow** field is empty. Paste the flow file exported from NexFlow."
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        return None, (f"The **Flow** field is not valid JSON ({e.msg}, line {e.lineno}). "
                      "Paste the whole exported file, unchanged.")
    except (ValueError, RecursionError):
        return None, "The **Flow** field exceeds the supported JSON limits."
    if not isinstance(data, dict):
        return None, "The **Flow** field must be a JSON object."
    return data, None


def is_package(data):
    """A submission package from the app's "Submit to the store": already in store form."""
    return isinstance(data.get("meta"), dict) and isinstance(data.get("flow"), dict)


def works_the_screen(data):
    """A flow with steps that look for something on the screen names the apps it may act in."""
    execution = data.get("execution")
    return isinstance(execution, dict) and bool(execution.get("allowed_packages"))


def schema_of(data):
    """The flow's format, or None when it is not one the store takes."""
    version = (data["flow"] if is_package(data) else data).get("schema_version")
    return version if type(version) is int and version in STORES else None


def schema(args):
    """Prints step outputs. A flow that cannot be read gets the newest store; prepare says why."""
    body = os.environ.get("ISSUE_BODY", "")
    data, _ = read_flow(sections(body)) if len(body) <= MAX_BODY else (None, None)
    flows_dir, ref_file = STORES[(data and schema_of(data)) or max(STORES)]
    with open(os.path.join(args.store, ".github", ref_file), encoding="utf-8") as f:
        ref = f.read().strip()
    if not SHA.fullmatch(ref):
        print(f"::error file=.github/{ref_file}::must hold one full 40-character commit SHA", file=sys.stderr)
        return 1
    print(f"flows-dir={flows_dir}")
    print(f"ref={ref}")
    return 0


def copy_store(store, candidate, flows_dir):
    """What validate needs to check the flow against, laid out as one store: `flows/` and the lists."""
    if os.path.exists(candidate):
        shutil.rmtree(candidate)
    os.makedirs(candidate)
    for name in ("revoked.json", "featured.json", "maintainers.json"):
        src = os.path.join(store, name)
        if os.path.isfile(src):
            shutil.copy(src, os.path.join(candidate, name))
    flows = os.path.join(store, flows_dir)
    if os.path.isdir(flows):
        shutil.copytree(flows, os.path.join(candidate, "flows"))
    os.makedirs(os.path.join(candidate, "flows"), exist_ok=True)


def previous_version(store, flows_dir, slug):
    try:
        with open(os.path.join(store, flows_dir, slug, "meta.json"), encoding="utf-8") as f:
            version = json.load(f).get("version")
            return version if isinstance(version, int) else None
    except (OSError, ValueError):
        return None


def set_changelog(meta, fields):
    """For an update: what the form says changed, in the form's language if the flow is written in it."""
    text = fields.get(FIELD_CHANGELOG, "").strip()
    languages = meta.get("languages")
    if not text or not isinstance(languages, dict) or not languages:
        return
    language = fields.get(FIELD_LANGUAGE, "").strip()
    meta["changelog"] = {language if language in languages else next(iter(languages)): text}


def prepare(args):
    info = {"slug": None, "kind": None, "update": False, "personal_keys": [], "error": None}

    def fail(message):
        info["error"] = message
        write_json(os.path.join(args.out, "info.json"), info)
        return 0

    body = os.environ.get("ISSUE_BODY", "")
    if len(body) > MAX_BODY:
        return fail("The issue is too long to be a flow.")
    fields = sections(body)
    data, error = read_flow(fields)
    if error:
        return fail(error)
    package = is_package(data)
    if not package and not ("triggers" in data and "actions" in data):
        return fail("The **Flow** field is neither a NexFlow flow file nor a store submission package.")
    version = schema_of(data)
    if version is None:
        written = (data["flow"] if package else data).get("schema_version")
        if type(written) is int and written == 1:
            return fail("The store no longer takes flows from NexFlow 1.x. Submissions reopen with NexFlow 2.0: "
                        "once it is out, export the flow again from it and paste the new file.")
        return fail("The store does not take this flow's format (`schema_version`). "
                    "Update NexFlow, export the flow again, and paste the new file.")
    flows_dir, _ = STORES[version]
    if not package and works_the_screen(data):
        # Only its author can tell a button's name from a contact's, and the form has nowhere to say.
        return fail("This flow finds things on the screen, so it holds text from your phone, which may include "
                    "names or accounts. Submit it from NexFlow instead: open the flow's menu and choose "
                    "**Submit to the store**, where you decide about each text. What you pasted here is already "
                    "public; edit the issue and remove it.")

    copy_store(args.store, args.candidate, flows_dir)

    if package:
        info["kind"] = "package"
        slug = data["meta"].get("slug")
        if not isinstance(slug, str) or not SLUG.fullmatch(slug):
            return fail("The package's slug must be 3–50 lowercase letters, digits or hyphens.")
        info["slug"] = slug
        folder = os.path.join(args.candidate, "flows", slug)
        info["update"] = os.path.isdir(folder)
        shutil.rmtree(folder, ignore_errors=True)
        meta = data["meta"]
        # The app cannot see the store, so it always writes version 1, also for an update.
        before = previous_version(args.store, flows_dir, slug)
        if before is not None:
            if type(meta.get("version")) is int and meta["version"] <= before:
                meta["version"] = before + 1
            set_changelog(meta, fields)
        write_json(os.path.join(folder, "flow.json"), data["flow"])
        write_json(os.path.join(folder, "meta.json"), meta)
    else:
        # An ordinary .flow export: the form says what to call it.
        info["kind"] = "export"
        slug = fields.get(FIELD_SLUG, "").strip()
        if not SLUG.fullmatch(slug):
            return fail("**Slug** must be 3–50 lowercase letters, digits or hyphens, such as `quiet-at-night`.")
        info["slug"] = slug
        language = fields.get(FIELD_LANGUAGE, "").strip()
        if language not in LANGUAGES:
            return fail(f"**Language** must be one of {', '.join(LANGUAGES)}.")
        title = fields.get(FIELD_TITLE, "").strip()
        if not title:
            return fail("**Title** is required.")

        folder = os.path.join(args.candidate, "flows", slug)
        info["update"] = os.path.isdir(folder)
        shutil.rmtree(folder, ignore_errors=True)
        export = os.path.join(args.out, "export.flow")
        write_json(export, data)
        setup = os.path.join(args.out, "setup.json")
        run = subprocess.run(
            [args.tools, "from-export", "--export", export, "--slug", slug, "--lang", language,
             "--repo", args.candidate, "--json", setup],
            capture_output=True, text=True,
        )
        if run.returncode != 0:
            reason = tool_error(run.stdout)
            return fail(f"The flow file could not be read: {reason}" if reason else "The flow file could not be read.")
        with open(setup, encoding="utf-8") as f:
            info["personal_keys"] = sorted({s["target"]["key"] for s in json.load(f)})

        meta_path = os.path.join(folder, "meta.json")
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)
        meta["languages"] = {language: {"title": title, "description": fields.get(FIELD_DESCRIPTION, "").strip()}}
        tags = [t.strip().lower() for t in fields.get(FIELD_TAGS, "").split(",") if t.strip()]
        if tags:
            meta["tags"] = tags
        before = previous_version(args.store, flows_dir, slug)
        if before is not None:
            meta["version"] = before + 1
            set_changelog(meta, fields)
        write_json(meta_path, meta)

    write_json(os.path.join(args.out, "info.json"), info)
    return 0


def comment(args):
    with open(args.info, encoding="utf-8") as f:
        info = json.load(f)
    report = ""
    if args.report and os.path.exists(args.report):
        with open(args.report, encoding="utf-8") as f:
            report = f.read()

    out = ["<!-- flow-store-submission -->"]
    if info.get("error"):
        out.append("### ❌ This submission could not be read")
        out.append("")
        out.append(info["error"])
        out.append("")
        out.append("Edit the issue to fix it; the check runs again on every edit.")
        return print("\n".join(out))

    personal = info.get("personal_keys") or []
    if personal or "personal data" in report:
        out.append("> [!WARNING]")
        out.append("> **This issue is public, and the flow you pasted contains personal values**" +
                   (" (" + ", ".join(f"`{k}`" for k in personal) + ")" if personal else "") + ".")
        out.append("> The pull request leaves them out and asks for them at install time instead, "
                   "but they are still visible here. Edit the issue and remove them, and treat them "
                   "as already seen (for example, change a token).")
        out.append("")

    if "meta.json changelog: s" in report:
        out.append(f"This updates a published flow. Edit the issue and use the **{FIELD_CHANGELOG}** field to say "
                   "what is different, so people who installed it can decide whether to update.")
        out.append("")

    out.append(report.replace("<!-- flow-store-validate -->", "").strip())
    out.append("")
    if args.ok == "true":
        verb = "update" if info.get("update") else "add"
        out.append(f"A pull request to {verb} `{info['slug']}` will open shortly. "
                   "A maintainer reviews it before it reaches the store.")
    else:
        out.append("No pull request was opened. Edit the issue to fix the problems; "
                   "the check runs again on every edit.")
    print("\n".join(out))


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("schema")
    s.add_argument("--store", required=True)
    a = sub.add_parser("prepare")
    a.add_argument("--store", required=True)
    a.add_argument("--candidate", required=True)
    a.add_argument("--tools", required=True)
    a.add_argument("--out", required=True)
    c = sub.add_parser("comment")
    c.add_argument("--info", required=True)
    c.add_argument("--report")
    c.add_argument("--ok", default="false")
    args = p.parse_args()
    sys.exit({"schema": schema, "prepare": prepare, "comment": comment}[args.command](args))


if __name__ == "__main__":
    main()
