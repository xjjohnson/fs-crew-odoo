# What each release means for the apps

One short section per release that removes or changes something an app may use. Written in the same pull request as the
change. For each such release we also open one issue on each app's repo, labeled `from-add-on`, with the matching section.
We comment on it with the release number when it ships. No keys in issues (the repos are public).

## 0.13.0 (removals and fixes, nothing new)
Everything below was already on a test server only. The live server installs the add-on fresh, so nothing is migrated and
no old call is kept.

### Phone app (garage)
- **Maintenance plans moved to Odoo records.** A plan is now a normal product that starts an OCA Field Service recurring
  order. It needs `fieldservice_sale_recurring`, which `fs_crew_fieldservice` now requires. The feature names
  `maintenance_plans` and `save_plans` now come from `fs_crew_fieldservice`.
  - Same calls: `fs_crew.maintenance.plan.fs_crew_plans()` and `fs_crew_save_plan(values, request_id)`.
  - Rows now hold: `id, name, description, everyMonths, visitsPerYear, daysAhead, priceCents, sort, active`.
    `everyMonths`, `visitsPerYear` and `daysAhead` are null when the plan's repeat rule is not a single monthly or yearly rule.
  - Gone from rows: `perks, audience, types, renews, termMonths, noticeDays`. `fs_crew_save_plan` ignores them if sent.
  - `fs_crew.maintenance.plan` is no longer a table: do not create or search it with `create_once` or `search_read`.
- Removed: the admin button "Bring older records up to date".
- Unchanged: equipment warranty (`fs_crew_warranty_start`, `fs_crew_parts_end`, `fs_crew_labor_end`, `fs_crew_warranty_source`).

### Food app
- **Cost flags removed.** `fs_crew_my_access().can.seeCost` and `seeMargin` are gone, and so is the "Costs hidden" group. Treat a
  missing flag as "show". `roles`, `isOwner` and `isAdmin` stay.
- **Margin report removed.** `fs_crew.food.reports.food_margin_report` is gone. Read cost and price from Odoo.
- **Recipe changes removed.** `fs_crew.food.recipe.version` and `food_recipe_versions` are gone. Post the reason as a note on the
  new recipe with Odoo's own `message_post` on `mrp.bom` (and on the old one if wanted), between the copy and the archive.
- **Delivered:** `food_mark_delivered` is unchanged, but the answer no longer has `deliveredBy`, and the field
  `fs_crew_delivered_by_id` is gone. Odoo's order log shows who.
- Unchanged: shelf checks, kitchen logs, tastings, feedback, batch steps, event notes, one-call actions, badge counts.
