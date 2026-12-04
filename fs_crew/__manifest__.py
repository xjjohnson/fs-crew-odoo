{
    'name': 'FS Crew',
    'summary': 'Roles, business settings and maintenance plans for the FS Crew field app, with a built-in updater',
    'description': """
FS Crew add-on
==============
Optional companion for the FS Crew / Johnsons phone app. The phone app works
without it; when it is installed the app uses its real fields and groups
instead of workarounds.

* Role groups (Tech, Dispatcher, Office, Sales, Warehouse, Owner)
* Business settings as real fields on the company
* Maintenance plans as real records
* A status call the app uses to detect the add-on and its version
* An updater (Settings > FS Crew) that checks GitHub releases, installs
  them safely and can roll back
""",
    'version': '19.0.0.10.0',
    'category': 'Services/Field Service',
    'author': 'FS Crew',
    'website': 'https://github.com/xjjohnson/fs-crew-odoo',
    'license': 'LGPL-3',
    'depends': ['base', 'mail'],
    'data': [
        'security/groups.xml',
        'security/ir.model.access.csv',
        'data/checklist_ratings.xml',
        'views/maintenance_plan_views.xml',
        'views/business_settings_views.xml',
        'views/requests_views.xml',
        'views/catch_up_views.xml',
        'views/checklist_views.xml',
        'views/app_setting_views.xml',
        'views/res_config_settings_views.xml',
        'data/cron.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'fs_crew/static/src/js/update_banner.js',
            'fs_crew/static/src/xml/update_banner.xml',
        ],
    },
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
}
