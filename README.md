# FS Crew for Odoo

A small, optional Odoo 19 add-on for the Johnsons (garage door) and food phone apps. **The apps work without it.** It holds only what base Odoo and the OCA 19.0 modules do not have and the apps really need. Every piece must pass `docs/base-first.md`.

Version 1.0.0 is a fresh start. The earlier code (0.1 to 0.12) is kept on the branch `archive/0.12` and is not part of this release.

## What it holds
- **Updater** (Settings > FS Crew): shows the installed version, checks GitHub releases, installs a new release with safety checks, restarts Odoo, finishes the upgrade, and can go back. `docs/updater.md`.
- **Repeat-safe saves**: a request id is remembered for 30 days with its answer, so a resend after bad signal does nothing twice. `fs_crew.request.once.fs_crew_create_once(request_id, model, vals)`. Normal Odoo rights apply.
- **Status**: `fs_crew.status.get_status()` (version and feature list). Who a person is and what they may do comes from Odoo itself (Employee tags, Odoo groups).
- **Push messages** (not yet tested on a real phone): the business's own Firebase key kept in Odoo, per-user device addresses.

The calls are listed in `docs/app-detection.md`. What changed for the apps: `docs/app-impact.md`. How to install: `docs/install.md`.

## Developing
```
python scripts/build_release.py        # builds dist/fs_crew-<version>.zip and .sha256
odoo-bin -d test -i fs_crew --test-tags fs_crew --stop-after-init
```
Releases: raise `version` in `fs_crew/__manifest__.py` and merge to `main`. The `Release` workflow builds the zip and checksum and publishes `vX.Y.Z`.
