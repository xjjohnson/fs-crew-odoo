# FS Crew for Odoo

An optional Odoo 19 add-on for the FS Crew / Johnsons phone app. **The phone app works without it.** When it is installed, the app can use real Odoo fields and groups in place of its workarounds (see `docs/app-detection.md`).

The release holds these modules (all share one version number):

- `fs_crew` (core, below)
- `fs_crew_fieldservice`: unique app ids on Field Service orders and equipment, with a safe "create once" call (needs OCA Field Service)
- `fs_crew_food`: the food business part (food business Odoo only; needs Manufacturing, Sales, Purchase, Inventory and Invoicing): real records for batches, deliveries, feedback and kitchen logs, food roles, one-call actions and summary numbers. Install it from Apps on the food Odoo only.

The core module contains:

- **Updater** (Settings > FS Crew): shows the installed version, checks GitHub releases, installs a new release with safety checks, and can go back. See `docs/updater.md`.
- **Role groups**: Tech, Dispatcher, Office, Sales, Warehouse, Owner. Each includes only the Odoo access it needs, when that Odoo app is installed (including OCA Field Service).
- **Business settings** as real fields on the company (payment handles, review link, texts, headings, customer types, logo switch).
- **Maintenance plans** as Odoo products that start OCA Field Service recurring orders (the add-on only gives the app its plan calls).
- **Status call** (`fs_crew.status.get_status`) the app uses to detect the add-on, its version and features.

Install: see `docs/install.md`. Needs Odoo 19 Community. Field Service (OCA) is optional for the core; its groups are linked if it is installed.

## Developing

```
python scripts/build_release.py        # builds dist/fs_crew-<version>.zip and .sha256
odoo-bin -d test -i fs_crew --test-tags fs_crew --stop-after-init
```

Releases: raise `version` in `fs_crew/__manifest__.py` and merge to `main`. The `Release` workflow sees there is no release for that version yet, builds the zip and checksum, and publishes `vX.Y.Z`.
