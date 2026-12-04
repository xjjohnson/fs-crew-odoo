# FS Crew for Odoo

An optional Odoo 19 add-on for the FS Crew / Johnsons phone app. **The phone app works without it.** When it is installed, the app can use real Odoo fields and groups in place of its workarounds (see `docs/app-detection.md`).

Version 0.1.0 contains:

- **Updater** (Settings > FS Crew): shows the installed version, checks GitHub releases, installs a new release with safety checks, and can go back. See `docs/updater.md`.
- **Role groups**: Tech, Dispatcher, Office, Sales, Warehouse, Owner. Each includes only the Odoo access it needs, when that Odoo app is installed (including OCA Field Service).
- **Business settings** as real fields on the company (payment handles, review link, texts, headings, customer types, logo switch).
- **Maintenance plans** as real records (fee, schedule, term, renewal, perks, customer types).
- **Status call** (`fs_crew.status.get_status`) the app uses to detect the add-on, its version and features.

Install: see `docs/install.md`. Needs Odoo 19 Community. Field Service (OCA) is optional for this version; its groups are linked if it is installed.

## Developing

```
python scripts/build_release.py        # builds dist/fs_crew-<version>.zip and .sha256
odoo-bin -d test -i fs_crew --test-tags /fs_crew --stop-after-init
```

Releases: bump `version` in `fs_crew/__manifest__.py`, merge, then push a tag `vX.Y.Z`. The `release` workflow builds and publishes the zip and its checksum.
