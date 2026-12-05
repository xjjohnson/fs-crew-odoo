{
    'name': 'FS Crew - Field Service link',
    'summary': 'Labor end date on equipment, stock location on vehicle (garage database only)',
    'description': """
Adds one optional date, "Labor warranty ends", to Field Service equipment.
It is the labor end date only. It does not replace any warranty end date that
an OCA warranty module may add. Also adds one optional stock location to each
Field Service vehicle (the truck's stock). It installs by itself where Field Service, Field Service Vehicle and Inventory
are installed and never on a database without it.
""",
    'version': '19.0.1.4.0',
    'category': 'Services/Field Service',
    'author': 'FS Crew',
    'website': 'https://github.com/xjjohnson/fs-crew-odoo',
    'license': 'LGPL-3',
    'depends': ['fs_crew', 'fieldservice', 'fieldservice_vehicle', 'stock'],
    'data': ['views/fsm_equipment_views.xml', 'views/fsm_vehicle_views.xml'],
    'auto_install': True,
    'installable': True,
    'application': False,
}
