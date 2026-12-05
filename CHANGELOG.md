# Changelog

## 1.1.0
New read-only call `fs_crew.status.fs_crew_food_settings()` for the food app: returns System Parameters whose key starts with `food_app.`. Any signed-in user can read; nothing can be written through it. Listed as feature `food_settings`.

## 1.0.0
Fresh start. The add-on was rebuilt small, because everything it did used to work in the apps on base Odoo, and only a few things really need the add-on. The old code (0.1 to 0.12) is on branch `archive/0.12`.

- **Kept:** the updater, repeat-safe saves (request ids; `fs_crew_create_once` now works for any model, with the user's normal rights), the six role groups, `fs_crew_my_access`, `get_status`, push messages (untested on a real phone).
- **Left out until an app states its case:** business settings, maintenance plans, nightly reminders, repair offers, "bring older records up to date", app settings, capabilities, set-roles, role text, equipment warranty, app ids on jobs and equipment, truck link, and the whole food part.
- A fresh install only. There is no upgrade path from 0.x.
