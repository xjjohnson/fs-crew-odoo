{
    'name': 'FS Crew',
    'summary': 'Updater, repeat-safe saves, roles and status for the Johnsons and food phone apps',
    'description': """
FS Crew add-on
==============
A small optional companion for the phone apps. It holds only what base Odoo and
the OCA modules do not have:

* An updater (Settings > FS Crew) that checks GitHub releases, installs them
  safely and can roll back
* Repeat-safe saves: a request id is remembered for 30 days
* Six role groups, a "my access" call and a status call
* Push messages to phones through the business's own Firebase project (untested)
""",
    'version': '19.0.1.3.0',
    'category': 'Services/Field Service',
    'author': 'FS Crew',
    'website': 'https://github.com/xjjohnson/fs-crew-odoo',
    'license': 'LGPL-3',
    'depends': ['base', 'mail'],
    'data': [
        'security/groups.xml',
        'security/ir.model.access.csv',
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
