"""Render the localized public site from the validated store index and bundles."""

import argparse
import json
import posixpath
import shutil
import sys
from html import escape
from pathlib import Path
from string import Template
from urllib.parse import quote, urlencode, urljoin, urlsplit

# `python3 -I` leaves the script's own folder off the path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import flow_steps  # noqa: E402


DEFAULT_LOCALE = "zh-TW"
PLAY_URL = "https://play.google.com/store/apps/details?id=com.adsf.nexflow"
APK_URL = "https://github.com/ADSFAaron/NexFlow/releases/latest"
APP_REPO = "https://github.com/ADSFAaron/NexFlow"
STORE_REPO = "https://github.com/ADSFAaron/nexflow-flow-store"
SITE_URL = "https://adsfaaron.github.io/nexflow-flow-store/"
# The first NexFlow with the store in it. A flow may run on older ones, but cannot be installed there.
STORE_SINCE = "1.9.0"
CATEGORIES = {
    "routine": {"sleep", "morning"},
    "power": {"battery", "charging"},
    "connection": {"home", "wifi", "bluetooth", "nfc"},
    "audio": {"audio", "headphones", "sound", "media"},
}
FLAVOR_LABELS = {"github": "GitHub APK", "play": "Google Play"}
PAGE_SCRIPTS = {
    "catalog": "catalog.js",
    "portal": "carousel.js",
    "detail": "detail.js",
    "guide": "guide.js",
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def path_for(locale, name):
    return name if locale == DEFAULT_LOCALE else f"{locale}/{name}"


def relative_to(page, target):
    return posixpath.relpath(target, posixpath.dirname(page) or ".")


def flow_path(flow):
    return f'flows/{quote(flow["slug"], safe="")}.html'


def localized(values, locale):
    for candidate in (locale, "en", DEFAULT_LOCALE, *values):
        if candidate in values:
            value = values[candidate]
            # A flow may go without a description, and the index then leaves the key out.
            return candidate, {"description": "", **value} if isinstance(value, dict) else value
    raise ValueError("Missing localized flow content")


def category_for(flow):
    tags = set(flow["tags"])
    return next((category for category, group in CATEGORIES.items() if group & tags), "other")


def flow_item(flow, locale, copy, page, heading):
    lang, text = localized(flow["languages"], locale)
    href = relative_to(page, path_for(locale, flow_path(flow)))
    category = category_for(flow)
    search = escape(" ".join((flow["slug"], copy[category], *flow["tags"], text["description"])))
    description, separator, _ = text["description"].partition("。")
    if not separator:
        description, separator, _ = description.partition(". ")
        separator = separator.strip()
    return f"""<li data-category="{category}" data-search="{search}">
  <a href="{escape(href)}" data-flow-slug="{escape(flow["slug"])}">
    <span class="flow-tag">{escape(copy[category])}</span>
    <{heading} lang="{escape(lang)}">{escape(text["title"])}</{heading}>
    <p class="flow-desc" lang="{escape(lang)}">{escape(description + separator)}</p>
  </a>
</li>"""


def flow_list(flows, locale, copy, page, layout):
    if not flows:
        return f'<p class="empty">{escape(copy["empty"])}</p>'
    # The catalog lists flows right under the page's title; elsewhere they have a section title above.
    heading = "h2" if layout == "flow-list" else "h3"
    items = "\n".join(flow_item(flow, locale, copy, page, heading) for flow in flows)
    return f'<ul class="{layout}">\n{items}\n</ul>'


def version_order(version):
    return [int(part) if part.isdigit() else 0 for part in version.split(".")]


def plain_steps(flow, copy, describer):
    """What the flow does in words: when, only if, then."""
    triggers = [(0, True, describer.sentence("trigger", step)) for step in flow["triggers"]]
    conditions = [(0, True, describer.sentence("condition", step)) for step in flow.get("conditions", [])]
    when = copy["manual_when"]
    if len(triggers) > 1:
        when = copy["triggers_all" if flow["trigger_logic"] == "ALL" else "triggers_any"]
    output = []
    texts = []
    for heading, steps, tag in (
        (when, triggers, "ul"),
        (copy["conditions"], conditions, "ul"),
        (copy["manual_then"], list(describer.actions(flow)), "ol"),
        (copy["variables"], [(0, True, text) for text in flow_steps.variables(flow, describer)], "ul"),
    ):
        if not steps:
            continue
        entries = []
        for depth, enabled, text in steps:
            texts.append(text)
            if not enabled:
                text += f' ({copy["disabled"]})'
            nested = f' class="depth-{min(depth, 3)}"' if depth else ""
            entries.append(f"<li{nested}>{escape(text)}</li>")
        output.append(f'<h3>{escape(heading)}</h3><{tag}>{"".join(entries)}</{tag}>')
    if any("{{" in text for text in texts):
        output.append(f'<p class="steps-note">{escape(copy["steps_variables"])}</p>')
    return "\n".join(output)


def setup_fields(meta, flow, locale, copy, describer):
    """The labels of what the user fills in, and for an optional one what leaving it blank means."""
    types = {(kind, step["id"]): step["type"]
             for kind in ("trigger", "condition", "action") for step in flow.get(f"{kind}s", [])}
    entries = []
    for field in meta.get("setup", []):
        lang, label = localized(field["label"], locale)
        note = ""
        if field.get("optional"):
            target = field["target"]
            blank = describer.when_blank(types.get((target["kind"], target["item"]), ""), target["key"])
            note = copy["setup_optional_blank"].format(meaning=blank) if blank else copy["setup_optional"]
        entries.append(f'<span lang="{escape(lang)}">{escape(label)}</span>{escape(note)}')
    return "<br>".join(entries)


def technical_steps(flow, copy):
    triggers = "triggers_all" if flow["trigger_logic"] == "ALL" else "triggers_any"
    groups = (
        (triggers, flow["triggers"], "ul"),
        ("conditions", flow.get("conditions", []), "ul"),
        ("actions", sorted(flow["actions"], key=lambda action: action["order"]), "ol"),
    )
    output = []
    for heading, steps, tag in groups:
        if not steps:
            continue
        entries = []
        for step in steps:
            state = ""
            if not step.get("enabled", True):
                state = f' <span>({escape(copy["disabled"])})</span>'
            if step.get("negate"):
                state = f' <span>({escape(copy["negated"])})</span>'
            settings = escape(json.dumps(step["config"], ensure_ascii=False))
            entries.append(f'<li><code>{escape(step["type"])}</code>{state}<br><code>{settings}</code></li>')
        output.append(f'<h3>{escape(copy[heading])}</h3><{tag}>{"".join(entries)}</{tag}>')
    return "\n".join(output)


def flow_details(entry, bundle, locale, copy, words, page, flows_dir):
    lang, text = localized(entry["languages"], locale)
    meta, flow = bundle["meta"], bundle["flow"]
    describer = flow_steps.Describer(words, {
        (field["target"]["kind"], field["target"]["item"], field["target"]["key"]): localized(field["label"], locale)[1]
        for field in meta.get("setup", [])
    })
    setup = setup_fields(meta, flow, locale, copy, describer)
    permissions = [copy[f"perm_{name}"] for name in flow_steps.permissions(flow, describer.setup)]
    hosts = flow_steps.websites(flow, describer)
    websites = ""
    if hosts:
        names = "<br>".join(escape(host) for host in hosts)
        websites = f'<div><dt>{escape(copy["websites"])}</dt><dd>{names}</dd></div>'
    screen = ""
    if flow_steps.looks_at_screen(flow):
        apps = flow_steps.screen_apps(flow)
        notes = [copy["screen_apps"].format(apps=", ".join(apps))]
        if any(app == flow_steps.SETTINGS_APP or app.startswith(flow_steps.SETTINGS_APP + ".") for app in apps):
            notes.append(copy["screen_settings"])
        if any(step["type"] != "MANUAL" for step in flow["triggers"]):
            notes.append(copy["screen_by_itself"])
        tested = meta.get("tested_on") or {}
        phone = " · ".join(filter(None, (tested.get("language"), tested.get("android") and f"Android {tested['android']}",
                                         tested.get("brand"))))
        if phone:
            notes.append(copy["screen_tested"].format(phone=flow_steps.clean(phone)))
        screen = f'<div><dt>{escape(copy["screen"])}</dt><dd>{"<br>".join(map(escape, notes))}</dd></div>'
    min_version = max(entry["min_app_version"], STORE_SINCE, key=version_order)
    builds = " / ".join(FLAVOR_LABELS.get(flavor, flavor) for flavor in entry["flavors"])
    compatibility = copy["compatibility_text"].format(version=min_version, flavors=builds) if builds else copy["no_compatible"]
    risks = " · ".join(copy.get(risk, risk) for risk in entry["risks"])
    author = ""
    if entry["author"] != "unknown":
        name = escape(entry["author"])
        author_url = f'https://github.com/{quote(entry["author"], safe="")}'
        author = f'<div><dt>{escape(copy["author"])}</dt><dd><a href="{author_url}">{name}</a></dd></div>'
    official = ""
    if entry.get("official"):
        official = f'<div><dt>{escape(copy["publisher"])}</dt><dd>{escape(copy["official"])}</dd></div>'
    changelog = ""
    changes = {code: change for code, change in bundle["meta"].get("changelog", {}).items() if change.strip()}
    if changes:
        change_lang, change = localized(changes, locale)
        changelog = (f'<div><dt>{escape(copy["changelog_label"])}</dt>'
                     f'<dd lang="{escape(change_lang)}">{escape(change)}</dd></div>')
    slug = quote(entry["slug"], safe="")
    report_query = urlencode({"template": "report-flow.yml", "slug": entry["slug"], "version": entry["version"]})
    values = {
        "category": copy[category_for(entry)],
        "flow_locale": lang,
        "flow_title": text["title"],
        "flow_description": text["description"],
        "compatibility_text": compatibility,
        "risk_values": risks or copy["no_risks"],
        "version": str(entry["version"]),
        "bundle": relative_to(page, entry["bundle"]),
        "sha": entry["sha256"],
        "flow_source": f"{STORE_REPO}/tree/master/{flows_dir}/{slug}",
        "report": f"{STORE_REPO}/issues/new?{report_query}",
    }
    return {
        **{key: escape(value) for key, value in values.items()},
        "setup_values": setup or escape(copy["no_setup"]),
        "permission_values": "<br>".join(map(escape, permissions)) or escape(copy["no_permissions"]),
        "websites": websites,
        "screen": screen,
        "plain_steps": plain_steps(flow, copy, describer),
        "changelog": changelog,
        "author": author,
        "official": official,
        "technical_steps": technical_steps(flow, copy),
    }


def discovery_tags(site_url, page, locales, name, listed):
    """What search engines and link previews need to know: the page's address, and its other languages'."""
    if not listed:
        return '<meta name="robots" content="noindex">'
    def address(target):
        return escape(urljoin(site_url, target.removesuffix("index.html")))
    links = [(f'hreflang="{escape(code)}"', path_for(code, name)) for code in locales]
    links.append(('hreflang="x-default"', path_for(DEFAULT_LOCALE, name)))
    return "\n  ".join((
        f'<link rel="canonical" href="{address(page)}">',
        f'<meta property="og:url" content="{address(page)}">',
        *(f'<link rel="alternate" {code} href="{address(target)}">' for code, target in links),
    ))


def render_page(site, templates, translations, locale, name, kind, title, description, extras, site_url, listed):
    copy = translations[locale]
    page = path_for(locale, name)

    def link(target):
        # The 404 page is served at whatever address was missing, so nothing on it can be relative.
        return urlsplit(site_url).path + target if kind == "404" else relative_to(page, target)

    home = link(path_for(locale, "index.html"))
    assets = link("assets")
    scripts = [PAGE_SCRIPTS[kind]] if kind in PAGE_SCRIPTS else []
    if kind in ("catalog", "detail"):
        scripts.append("flow-transition.js")
    language_links = []
    for code, strings in translations.items():
        href = escape(link(path_for(code, "index.html" if kind == "404" else name)))
        language_code = escape(code)
        label = escape(strings["language"])
        current = ' aria-current="page"' if code == locale else ""
        language_links.append(
            f'<li><a href="{href}" lang="{language_code}" hreflang="{language_code}"{current}>{label}</a></li>'
        )
    policy_language = "" if locale.startswith("zh") else ".en"
    values = {
        **{key: escape(value) for key, value in copy.items()},
        "locale": escape(locale),
        "title": escape(title),
        "description": escape(description),
        "screenshot_suffix": "" if locale.startswith("zh") else "-en",
        "home": escape(home),
        "catalog": escape(link(path_for(locale, "catalog.html"))),
        "catalog_current": 'aria-current="page"' if kind == "catalog" else "",
        "features_url": escape(link(path_for(locale, "features.html"))),
        "features_current": 'aria-current="page"' if kind == "features" else "",
        "start": escape(link(path_for(locale, "guide.html"))),
        "guide_current": 'aria-current="page"' if kind == "guide" else "",
        "assets": escape(assets),
        "play_url": PLAY_URL,
        "apk_url": APK_URL,
        "privacy_url": f"{APP_REPO}/blob/master/PRIVACY{policy_language}.md",
        "terms_url": f"{APP_REPO}/blob/master/TERMS{policy_language}.md",
        "share_image": escape(urljoin(site_url, "assets/app-icon.jpg")),
        "language_links": "\n".join(language_links),
        "discovery": discovery_tags(site_url, page, translations, name, listed and kind != "404"),
        "script": "\n".join(f'<script src="{escape(assets)}/{script}" defer></script>' for script in scripts),
        **extras,
    }
    content = templates[kind].substitute(values)
    output = site / page
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(templates["base"].substitute(values, content=content), encoding="utf-8")


def read_translations(folder):
    """One JSON file per language, the default language first, all with the same keys."""
    translations = {path.stem: read_json(path) for path in sorted(folder.glob("*.json"))}
    translations = {DEFAULT_LOCALE: translations.pop(DEFAULT_LOCALE), **translations}
    required = translations[DEFAULT_LOCALE].keys()
    for locale, copy in translations.items():
        if copy.keys() != required:
            raise ValueError(f"Translation keys differ from {DEFAULT_LOCALE} in {folder.name}/{locale}")
    return translations


def render(site, web, flows_dir="flows", site_url=SITE_URL, listed=True):
    """@param listed whether search engines should list the site."""
    templates = {
        kind: Template((web / f"{kind}.html").read_text(encoding="utf-8"))
        for kind in ("base", "portal", "catalog", "detail", "guide", "features", "404")
    }
    translations = read_translations(web / "locales")
    step_words = read_translations(web / "steps")
    if step_words.keys() != translations.keys():
        raise ValueError("web/steps and web/locales must have the same languages")
    index = read_json(site / "index.json")
    by_slug = {flow["slug"]: flow for flow in index["flows"]}
    featured = list(dict.fromkeys(slug for slug in index.get("featured", []) if slug in by_slug))
    flows = [by_slug[slug] for slug in (*featured, *sorted(by_slug.keys() - set(featured)))]
    bundles = {flow["slug"]: read_json(site / flow["bundle"]) for flow in flows}
    categories = {category_for(flow) for flow in flows}

    pages = []

    def write(locale, name, *rest):
        render_page(site, templates, translations, locale, name, *rest, site_url, listed)
        pages.append(path_for(locale, name))

    shutil.copytree(web / "assets", site / "assets", dirs_exist_ok=True)
    for locale, copy in translations.items():
        home = path_for(locale, "index.html")
        highlights = [by_slug[slug] for slug in featured[:3]] or flows[:3]
        write(locale, "index.html", "portal",
              f"NexFlow — {copy['platform']}", copy["intro"], {
                  "listing": flow_list(highlights, locale, copy, home, "cards"),
              })

        write(locale, "guide.html", "guide",
              f"{copy['getting_started']} — NexFlow", copy["guide_intro"], {})

        write(locale, "features.html", "features",
              f"{copy['features_nav']} — NexFlow", copy["features_intro"], {})

        catalog = path_for(locale, "catalog.html")
        filters = []
        for category in ("all", *CATEGORIES, "other"):
            if category != "all" and category not in categories:
                continue
            pressed = "true" if category == "all" else "false"
            filters.append(
                f'<button type="button" data-filter="{category}" aria-pressed="{pressed}">{escape(copy[category])}</button>'
            )
        count_key = "results_one" if len(flows) == 1 else "results_count"
        write(locale, "catalog.html", "catalog",
              f"{copy['store']} — NexFlow", copy["catalog_intro"], {
                  "filters": "\n".join(filters),
                  "initial_count": escape(copy[count_key].format(count=len(flows))),
                  "listing": flow_list(flows, locale, copy, catalog, "flow-list"),
              })

        for flow in flows:
            _, text = localized(flow["languages"], locale)
            name = flow_path(flow)
            details = flow_details(flow, bundles[flow["slug"]], locale, copy, step_words[locale],
                                   path_for(locale, name), flows_dir)
            write(locale, name, "detail",
                  f"{text['title']} — NexFlow", text["description"], details)

    if listed:
        addresses = "\n".join(f"<url><loc>{escape(urljoin(site_url, page.removesuffix('index.html')))}</loc></url>"
                              for page in pages)
        (site / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{addresses}\n</urlset>\n', encoding="utf-8")

    # One page for every language: nothing says which one the visitor of a missing address reads.
    messages = "\n  ".join(
        f'<p lang="{escape(code)}">{escape(copy["not_found"])} '
        f'<a href="{escape(urlsplit(site_url).path + path_for(code, "catalog.html"))}">{escape(copy["browse"])}</a></p>'
        for code, copy in translations.items())
    copy = translations[DEFAULT_LOCALE]
    write(DEFAULT_LOCALE, "404.html", "404", "404 — NexFlow", copy["not_found"], {"messages": messages})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, required=True, help="Generated flow-store-tools output")
    parser.add_argument("--web", type=Path, required=True, help="Directory containing templates, locales, and assets")
    parser.add_argument("--flows-dir", default="flows", help="Where the flows live in the repository, for source links")
    parser.add_argument("--url", default=SITE_URL, help="Where the site is served, ending in a slash")
    parser.add_argument("--unlisted", action="store_true", help="Ask search engines not to list these pages")
    args = parser.parse_args()
    render(args.site, args.web, args.flows_dir, args.url, not args.unlisted)
