# Base Odoo first, then OCA, then build

Rule (Justin, Dec 4 2026): before building anything here, check in this order.
Build in this add-on only if nothing fits, or ours is clearly better.

1. **Base Odoo** (Community, including Manufacturing, Purchase, Inventory, POS, Surveys). Can a setting, a normal screen or a
   normal record do it?
2. **Apps already installed** on Justin's Odoo (garage and food are different databases).
3. **OCA modules for Odoo 19.** Look at the `19.0` branch of the OCA repo itself, not a web listing:
   `git clone --depth 1 -b 19.0 https://github.com/OCA/<repo>` and read the module's manifest and models.
   Repos that matter here: `field-service`, `manufacture`, `stock-logistics-workflow`, `agreement` (names change; check).
4. **Build it here**, thin: only the missing piece, and say in the PR why 1 to 3 did not fit.

## Checklist for every new feature or issue
- [ ] Which base Odoo screen or record comes closest? What is missing?
- [ ] Which OCA module on the 19.0 branch comes closest? Name it and say if it is installable on 19.0.
- [ ] Is it installed on the garage Odoo, the food Odoo, or neither? (Lists below.)
- [ ] If we build: what is the smallest piece? No copy of a base field, no second table for what a base model holds.
- [ ] Removal is clean: the live Odoo installs the add-on fresh, so no migration code or old-call grace period is needed.
- [ ] Write the result in the table below.

## Installed on the test Odoo (Dec 4 2026, names only)
- Garage: Discuss, Field Service, To-do, Agreements, Calendar, Contacts, Products, Sales, Dashboards, Invoicing, Project,
  Timesheets, FS Crew, Website, Email Marketing, Surveys, Purchase, Inventory, Manufacturing, Employees, Attendances,
  Time Off, Link Tracker.
- Food: Discuss, Contacts, Products, Sales, Dashboards, Point of Sale, Invoicing, Website, Email Marketing, Events, Surveys,
  Purchase, Inventory, Manufacturing, Employees, Link Tracker.

## What we checked (OCA 19.0 branches read on Dec 4 2026)
| Need | Found | Verdict |
|---|---|---|
| Repeat visits / maintenance plans | `fieldservice_recurring` (recurring orders, frequency sets), `fieldservice_sale_recurring` (a product can start a recurring order), `fieldservice_agreement` | Replace our plan schedule and fee |
| Equipment warranty | `fieldservice_equipment_warranty` (start, end, product warranty) | Partly covers ours; ours has parts and labor ends |
| Recipe (BoM) changes | `mrp_bom_tracking` (tracks BoM fields and component changes in the log) | Candidate to replace recipe versions |
| Kitchen checks | `quality_control_oca`, `quality_control_stock_oca` | Candidate for kitchen checks, shelf checks |
| Batch steps | Base work orders; OCA `mrp_workorder_sequence`, `mrp_progress_button` | Candidate, depends on work orders being used |

## Decisions for 1.0.0 (Dec 4 2026)
| Piece | Base Odoo / OCA | Verdict |
|---|---|---|
| Updater | none (Odoo cannot install an add-on from GitHub) | Keep |
| Repeat-safe saves | none (no idempotency over JSON-RPC) | Keep |
| Status (feature detection) | none; one small call | Keep, small |
| Role groups + `my_access` | Odoo's own groups and Employee tags; neither app uses them | Removed in 1.4.0 (#52) |
| Register phone number box (#60, food only) | Base customer display is read-only; OCA/pos 19.0 has nothing for it; only a paid module exists | Built as its own part `fs_crew_pos_phone`, an exception to "what the apps need" that Justin chose on Dec 13 2026 |
| Push to phones | Odoo has browser push only | Keep, last, untested |
| Plans, business settings, reminders, warranty, truck, repair offers, food part | Company fields, Odoo products, `fieldservice_recurring`, activities, `fieldservice_equipment_warranty`, `fieldservice_vehicle`, Manufacturing, Quality | Out until the app states its case |
