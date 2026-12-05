# How the apps use this add-on (1.3.0)

All calls are Odoo `call_kw` calls made as the signed-in user. If Odoo answers "no such model" for the status call, the add-on is absent and the app keeps its own way. Installing the add-on writes nothing from the phone and copies no data.

| Feature | Call | Notes |
|---|---|---|
| `status` | `fs_crew.status.get_status()` -> `{addon, version, compatible, features, modules, restart_pending}` | Any signed-in user. The app decides per feature from `features`. |
| `access` / `roles` | `res.users.fs_crew_my_access()` -> `{userId, name, companyId, roles, isOwner, isAdmin}` | Any signed-in user. `roles` are keys: `tech`, `dispatch`, `office`, `sales`, `warehouse`, `owner`. The groups are `fs_crew.group_<key>` (Dispatcher is `group_dispatch`). |
| `request_ids` | `fs_crew.request.once.fs_crew_create_once(request_id, model, vals)` -> `{id, created}` | Creates one record of `model` with the user's normal rights. The same id again returns the first record and does nothing. An id is remembered 30 days. Another person using the same id, or the same id for another model, is refused. If the work fails nothing is remembered. |
| `push` | `fs_crew.push.device.fs_crew_register_device(token, platform, app)`; `fs_crew_unregister_device(token)` | Token is the phone's own Firebase address. Register after sign-in, unregister on sign-out. Not yet tested with a real phone. |
| `food_settings` | `fs_crew.status.fs_crew_food_settings()` -> `{key: value}` | Food app only. Returns System Parameters whose key starts `food_app.` (prefix kept). Any signed-in user, read only. **Never put secrets under `food_app.`.** |
| `equipment_labor_end` | field `fs_crew_labor_end` on `fsm.equipment` | Garage database only. Optional date, labor end only. If the field is missing, skip it. |
| `vehicle_stock_location` | field `inventory_location_id` on `fsm.vehicle` | Garage database only. Optional link to an internal `stock.location` (the truck's stock). If the field is missing or empty, use your own way. |
| `updater` | none for the apps | Administrators use Settings > FS Crew. |

Anything else that was in 0.x is gone. See `docs/app-impact.md`.
