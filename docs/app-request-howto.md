# Instructions for app Claudes

Paste the block below into each app repo's instructions (CLAUDE.md or AGENTS.md).

```
## Asking the FS Crew Odoo add-on for something
The add-on (github.com/xjjohnson/fs-crew-odoo) only holds what base Odoo and OCA 19.0 modules do not have. This app worked on base Odoo before it, so try that first.
- Before asking: try base Odoo, then OCA modules (read the real 19.0 branch). Read docs/base-first.md in the add-on repo.
- Ask by opening an issue with the issue form there ("Request from the phone app" or "Request from the food app"). Never a blank issue, never a comment elsewhere.
- State the case: what the user gets, what you tried in Odoo and OCA, the actual error or gap, what breaks without it, whether a fallback works today, exact model/field/call names with an example, which databases (garage, food, both), and whether the save must be repeat-safe.
- Never paste keys, passwords, tokens or customer data. The repo is public.
- Do not build the app side until the add-on side replies with a verdict (use base Odoo / use OCA module / build here / not now) and Justin approves.
- When a release ships, the add-on side comments the release number and what changed (docs/app-impact.md). Read that before changing app code.
```

Bugs: use the bug form ("Bug: phone (tech) app" or "Bug: food app"). Give the add-on version (Settings > FS Crew), the Odoo database, steps, expected vs actual with exact error text or Odoo log lines, whether it repeats, and whether it began after an update. No keys or customer data.

Add-on side handling: `docs/issue-workflow.md`.
