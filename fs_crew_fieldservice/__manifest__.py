{
    'name': 'FS Crew - Field Service',
    'summary': 'App ids on Field Service jobs and equipment so a repeat from the phone never makes a double',
    'description': """
Adds a real, unique "app id" to Field Service orders and equipment, and a safe
"create once" call. Needs the OCA Field Service app. Part of the FS Crew family;
the phone app works without it.
""",
    'version': '19.0.0.13.0',
    'category': 'Services/Field Service',
    'author': 'FS Crew',
    'website': 'https://github.com/xjjohnson/fs-crew-odoo',
    'license': 'LGPL-3',
    'depends': ['fs_crew', 'fieldservice', 'fieldservice_sale_recurring'],
    'data': ['views/equipment_views.xml'],
    'installable': True,
    'application': False,
    'auto_install': False,
}
