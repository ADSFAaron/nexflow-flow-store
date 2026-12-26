# Moderation

How reports are handled and when a flow is taken down. The store has one maintainer, so these are targets, not guarantees.

## Not allowed

- Flows that do something other than what their title and description say, or hide what they do.
- Flows that send personal data anywhere the user did not choose: messages, contacts, location, notification contents, files.
- Flows meant to cost the user money (premium SMS, paid calls) or to harass someone (repeated messages or calls).
- Flows that try to get around Android's or NexFlow's protections.
- Personal information about anyone, in a flow or its description.
- Copied work you have no right to share, including other automation apps' templates.
- Spam, advertising, or hateful, sexual or violent content in titles and descriptions.

## Reviewing a flow that works the screen

The check knows which apps a flow acts in, not which page of them. Before approving, read the review summary and look for:

- **Settings:** steps that lead to accessibility services, device admin apps, default apps, unknown sources, screen lock or developer options. Refuse these; nothing automatic can tell them from ordinary settings.
- **Money and accounts:** banking, payment, password manager and authenticator apps. Refuse steps that pay, transfer, buy, or change sign-in details.
- **Starts by itself:** whether the title and description say so. It takes over the phone at that moment.
- **Text on screen:** every text listed is public. Refuse names, networks, devices and accounts that look like someone's own.

## Reports

Report a flow with the [report form](https://github.com/ADSFAaron/nexflow-flow-store/issues/new?template=report-flow.yml). Reports land on the maintainer's triage board.

| Report | Target | Action |
|---|---|---|
| Harmful or malicious | same day | Revoked as `malicious`. The app switches the flow off on every phone the next time it opens, and tells the user why. |
| Contains personal information | same day | The values are removed; the flow gets a new version. If the history must be scrubbed, GitHub support is asked. |
| Broken | 14 days for the author to fix | If still broken, revoked as `broken`. The app tells users; it does not switch the flow off. |
| Copied without permission | 7 days | Removed when the claim holds up. |
| Other | 7 days | Case by case. |

## Revoking

A maintainer revokes a flow in one pull request that does both:

1. adds `{ "slug": "…", "reason": "malicious" | "broken", "date": "YYYY-MM-DD", "note": "…" }` to `revoked.json`;
2. deletes the flow's folder from both stores: `flows/<slug>/` and `v2/flows/<slug>/`, whichever exist.

The slug can never be used again, by anyone. Publishing the store then reaches every app that checks in.

NexFlow 1.9.0 does not check the list: there, a revoked flow disappears from the store and cannot be installed any more, but copies already installed keep running. Later versions check it when the app opens.

## Repeat offenders

An author whose flow is revoked as `malicious` is blocked from the repository. Two `broken` revocations within six months get the same.

## Appeals

Open an issue saying which flow and why. A different outcome needs new information.
