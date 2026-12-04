# How the phone (and food) app uses this add-on

All calls are Odoo `call_kw` calls made as the signed-in user. If Odoo answers "no such model" for the status call, the add-on is absent and the app keeps using its own workarounds. Installing the add-on writes nothing from the phone and copies no old data.

## Status (any signed-in user, no business data)
`fs_crew.status.get_status()` returns `{addon, version, compatible, features, modules, restart_pending}`.
- `compatible` goes up only for a change the app cannot ignore. The app decides per feature from `features`.
- `modules` is `{name: version}` for the installed FS Crew parts.

## Features (names in `features`) and the calls behind them
| Feature | Call | Notes |
|---|---|---|
| `status` | `fs_crew.status.get_status()` | |
| `roles` | `res.groups.fs_crew_roles()` | Owner/admin only. Key, name, plain-words text, Odoo access linked. Role groups are `fs_crew.group_tech`, `group_dispatch`, `group_office`, `group_sales`, `group_warehouse`, `group_owner`. |
| `role_text` | same call | the "This gives them" text |
| `business_settings` | `res.company.fs_crew_business()` | App-shaped dict: payment handles, texts, headings, customer types, `industry`, `discountPresets`, `remindersOn`, `followUpMonths`, `warrantyNoticeDays`, `useOdooLogo`. |
| `owner_settings` | `res.company.fs_crew_save_business(values)` | Same names as above. Owner or admin only; listed settings only; own company only. |
| `maintenance_plans` | `fs_crew.maintenance.plan.fs_crew_plans()` | App-shaped plans (`priceCents` etc.). |
| `reminders` | settings above | Odoo makes to-dos nightly (no texting). The app should stop making its own follow-up to-dos when this is present AND `remindersOn`. |
| `app_ids` (module `fs_crew_fieldservice`) | `fsm.order` / `fsm.equipment` `.fs_crew_create_once(app_id, vals)` -> `{id, created}`; `.fs_crew_find(app_id)` | Unique per record; safe to repeat. |
| `equipment_warranty` (same module) | fields `fs_crew_warranty_start`, `fs_crew_parts_months`, `fs_crew_labor_days`, `fs_crew_parts_end`, `fs_crew_labor_end`, `fs_crew_warranty_source`; `fsm.equipment.fs_crew_warranties_ending(days)` | |
| `parts_requests` | `fs_crew.parts.request.fs_crew_create_once(app_id, {partner_id, needed_by, note}, [{name, qty}])` -> `{id, created}` | Status moved by the buyer in Odoo. |
| `repair_offers` | `fs_crew.repair.offer.fs_crew_offer_once(job_ref, repair_ref, {name, where, partner_id, due_date, user_id})` | One per job repair. |
| `push` | `fs_crew.push.device.fs_crew_register_device(token, platform, app)`; `fs_crew_unregister_device(token)` | Token is the phone's own Firebase (FCM) address from the app's own Firebase project. Register after sign-in, unregister on sign-out. Reminders arrive as a notification with data `{kind, model, id}`. |
| `checklist` | `fs_crew.checklist.item.fs_crew_checklist()` | `{door, motor, ul, slide, swing, astm: [{id, label, scale, pro?}], doorMakers, motorMakers, points, ratingLabels, scales}`. A part with no lines is omitted: keep the built-in list for it. |
| `truck` (module `fs_crew_fieldservice`, only with OCA Field Service Vehicles) | `fsm.person.fs_crew_my_truck()` / `fs_crew_truck_for_person(person_id)` | `{id, name}` or False. Set "Default Vehicle" on the Field Service worker. |
| `request_ids` | `fs_crew.request.once.fs_crew_create_once(request_id, model, vals)` -> `{id, created}` for any `fs_crew.*` record; other save calls take an optional `request_id` | A request id is remembered 30 days with its answer: a repeat returns the first answer and does nothing. The same id from another person or for another call is refused. If the work fails, nothing is remembered. |
| `capabilities` | `fs_crew.status.get_capabilities(models=None)` | Any signed-in user, read only. `{odooVersion, odooMajor, apps: {inventory, manufacturing, surveys, pointOfSale, sales, purchase, accounting, website, expiry, fieldService, stockValuation}, settings: {storageLocations, lots, expiry, variants, units, packages}, keyFields: {model: [present fields]}, costing: [{id, name, costMethod, valuation}], currency}`. With `models`, also `fields: {model: [every field name]}`. |
| `settings` | `fs_crew.app.setting.fs_crew_settings()` -> `{key: value}`; `fs_crew_save_setting(key, value, request_id=None)` | Values are text (or None if never set). Each key has who may see it and who may change it; by default everyone signed in sees it and only the Owner changes it. A new key can be made by the Owner only. Per company. |
| `set_roles` | `res.users.fs_crew_set_roles(user_id, keys)`; `fs_crew_roles_of(user_id)` | Owner or administrator. Sets exactly these FS Crew roles and removes the others; nothing else about the person changes. An Owner cannot change an administrator or remove their own Owner role. |
| `save_plans` | `fs_crew.maintenance.plan.fs_crew_save_plan(values, request_id=None)` | Owner or administrator, own company. Same names as `fs_crew_plans()`; `id` to edit, none to create. Returns the plan. |

Older to-dos: an administrator can press FS Crew > Bring older records up to date (count shown first, nothing runs until pressed). The phone never bulk-writes old data.
