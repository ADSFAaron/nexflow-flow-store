"""Say in plain words what a flow does, which permissions it needs, and which websites it uses.

The words are in web/steps/<locale>.json, one flat file per language. A key is a step's type and then:

    TYPE            the sentence for the step; `{key}` stands for one of its settings
    TYPE.VALUE      the sentence when one of VARIANT_KEYS has this value; it goes before TYPE
    TYPE+key        added after the sentence when that setting is filled in
    TYPE+key.VALUE  the same, only for this value
    TYPE?key        what leaving that setting blank means, such as "any network"
    key=VALUE       the name of one of a setting's fixed values

A type nobody has written words for shows its type name, so a new kind of step never stops a publish;
its settings are still listed under the page's technical details.

Everything here returns plain text written partly by strangers. The caller escapes it.

People decide from this whether to trust a flow, so its author must not be able to hide or dress up
what a step does. Whatever cannot be told for sure is shown as it is written, never left out.
"""

import json
import re

# Settings whose value picks the sentence. All of them hold one of a few fixed values.
VARIANT_KEYS = ("event", "state", "direction", "mode", "repeat", "action", "brightness_unit",
                "duration_unit", "target", "checked")
# Settings that read as part of the sentence. Every other value is the author's own text, in quotes.
UNQUOTED_KEYS = {"level", "volume_percent", "time", "start", "end", "count", "duration_value",
                 "threshold_lux", "radius_m", "method", "url", "tap_url", "path"}
# What a notification does when tapped, and the one setting that then matters.
TAP_KEYS = {"OPEN_URL": "tap_url", "OPEN_APP": "tap_package", "OPEN_SHORTCUT": "tap_shortcut_uri"}

BLOCK_STARTS = {"IF_BLOCK", "REPEAT_BLOCK", "SHOW_MENU"}
BLOCK_BRANCHES = {"ELSE_BLOCK", "MENU_CASE"}
BLOCK_ENDS = {"END_IF", "END_REPEAT", "END_MENU"}

# As FlowPermissionChecker in the app asks for them. Names are `perm_*` in web/locales/.
TRIGGER_PERMISSIONS = {
    "APP_LAUNCH": ("accessibility",),
    "NOTIFICATION_RECEIVED": ("notification_access",),
    "SMS_RECEIVED": ("receive_sms",),
    "INCOMING_CALL": ("phone_state",),
    "GEOFENCE": ("location", "background_location"),
    "WIFI": ("location",),
    "BLUETOOTH": ("bluetooth",),
    "TIME": ("exact_alarm",),
}
ACTION_PERMISSIONS = {
    "SEND_SMS": ("send_sms",),
    "CALL_PHONE": ("call_phone",),
    "NOTIFICATION": ("notifications",),
    "DND_TOGGLE": ("dnd",),
    "BRIGHTNESS_ADJUST": ("write_settings",),
    "SCREENSHOT": ("accessibility",),
    "SIMULATE_TAP": ("accessibility",),
    "SIMULATE_SWIPE": ("accessibility",),
    **{ui: ("accessibility",) for ui in (
        "UI_TAP", "UI_LONG_PRESS", "UI_SET_TEXT", "UI_SET_CHECKED", "UI_SCROLL_TO", "UI_WAIT",
        "UI_ASSERT", "UI_WAIT_FOR_USER", "UI_GLOBAL_ACTION", "UI_GESTURE")},
    "BLUETOOTH_TOGGLE": ("bluetooth",),
    "AIRPLANE_TOGGLE": ("airplane",),
}

# A text the installer fills in: the whole of a text some step looks for or types.
SCREEN_SETUP = re.compile(r"^\{\{setup\.([a-z0-9_]+)\}\}$")
SETTINGS_APP = "com.android.settings"

PLACEHOLDER = re.compile(r"\{(\w+)\}")
AUTHORITY = re.compile(r"https?://([^/\\?#]*)", re.IGNORECASE)
# Control characters, and the invisible ones that reorder or hide text.
UNSEEN = re.compile(r"[\x00-\x1f\x7f-\x9f\u061c\u200b-\u200f\u2028-\u202e\u2060-\u206f\ufeff]")


def clean(text):
    return UNSEEN.sub(" ", text)


def fill(template, value_of):
    """Replaces each `{name}` once, so braces inside a value (`{{trigger.body}}`) stay as they are."""
    return PLACEHOLDER.sub(lambda m: value_of(m.group(1)), template)


