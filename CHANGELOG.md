# Changelog

## 0.2.0
- **App ids** (new module `fs_crew_fieldservice`, needs OCA Field Service): a real, unique `fs_crew_app_id` on Field Service orders and equipment, and `fs_crew_create_once(app_id, vals)` / `fs_crew_find(app_id)`. Sending the same thing twice, or two phones at once, never makes two records. Replaces the "App job <id>" text markers once the phone uses it.
- The updater now handles several modules in one release (core first), refuses a release whose modules disagree on the version, and copies a new part that is not installed here so it shows under Apps.
- Status call reports installed modules and their versions (`modules`) and lists `app_ids` when the new module is installed.

## 0.1.1
- Update test release: one sentence added to the version help text on Settings > FS Crew. If it shows, Update now, the restart and Finish update all worked.
- **The updater can now install a release that holds several modules** (core first), refuses one whose modules disagree on the version, and lists a new part that is not installed here so it can be installed under Apps. A release with only `fs_crew` works exactly as before. This must ship before any release that adds a second module, because the 0.1.0 updater accepts only one folder.
- **Restart Odoo button** on the settings page (Odoo's own in-place restart, no sudo), with a "restarting" page that opens Odoo again by itself. The by-hand restart line and the permission line now name your real systemd service and Odoo user. Install docs cover systemd first, Docker second.
- The status call reports installed modules and their versions (`modules`).

## 0.1.0
- First version: updater, role groups, business settings, maintenance plans, status call.
