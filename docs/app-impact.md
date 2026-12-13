# What changed for the apps

## 1.5.0
Nothing for either phone app. New optional part `fs_crew_pos_phone` for the food database's Point of Sale register (customers type their phone number on the customer display). No calls or fields for the apps; `get_status` and everything else are as before. Install it under Apps if wanted. `compatible` stays 1.

## 1.4.0
**Removed:** `res.users.fs_crew_my_access()`, the six role groups (`fs_crew.group_tech`, `group_dispatch`, `group_office`, `group_sales`, `group_warehouse`, `group_owner`), and the features `roles` and `access`. Both apps confirmed they do not use them (the tech app dropped them; the food app, 0.1.151, no longer calls `fs_crew_my_access`). Roles stay where they were before the add-on: Employee tags and Odoo's own groups. Settings > FS Crew no longer has a Roles block. Nothing else changed; `get_status`, `fs_crew_create_once`, `fs_crew_food_settings`, `fs_crew_labor_end`, vehicle stock location, updater and push are as before. `compatible` stays 1. Fresh installs only (test server): an upgrade from 1.3.0 would leave the old groups behind as unused records, so reinstall.

## 1.3.0
New field `inventory_location_id` (many2one to `stock.location`, internal locations only, optional) on `fsm.vehicle`, only where Field Service Vehicle and Inventory are installed. Set it on the vehicle form (or by write); the phone reads it through `fsm.person.vehicle_id`. If Odoo says the field does not exist, or it is empty, skip it quietly. Feature `vehicle_stock_location`. Garage database: install or upgrade `fs_crew_fsm` once under Apps.

## 1.2.0
New field `fs_crew_labor_end` (date, optional) on `fsm.equipment`, only where Field Service is installed. Read and write it like any field; if Odoo says the field does not exist, skip it quietly. Feature `equipment_labor_end`. It is the **labor** end date only; parts or overall warranty dates from an OCA warranty module stay where they are.

## 1.1.0
New: `fs_crew.status.fs_crew_food_settings()` -> `{key: value}` for System Parameters starting `food_app.` (prefix kept). Feature `food_settings`. Read only; to change a value an Odoo administrator edits it in Settings > Technical > System Parameters. **Never store secrets under `food_app.`**: every signed-in user can read them.

## 1.0.0 (fresh start)
Calls that **stay**: `get_status`, `fs_crew_my_access` (shorter answer: no `can` block), `fs_crew_create_once` (now any model, normal rights), `fs_crew_register_device`, `fs_crew_unregister_device`.

Calls that are **gone**: `fs_crew_roles`, `fs_crew_roles_of`, `fs_crew_set_roles`, `fs_crew_business`, `fs_crew_save_business`, `fs_crew_plans`, `fs_crew_save_plan`, `fs_crew_settings`, `fs_crew_save_setting`, `get_capabilities`, `fs_crew_offer_once`, `fs_crew_find`, `fs_crew_warranties_ending`, `fs_crew_my_truck`, `fs_crew_truck_for_person`, the warranty fields, and every `food_*` call. The features `business_settings`, `maintenance_plans`, `reminders`, `owner_settings`, `role_text`, `repair_offers`, `app_ids`, `equipment_warranty`, `truck`, `capabilities`, `settings`, `set_roles`, `save_plans` and all `food_*` no longer appear in `features`. Apps must use their own path for these, which they had before the add-on.

Each app was asked to state its case for anything it wants back: tech app issue and food app issue linked from the add-on pull request.