def as_text(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return ""
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def as_list(value):
    """Lists are arrays in schema 2; schema 1 also has them as a JSON array or commas in a string."""
    if isinstance(value, list):
        return [as_text(item) for item in value]
    text = as_text(value).strip()
    if text.startswith("["):
        try:
            return [as_text(item) for item in json.loads(text)]
        except ValueError:
            pass
    return [item.strip() for item in text.split(",") if item.strip()]


def tap_keys(step):
    """The settings that decide where tapping a notification leads. All of them when its action is
    not one of the known ones: a variable there is only filled in when the flow runs."""
    action = as_text(step["config"].get("tap_action")).strip().upper()
    if action in ("", "NONE"):
        return ()
    return (TAP_KEYS[action],) if action in TAP_KEYS else tuple(TAP_KEYS.values())


def actions_in_order(flow):
    return sorted(flow["actions"], key=lambda action: action["order"])


def places(step):
    """The elements a step looks for: its own target and what it scrolls, then its conditions'."""
    config = step["config"]
    found = [config.get(key) for key in ("target", "container")]
    policy = step.get("policy") or {}
    for group in ("preconditions", "postconditions", "resume_preconditions"):
        found += [condition.get("target") for condition in policy.get(group) or []]
    return [place for place in found if isinstance(place, dict)]


def looks_at_screen(flow):
    return any(places(step) for step in flow["actions"])


def screen_apps(flow):
    """The apps the flow acts in. NexFlow refuses to touch any other while it runs."""
    return [clean(name) for name in (flow.get("execution") or {}).get("allowed_packages") or []]


def locator_texts(locator):
    """The words one way of finding an element goes by, or its id when it has none."""
    texts = [match["value"] for key in ("text", "content_description")
             if isinstance(match := locator.get(key), dict) and as_text(match.get("value")).strip()]
    for key in ("ancestor", "descendant"):
        if isinstance(locator.get(key), dict):
            texts += locator_texts(locator[key])
    if not texts and locator.get("resource_id"):
        texts.append(as_text(locator["resource_id"]))
    return texts


class Describer:
    """@param setup {(kind, step id, setting): label} for what the user fills in when installing."""

    def __init__(self, words, setup):
        self.words = words
        self.setup = setup

    def screen_text(self, text):
        asked = SCREEN_SETUP.match(text)
        if asked:
            label = self.setup.get(("screen_text", "", asked[1]), asked[1])
            return fill(self.words[".setup"], lambda _: clean(label))
        return fill(self.words[".quoted"], lambda _: clean(text))

    def place(self, target):
        """Every text an element may be found by: a fallback decides what is tapped as much as the first."""
        locators = [target.get("primary") or {}, *(target.get("alternatives") or [])]
        texts = [self.screen_text(text) for locator in locators for text in locator_texts(locator)]
        return self.words[".or"].join(dict.fromkeys(texts)) or self.words[".blank"]

    def when_blank(self, step_type, key):
        """What a setting left blank means, or None when nothing says."""
        return self.words.get(f"{step_type.upper()}?{key}")

    def value(self, kind, step, key):
        words = self.words
        raw = step["config"].get(key)
        if key in ("target", "container") and isinstance(raw, dict):
            return self.place(raw)
        if key == "text" and SCREEN_SETUP.match(as_text(raw)):
            return self.screen_text(as_text(raw))
        # What a wait or a check is for is in its conditions, not its settings.
        if key == "conditions":
            return self.words[".list"].join(dict.fromkeys(map(self.place, places(step)))) or self.words[".blank"]
        # Only for a blank setting: two steps can share an id, and a label must not cover a value.
        if self.is_setup(kind, step, key):
            return fill(words[".setup"], lambda _: clean(self.setup[kind, step["id"], key]))
        if key in ("days", "options"):
            items = as_list(raw)
            if items:
                return words[".list"].join(words.get(f"{key}={item}", clean(item)) for item in items)
        text = clean(as_text(raw))
        if not text.strip():
            return self.when_blank(step["type"], key) or words[".blank"]
        named = words.get(f"{key}={text}")
        if named or key in UNQUOTED_KEYS:
            return named or text
        return fill(words[".quoted"], lambda _: text)

    def is_setup(self, kind, step, key):
        return (kind, step["id"], key) in self.setup and not as_text(step["config"].get(key)).strip()

    def is_filled(self, kind, step, key):
        return self.is_setup(kind, step, key) or bool(as_text(step["config"].get(key)).strip(" []"))

    def extras(self, kind, step):
        step_type = step["type"].upper()
        for key, value in step["config"].items():
            if key in TAP_KEYS.values() and key not in tap_keys(step):
                continue
            template = self.words.get(f"{step_type}+{key}.{as_text(value)}") or self.words.get(f"{step_type}+{key}")
            if template and self.is_filled(kind, step, key):
                yield template

    def sentence(self, kind, step):
        step_type = step["type"].upper()
        variants = (as_text(step["config"].get(key)) for key in VARIANT_KEYS)
        if isinstance(step["config"].get("target"), dict) and f"{step_type}@" in self.words:
            step_type += "@"
        template = next((self.words[f"{step_type}.{v}"] for v in variants if f"{step_type}.{v}" in self.words), None)
        template = template or self.words.get(step_type)
        templates = [template, *self.extras(kind, step)] if template else []
        parts = [fill(part, lambda key: self.value(kind, step, key)) for part in templates]
        if not template:
            parts.append(clean(step["type"]))
        # Settings the words do not mention, when there are no words or a variable decides the setting.
        said = {key for part in templates for key in PLACEHOLDER.findall(part)}
        for key, value in step["config"].items():
            text = as_text(value)
            if key not in said and text.strip() and (not template or "{{" in text):
                parts.append(clean(f"{key} = {text}"))
        text = self.words[".extra"].join(parts)
        if step.get("negate"):
            text = fill(self.words[".not"], lambda _: text)
        return text

    def actions(self, flow):
        """(depth, enabled, sentence) in the order they run. The ends of blocks only close a level.

        Switching off the start of a block skips only that step: everything inside still runs, every
        branch of it. So those steps are not nested, and the branches show as switched off too.
        """
        blocks = []
        for step in actions_in_order(flow):
            enabled = step.get("enabled", True)
            if step["type"] in BLOCK_ENDS:
                blocks = blocks[:-1]
                continue
            depth = sum(blocks)
            if step["type"] in BLOCK_BRANCHES and blocks:
                enabled = blocks[-1]
                depth -= blocks[-1]
            yield depth, enabled, self.sentence("action", step)
            if step["type"] in BLOCK_STARTS:
                blocks.append(enabled)


def permissions(flow, setup):
    """The `perm_*` names of what the user has to allow, in the order the flow needs them."""
    needed = [p for step in flow["triggers"] for p in TRIGGER_PERMISSIONS.get(step["type"], ())]
    for step in flow.get("conditions", []):
        step_type = step["type"].upper()
        if step_type == "BLUETOOTH_CONNECTED":
            needed.append("bluetooth")
        # The network's name, unlike whether there is one, counts as location.
        elif step_type == "WIFI_CONNECTED" and (
                as_text(step["config"].get("ssid")).strip() or ("condition", step["id"], "ssid") in setup):
            needed.append("location")
    needed += [p for step in actions_in_order(flow) if step.get("enabled", True)
               for p in ACTION_PERMISSIONS.get(step["type"], ())]
    return list(dict.fromkeys(needed))


def host_of(url):
    """The host a phone would connect to, or None when that cannot be told from the text.

    `\\` ends the host as `/` does, and `name@` in front of it is not part of it. A variable anywhere
    before the path can move the host, also one in front of the `@`: it may hold a `/` of its own.
    """
    match = AUTHORITY.match(url.strip())
    if not match or "{{" in match[1]:
        return None
    host = match[1].rpartition("@")[2]
    if host.isascii():
        return host or None
    # Letters of other alphabets can pass for Latin ones; the encoded form cannot.
    encoded = ".".join(part if part.isascii() else "xn--" + part.lower().encode("punycode").decode()
                       for part in host.split("."))
    return f"{host} ({encoded})"


def websites(flow, describer):
    """Every host the flow sends to or opens, disabled steps included: the user can switch those on."""
    found = []
    for step in actions_in_order(flow):
        if step["type"] in ("HTTP_REQUEST", "OPEN_URL"):
            keys = ("url",)
        else:
            keys = [key for key in tap_keys(step) if key == "tap_url"]
        for key in keys:
            if describer.is_setup("action", step, key):
                found.append(describer.value("action", step, key))
                continue
            url = as_text(step["config"].get(key))
            if url.strip():
                found.append(clean(host_of(url) or fill(describer.words[".runtime"], lambda _: url)))
    return list(dict.fromkeys(found))


def variables(flow, describer):
    """What each variable starts as: a step's `{{name}}` can hide an address or a number in here."""
    declared = [("", v) for v in flow.get("variables") or []] + [("g:", v) for v in flow.get("global_variables") or []]
    return [clean(f"{prefix}{v['name']} = ") + fill(describer.words[".quoted"],
                                                   lambda _, v=v: clean(as_text(v.get("default_value"))))
            for prefix, v in declared]
