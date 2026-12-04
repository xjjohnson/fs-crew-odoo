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
| `access` | `res.users.fs_crew_my_access()` | Any signed-in user: `{userId, name, companyId, roles, isOwner, isAdmin, can: {...}}`. With the food part, `can` also has `seeCost`, `seeMargin`, `production`, `inventory`, `buying`, `selling`, `payments`, `shipping`, `kitchenLogs`. |

## Food part (module `fs_crew_food`, food business Odoo only)
Saves that make a log record use `fs_crew.request.once.fs_crew_create_once(request_id, model, vals)`; `user_id` and `date` are filled by Odoo (only an Owner may give another person). Every other save call takes an optional `request_id`.

| Feature | Call | Notes |
|---|---|---|
| `food_roles` | roles `food_production`, `food_inventory`, `food_sales`, `food_shipping` in `fs_crew_roles()` / `fs_crew_set_roles()`; Owner is the core `owner` role | Each food role links to the smallest Odoo groups for the job and hides product cost on Odoo's product screens. An Owner who is also given a food role sees no cost either. |
| `food_batch_steps` | `fs_crew.food.batch.step.food_tick_step(production_id, step, done=True, sequence=10, request_id=None)`; `food_batch_steps(production_id)` | `[{step, sequence, doneBy, doneById, doneAt}]`. Ticking twice keeps the first tick. Production role. |
| `food_delivery_status` | `sale.order.food_mark_delivered([id], picked_up=False, request_id=None)` | Finishes the order's open deliveries in Odoo (stock leaves, no backorder) and records who and when: `{id, deliveredAt, deliveredBy, pickedUp}`. Fields `fs_crew_delivered_at`, `fs_crew_delivered_by_id`, `fs_crew_picked_up` on `sale.order`. |
| `food_order_feedback` | `fs_crew.food.order.feedback.food_save_feedback(sale_order_id, stars, comment, request_id=None)` | One per order (a new save replaces it). Stars 1 to 5. |
| `food_recipe_versions` | create `fs_crew.food.recipe.version` `{old_bom_id, new_bom_id, reason, summary}`; `food_recipe_versions(product_tmpl_id)` | |
| `food_event_notes` | `fs_crew.food.event.note.food_save_event_note(event, key, value, request_id=None)`; `food_event_notes(event)` -> `{key: value}` | Newest value of each key wins. |
| `food_kitchen_checks` | create `fs_crew.food.kitchen.check` `{fridge_temp, freezer_temp, surfaces_clean, hands_ok, notes}` | `out_of_range` is worked out from the app settings `food.fridge_max_f` (41) and `food.freezer_max_f` (0). With `food.temperature_alerts` = `on` (off by default), each Owner gets a to-do. |
| `food_tastings` | create `fs_crew.food.tasting` `{product_id, production_id, what, score (1-5), comment}` | |
| `food_shelf_checks` | create `fs_crew.food.shelf.check` `{product_id, lot_id, result: good/off, notes}` | |
| `food_test_batches` | create `fs_crew.food.test.batch` `{bom_id, product_tmpl_id, result: good/adjust/failed, notes}` | |
| `food_checklist_template` | `fs_crew.food.checklist.step.food_checklist_template(product_tmpl_id=None)` -> `[{id, name}]` | Empty list: keep the built-in steps. Steps can be limited to some products. |
| `food_receive_and_bill` | `fs_crew.food.actions.food_receive_and_bill(purchase_order_id, lines, journal_id=None, date=None, request_id)` | `lines`: `[{product_id, qty, lot?, use_by?}]`. Receives (rest waits as a backorder), makes and posts the vendor bill from what arrived, pays it from the cash/bank journal if given. -> `{pickingIds, bill: {id, name, state, amountTotal, paymentState}, paymentIds}`. All or nothing. |
| `food_deliver_and_pay` | `fs_crew.food.actions.food_deliver_and_pay(sale_order_id, journal_id=None, date=None, picked_up=False, request_id)` | Finishes the delivery, marks it delivered, makes and posts the invoice (Odoo's prices and taxes), pays it if a journal is given. -> `{delivered, invoice, paymentIds}`. |
| `food_apply_count` | `fs_crew.food.actions.food_apply_count(quant_id, counted, request_id)` | Sets and applies the count. -> `{id, quantity}`. |
| `food_move_stock` | `fs_crew.food.actions.food_move_stock(product_id, qty, from_location_id, to_location_id, lot_id=None, request_id)` | One finished internal transfer. -> `{pickingId}`. |
| `food_set_photo` | `fs_crew.food.actions.food_set_photo(model, id, name, base64, request_id)` | Main picture where the record has one (products, contacts), else an attachment. Products, contacts, batches, recipes, lots, orders, bills and food records only. |
| `food_today_summary`, `food_badge_counts` | `fs_crew.food.reports.food_today_summary(day=None)`, `food_badge_counts()` | Badges: `{batchesOpen, toPack, toDeliver, unpaidInvoices, toReceive, kitchenCheckToday}`. Today adds `batches`, `ordersDue`, `deliveredToday`, `owed`, `currency`. |
| `food_shopping_list` | `fs_crew.food.reports.food_shopping_list(days=7)` | Needs of batches planned in that many days against on hand and on the way, by first vendor: `{days, batchCount, suppliers: [{supplierId, supplier, items: [{productId, name, unit, needed, onHand, incoming, toBuy, minQty}]}]}`. |
| `food_recall_trace` | `fs_crew.food.reports.food_recall_trace(lot)` (id or batch number) | `{lot, madeIn, ingredientLots, usedIn, madeInto, soldTo}`. |
| `food_sales_report` | `fs_crew.food.reports.food_sales_report(from, to)` | Posted customer invoices and credit notes plus POS sales not invoiced, before tax: `{total, byProduct, byDay}`. |
| `food_margin_report` | `fs_crew.food.reports.food_margin_report(from, to)` | Owner only (`can.seeMargin`). Cost is Odoo's product cost now. |

Older to-dos: an administrator can press FS Crew > Bring older records up to date (count shown first, nothing runs until pressed). The phone never bulk-writes old data.
