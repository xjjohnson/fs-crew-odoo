# How app requests are handled

Apps file requests with the issue form (`.github/ISSUE_TEMPLATE/`): **phone app** form gets `from-phone-app`, **food app** form gets `from-food-app`. Blank issues are off. Answers to apps go in `docs/app-impact.md` and, per release, a `from-add-on` issue on the app's repo (drafts need Justin's OK before posting).

## Ready checklist (add-on side, before replying)
- [ ] All required boxes have real content (actual error, named module and 19.0 branch, example payload). If not, ask for the missing part and stop.
- [ ] No keys or customer data in the issue. If there are, tell Justin and have the text removed.
- [ ] Re-check base Odoo ourselves (docs/base-first.md checklist), then OCA on the real `19.0` branch.
- [ ] Is it for garage, food or both? Does it need a repeat-safe save, and does `fs_crew_create_once` already cover it?
- [ ] Is a working fallback in the app today? Then "not now" is a fair answer.
- [ ] Plain-words plan posted for Justin: what changes, what it affects, whether it can be removed cleanly. **No build until Justin approves.**

## Verdict (one of these, in the first line of the reply)
1. **Use base Odoo**: say which screen, field or call.
2. **Use OCA module X**: name, repo, 19.0 branch; Justin installs it.
3. **Build here**: the smallest piece, and why 1 and 2 do not fit.
4. **Not now**: why, and what would change the answer.

## After it ships
1. Comment on the issue with the release number (for example "Shipped in 1.3.0") and what the app should call.
2. Add a line to `docs/app-impact.md` for that release.
3. Open the `from-add-on` issue on the app repo if the app has to change.
4. Justin closes the issue.

For verdicts 1, 2 and 4, comment the answer; Justin closes when the app side agrees.

## Bugs
Bug forms add `bug` plus `from-phone-app` or `from-food-app`. Check it is repeatable and which add-on version, then reproduce on the test server. Fix goes in a normal release; comment the release number and Justin closes.
