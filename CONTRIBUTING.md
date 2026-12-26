# Contributing a flow

Thanks for sharing. A flow you add here can be installed by anyone, by people who did not write it and may not read it closely, so the rules below are strict on purpose.

## Three ways to submit

**The store takes flows from NexFlow 2.0 only, and 2.0 is not out yet.** Flows exported from NexFlow 1.x are no longer accepted. The ones already published stay in the store for 1.x users.

1. **Issue form (easiest).** In NexFlow, export the flow, then [fill in the form](https://github.com/ADSFAaron/nexflow-flow-store/issues/new?template=submit-flow.yml) and paste the file. A bot checks it, moves personal values into install-time fields, and opens a pull request credited to you. Edit the issue to fix problems; the check runs again. To update a flow, use the same slug and fill in **What changed**.
2. **From the app.** NexFlow 2.0 has "Submit to the store" in a flow's menu. It asks you about every value and text that may be yours, checks the result, and opens the form for you. **A flow that finds things on the screen, such as a recorded one, can only be submitted this way** (or as a pull request).
3. **Pull request.** Add `flow.json` and `meta.json` yourself, in `v2/flows/<slug>/` (`"schema_version": 2`, format below). `flows/` holds the 1.x flows, which can only be removed. The `validate` check comments on your pull request with what it found.

**Whatever you paste into an issue is public**, even after you edit it. Remove Wi-Fi names, phone numbers, places and tokens before you paste.

## What a flow folder holds

```
v2/flows/<slug>/
  flow.json   the flow, exactly as NexFlow exports it, with personal values left empty
  meta.json   title, description, tags, and the fields the installer fills in
```

Nothing else goes in the folder. The store's web pages are generated from these two files.

### `meta.json`

```json
{
  "slug": "home-wifi-ringer",
  "version": 1,
  "languages": {
    "en":    { "title": "Ringer on at home", "description": "…" },
    "zh-TW": { "title": "到家開啟鈴聲",       "description": "…" }
  },
  "tags": ["home", "wifi"],
  "setup": [
    {
      "id": "home_wifi",
      "target": { "kind": "trigger", "item": "<the trigger's id in flow.json>", "key": "ssid" },
      "label": { "en": "Your home Wi-Fi name", "zh-TW": "家裡的 Wi-Fi 名稱" },
      "secret": false
    }
  ]
}
```

- **`slug`** equals the folder name: 3–50 lowercase letters, digits or hyphens. It is permanent: it cannot be renamed, and a removed slug can never be used again.
- **`version`** starts at 1. Any change to either file must raise it.
- **`changelog`**: what changed in this version, per language, for example `"changelog": { "en": "Wi-Fi name is now optional." }`. Leave it out of a flow's first version. It is required when you raise `version`, and every language you fill in must be new each time: an update replaces a flow that may be running on someone's phone, and this is what they read before agreeing. Plain text, at most 500 characters, only in languages the flow has. Describe the difference from the version before, not the whole history.
- **`languages`**: at least one of `en`, `zh-TW`, `zh-CN`, `ja`. Title at most 60 characters, description at most 2000. The app shows the user's language, or falls back and says which language it is showing.
- **`tags`**: at most 10, lowercase.
- **`setup`**: each entry takes over one setting of one step. The installer fills it in; in `flow.json` that setting is `""`. Every label needs every language in `languages`. Mark API keys and tokens `"secret": true` so the app hides them. Add `"optional": true` when the flow works without a value (the user may leave it blank and the flow keeps what `flow.json` has, usually `""`); leave it out when the flow is useless without one. Optional is shown as "(optional)" in the app and on the site.
- **`tested_on`**: `{ "language": "zh-TW", "android": "16", "brand": "…" }`, the phone you ran it on. Only `language` is required, and only for a flow that finds things on the screen: the text it looks for is in that language.
- **Text on screen as `setup`**: use `"target": { "kind": "screen_text", "item": "", "key": "<this entry's id>" }`, and write `{{setup.<id>}}` in `flow.json` as the whole of every text it stands for. It cannot be optional.
- **No author field.** The store credits whoever first committed the flow, from their GitHub account.

## The rules

The `validate` check enforces these with NexFlow's own code. You can run it yourself: build `flow-store-tools` from the NexFlow repository and run `flow-store-tools validate --repo <store>/v2 --catalog docs/flow-catalog.json`.

- **Only what the app has.** Every trigger, condition, action and setting must exist in NexFlow, with an allowed value. A setting with fixed choices (a menu or a switch) must hold one of them, never a `{{variable}}`. No two triggers, conditions or actions may share an `id`. The store works out the oldest app version and which builds (GitHub, Google Play) can run it.
- **Arrives off.** `"enabled": false` in `flow.json`. The user switches it on.
- **Personal values are never in the flow.** Wi-Fi names, Bluetooth devices, places, phone numbers, contacts, NFC tags, apps, app shortcuts, screen coordinates, file paths, images and HTTP headers are either empty or a `setup` field, and never a `{{variable}}`.
- **Data from strangers stays contained.** Anything a trigger hands the flow (an SMS or notification text, a caller's number) and anything a web request returns may not reach a setting that sends, calls, opens or writes. That includes the choice made in a menu whose options hold such data. A setting that names a variable holds the name itself, not one built from another variable.
- **Web addresses are fixed.** `https://` and a public host name, written out, not built from variables. No `localhost`, private or local network addresses, raw IP addresses, or user name before the host. Write an international name in its `xn--` form. Or leave the whole address to the installer as a `setup` field.
- **Global variables:** only ones the flow declares itself. The app renames them per install so two flows never share one by accident.
- **Flows that work the screen** (GitHub build only):
  - They find things by text or id: `UI_TAP`, `UI_LONG_PRESS`, `UI_SET_TEXT`, `UI_SET_CHECKED`, `UI_SCROLL_TO`, `UI_WAIT`, `UI_ASSERT`, `UI_WAIT_FOR_USER`, `UI_GLOBAL_ACTION`. Reading the screen (`UI_QUERY`), text recognition, positions and recorded gestures are not accepted.
  - `allowed_packages` lists exactly the apps the steps act in. The phone's settings are allowed and pointed out to whoever installs the flow. Permission screens, the package installer, the Play Store, the system interface and NexFlow itself are not.
  - No text of your own: network and device names, contacts, accounts. Leave it out, or make it a `setup` field.
  - Data from strangers is never typed into an app.
- **Limits:** loops repeat at most 100 times; regular expressions stay short.

A flow that sends SMS, makes calls, taps the screen or talks to a web server can be accepted; the store lists those actions on its page and in the app before anyone installs it. What gets refused is a flow that hides what it does.

## Your rights

You must have written the flow or have the right to share it. Don't copy templates from other automation apps. By submitting, you dedicate the flow to the public domain under [CC0 1.0](LICENSE).

## Changing someone else's flow

Allowed, through the same check. The original author is mentioned on the pull request; a maintainer decides without waiting for them.

## Review

A maintainer reviews every pull request, including ones the check passes. Workflows under `.github/` are changed only by maintainers.
