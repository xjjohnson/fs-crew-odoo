# How the phone app detects this add-on

`fs_crew.status.get_status()` (call_kw, any signed-in user, no business data) returns:

```
{addon: 'fs_crew', version: '0.1.0', compatible: 1, features: [...], restart_pending: false}
```

- If Odoo says the model does not exist, the add-on is absent: the app keeps using its existing workarounds.
- `features` lists what this version provides (`roles`, `business_settings`, `maintenance_plans`). The app decides per feature.
- `compatible` goes up only for a change the app cannot ignore.
- Reading helpers for the app: `res.company.fs_crew_business()` and `fs_crew.maintenance.plan.fs_crew_plans()` return the same names the app already uses.
- Installing the add-on writes nothing from the phone. No old data is copied.
