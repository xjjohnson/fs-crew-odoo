# Changelog

## 0.13.0
Fixes and removals only. Everything removed was on a test server; the live server installs fresh. See docs/app-impact.md for what each app must change.
- **Maintenance plans now live in Odoo's own records.** A plan is a normal product (price, description) that starts an OCA Field Service recurring order, with a recurring template and repeat rule. The plan table and menu are gone. `fs_crew_plans()` and `fs_crew_save_plan()` keep their names and now come from `fs_crew_fieldservice`, which requires OCA `fieldservice_sale_recurring`. Perks, audience, customer types, term, renewal and notice are dropped.
- **Cost hiding removed** (food): the "Costs hidden" group, the product-screen tweaks, and the `seeCost` / `seeMargin` flags.
- **Margin report removed** (food): `food_margin_report`. The app reads cost and price from Odoo.
- **Recipe changes removed** (food): the app writes a plain note on the recipe instead.
- **"Delivered by" removed** from the order (food). Odoo's order log shows who.
- **"Bring older records up to date" removed.** It was only for a first install over old phone data.
- Docs: base-first checklist, app impact notes.

## 0.12.0
- **Parts requests and the inspection checklist are gone** (they were made redundant by the phone app moving to Odoo Purchasing and Surveys, issue #32). Removed: the Parts requests record and menu, the Inspection checklist (items, makers, ratings, "Fill in the standard checklist") and its menu, and the parts-request part of "Bring older records up to date" (repair offers stay). The status call no longer lists `parts_requests` or `checklist`. Upgrading deletes any saved parts requests and custom checklist lines. Phones older than 0.6.74 can no longer send parts requests here. Send them to Purchasing instead.

## 0.11.1
- **FS Crew tile no longer stuck on Business settings.** Business settings is now the last entry and opens as a full page, so the tile opens a list and the other entries can be reached on a phone.

## 0.11.0
- **One-call actions for the food app** (FS Crew Food), each one all-or-nothing and never done twice (a request id is required): receive and bill (receive, make and post the vendor bill, pay it), deliver and pay (finish the delivery, invoice, pay), apply a count, move stock, save a photo. Odoo works out prices, taxes and amounts.
- **Summary numbers for the food app** (read only): today, badge counts, shopping list for planned batches, recall trace for a batch number, sales report, margin report (Owner only).
- The Owner role also gets Odoo's product manager rights on the food Odoo, so the Owner can edit products.
- **New part: FS Crew Food** (`fs_crew_food`), for the food business's Odoo only (needs Manufacturing, Sales, Purchase, Inventory and Invoicing; install it from Apps). The garage Odoo is not affected. Nothing old is copied or changed: the food app's older notes and surveys stay where they are.
  - Real records instead of tagged notes: batch steps ticked (who, when), Delivered on a sale order (also finishes the Odoo delivery so stock leaves), order feedback (stars and a comment), recipe changes, event notes.
  - Kitchen logs as real records with lists and graphs (FS Crew > Food): kitchen checks, tastings, shelf-life checks, test batches; and the batch checklist owned by the add-on. An optional to-do for the Owner when a fridge or freezer reading is out of range (app setting, off until switched on).
  - Food roles: Production, Inventory, Sales, Shipping and packaging, each linked to the smallest Odoo access for the job. Product cost is hidden on Odoo's product screens for anyone with a food role. `fs_crew_my_access()` (core) tells the app who the person is and what they may do.
- **Repeat-safe saves** (core, for both apps). A save sent with a request id is remembered for 30 days with its answer, so the offline queue resending after a lost reply gets the first answer back and nothing is done twice. `fs_crew.request.once.fs_crew_create_once(request_id, model, vals)` for FS Crew records, and an optional `request_id` on the new save calls. Administrators can see them under FS Crew > Requests already done. Feature `request_ids`.
- **Odoo facts for the apps** (read only): `fs_crew.status.get_capabilities()` says which Odoo apps are installed, whether storage locations, lots and expiry are on, which key fields exist and the costing method of each product category. Nothing is changed. Feature `capabilities`.
- **App settings** that helpers can save: FS Crew > App settings (Owners and administrators). Each key says who can see it and who can change it (by default everyone sees it and the Owner changes it). `fs_crew_settings()` and `fs_crew_save_setting(key, value)`. Feature `settings`.
- **Give out roles from the phone:** `res.users.fs_crew_set_roles(user_id, keys)` (Owner or administrator) sets exactly the FS Crew roles and nothing else. Feature `set_roles`.
- **Save maintenance plans from the phone:** `fs_crew_save_plan(values)` (Owner or administrator). Feature `save_plans`.

## 0.10.0
- **Tech to truck.** OCA's Field Service Vehicles already has a real "Default Vehicle" on each Field Service worker (and fills it onto new jobs). The add-on now gives the app a read-only answer from it: `fsm.person.fs_crew_my_truck()` for the signed-in user and `fs_crew_truck_for_person(person_id)`, each `{id, name}` or False. The worker's Default Vehicle wins; failing that, the one truck that lists them as driver; never a guess between two. Set the Default Vehicle on the worker in Odoo. The status call lists `truck` only where Vehicles is installed.
- CI also installs Field Service Vehicles so these tests run.

## 0.9.0
- **Inspection checklist owned by the add-on** (Owners and administrators: FS Crew > Inspection checklist). The lines of the checklist (door, opener and the four gate parts) as real records: what the tech checks, the answers offered (four scales), trained-techs-only, order, hide. Door and opener makers. The nine answers with the points each is worth in the score. The button "Fill in the standard checklist" copies the app's built-in list into any part that is still empty and never touches a part that already has lines.
- `fs_crew.checklist.item.fs_crew_checklist()` gives the app the checklist in its own shape (any signed-in user). A part with no lines is left out, so the app keeps using its built-in list for it. A line's code, which answers are saved under, never changes after it is made.
- The status call lists `checklist`. The phone keeps reading the Odoo Surveys until its own PR switches over; nothing changes there before then.

## 0.8.0
- **Push messages to phones (add-on side).** Each business uses its own Firebase project: an administrator pastes the Firebase key file once (Settings > FS Crew > Push messages). It is checked, saved where only administrators can reach it, and never shown again; nothing returns it, and "Remove the saved key" deletes it. Odoo then sends straight to Google (fixed addresses only, no relay).
- Phones register their address after sign-in (`fs_crew.push.device.fs_crew_register_device(token, platform, app)`, `fs_crew_unregister_device(token)`). A phone that signs in as someone else moves to them; each person can remove only their own. Addresses Google says are dead are removed.
- Reminders send a push to the person they are for. Sending never breaks the reminder if Google is down. "Send a test to my phone" button for administrators. Status lists `push`.
- Off until switched on and a key is saved. The phone side comes with the phone PR.

## 0.7.0
- **Bring older records up to date** (administrators only: FS Crew > Bring older records up to date). Shows how many older parts-request and repair-offer to-dos from the phone app it would turn into real records, and does nothing until the button is pressed (with a confirmation). The older to-dos are never changed or deleted, and pressing it again never makes doubles.

## 0.6.0
- **Parts requests** as real records (FS Crew > Parts requests): customer, needed-by date, a note, part lines with quantities and a status (Asked, Ordered, Received, Cancelled) that the buyer moves along. `fs_crew.parts.request.fs_crew_create_once(app_id, vals, lines)` never makes a double. Replaces the "Parts request: ..." to-dos once the phone uses it. Nothing is ordered from here.
- **Repair offers** as real records (FS Crew > Repair offers): a repair found on an inspection that never reached the invoice, with a status (Open, Sold, Declined). The job id and repair id from the phone are unique together, so `fs_crew.repair.offer.fs_crew_offer_once(job_ref, repair_ref, vals)` never makes a double. Replaces the "Offer repair: ..." to-dos and their text marker.
- The status call lists `parts_requests` and `repair_offers`.

## 0.5.0
- **Owners can edit the business settings without being an Odoo administrator.** New menu FS Crew > Business settings (Owners and administrators), and a call for the phone, `res.company.fs_crew_save_business(values)`. Only the FS Crew business settings can be changed (never the company name, address or anything else), only on the user's own company, and only by an Owner or administrator.
- **"This gives them" text for each role** (`fs_crew_gives` on the role groups) and `res.groups.fs_crew_roles()` for a Team screen: key, name, plain-words text and the Odoo access each role links to on this server.
- **Two more settings:** Industry (garage doors or other) and Discount presets (for example 5, 10, 15). Both are on the settings page, the Owner page and in `fs_crew_business()` (`industry`, `discountPresets`).
- The status call lists `owner_settings` and `role_text`. CI now installs Invoicing so the reminder tests run there too.

## 0.4.1
- **Restart now finishes the upgrade by itself.** After a restart the "Restarting Odoo" page runs the Finish update step once Odoo is back, so new files never run on the old database (that gap made Settings show an Internal Server Error after 0.4.0). Settings > FS Crew > Finish update still works as before.
- **Ownership is checked for every FS Crew folder** before an update, not only `fs_crew`. A folder Odoo cannot move (for example copied in by hand as root) stops the update with a plain notice and the exact `chown` line.
- If a swap still fails partway, everything already moved is put back and the notice says nothing was changed.
- The backup note is now one calm line ("No automatic backup made. Make sure your own backup is current.") whenever Odoo's own backup is not available, and a new setting, Settings > FS Crew > Automatic backup, stops the updater trying at all. Odoo's database-tools setting is never touched.
- Docs: by-hand install notes cover ownership of new folders, and a "page shows an error after an update" recovery section.

## 0.4.0
- **Nightly reminders** (off until the owner switches them on, Settings > FS Crew > Nightly reminders). Odoo makes to-dos itself every night: a follow-up call on the customer a set number of months after an invoice (only invoices that just reached that date, never old history), and a heads-up before an equipment warranty ends. Each to-do is made once (a log table, so finishing or deleting one never brings it back). They go to a chosen person, else the first Owner, else the Odoo administrator. Nothing is texted or emailed to customers. The status call lists `reminders`; the business call returns `remindersOn`, `followUpMonths`, `warrantyNoticeDays`.
- The update buttons now show our own errors as a short notice instead of an "Oops! Odoo Server Error" box.

## 0.3.0
- **Equipment warranty** (in `fs_crew_fieldservice`): real fields on equipment for warranty start, parts months, labor days, the two end dates (worked out, or set by hand) and where the warranty came from, with a section on the equipment form, and "Under warranty" and "Warranty ends in 30 days" filters. `fs_crew_warranties_ending(days)` lists what is ending, for reminders and reports. Nothing is written to existing equipment; old notes-based warranties stay as they are.
- The status call lists `equipment_warranty` as a feature.

## 0.2.0
- **App ids** (new module `fs_crew_fieldservice`, needs OCA Field Service): a real, unique `fs_crew_app_id` on Field Service orders and equipment, and `fs_crew_create_once(app_id, vals)` / `fs_crew_find(app_id)`. Sending the same thing twice, or two phones at once, never makes two records. Replaces the "App job <id>" text markers once the phone uses it.
- The status call lists `app_ids` as a feature when the new module is installed.

## 0.1.1
- Update test release: one sentence added to the version help text on Settings > FS Crew. If it shows, Update now, the restart and Finish update all worked.
- **The updater can now install a release that holds several modules** (core first), refuses one whose modules disagree on the version, and lists a new part that is not installed here so it can be installed under Apps. A release with only `fs_crew` works exactly as before. This must ship before any release that adds a second module, because the 0.1.0 updater accepts only one folder.
- **Restart Odoo button** on the settings page (Odoo's own in-place restart, no sudo), with a "restarting" page that opens Odoo again by itself. The by-hand restart line and the permission line now name your real systemd service and Odoo user. Install docs cover systemd first, Docker second.
- The status call reports installed modules and their versions (`modules`).

## 0.1.0
- First version: updater, role groups, business settings, maintenance plans, status call.
