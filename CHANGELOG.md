# Changelog

## 1.5.0
New part `fs_crew_pos_phone` (issue #60, food database only, not installed automatically). On the register's customer display (the page opened by QR code), a number pad asks for a phone number while an order has items. The register finds the one customer whose phone ends in the same 10 digits, puts them on the open order, and Odoo's own loyalty applies. No match, two matches, an empty order, or a customer the cashier already chose: nothing changes. It never creates a customer, shows the customer only their first name, and stops after 5 tries a minute. Base Odoo 19 and OCA/pos have no input on the customer display; no phone app calls it. `fs_crew` and `fs_crew_fsm` move to 1.5.0 to stay in step (the release zip needs one version for every part).

## 1.4.0
Removed (issue #52): the six role groups (Tech, Dispatcher, Office, Sales, Warehouse, Owner), `res.users.fs_crew_my_access()`, the role-to-Odoo-group links and the install hook that made them, the `roles` and `access` features, and the "Role groups" block in Settings > FS Crew. Base Odoo groups and Employee tags already cover roles, and neither app uses these. Minor version, not 2.0.0: no app calls anything removed, `compatible` stays 1, and the repo has no rule that removals force a major bump (it is test-server only, fresh installs). `fs_crew_fsm` also moves to 1.4.0 to stay in step.

## 1.3.0
Optional field `inventory_location_id` on Field Service vehicles (`fsm.vehicle`): the truck's own stock location (internal locations only), shown on the vehicle form, in `fs_crew_fsm`. Base Odoo and OCA 19.0 (`fieldservice_vehicle`, `fieldservice_stock`, `fieldservice_equipment_stock`) have no link from a vehicle to a stock location. Feature `vehicle_stock_location`. Plain field: no new model, no compute. `fs_crew_fsm` now also needs `fieldservice_vehicle` and `stock`. Issue #51.

## 1.2.0
New small part `fs_crew_fsm`: an optional date `fs_crew_labor_end` ("Labor warranty ends") on Field Service equipment, shown on the equipment form. It installs by itself where `fieldservice` is installed and never on the food database. It is the labor end date only, not a replacement for a warranty end date from an OCA warranty module (which this add-on does not touch or depend on). Listed as feature `equipment_labor_end`. Plain date: no compute, no new model.

## 1.1.0
New read-only call `fs_crew.status.fs_crew_food_settings()` for the food app: returns System Parameters whose key starts with `food_app.`. Any signed-in user can read; nothing can be written through it. Listed as feature `food_settings`.

## 1.0.0
Fresh start. The add-on was rebuilt small, because everything it did used to work in the apps on base Odoo, and only a few things really need the add-on. The old code (0.1 to 0.12) is on branch `archive/0.12`.

- **Kept:** the updater, repeat-safe saves (request ids; `fs_crew_create_once` now works for any model, with the user's normal rights), the six role groups, `fs_crew_my_access`, `get_status`, push messages (untested on a real phone).
- **Left out until an app states its case:** business settings, maintenance plans, nightly reminders, repair offers, "bring older records up to date", app settings, capabilities, set-roles, role text, equipment warranty, app ids on jobs and equipment, truck link, and the whole food part.
- A fresh install only. There is no upgrade path from 0.x.
