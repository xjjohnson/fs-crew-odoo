{
    'name': 'FS Crew - Register phone number box',
    'summary': 'Customers type their phone number on the register customer display so loyalty applies (food database only)',
    'description': """
Point of Sale only. On the customer display (the screen facing the customer, opened by QR code),
a small number pad asks for a phone number while an order is open. The register finds the one
customer with that number, puts them on the open order, and Odoo's own loyalty takes over.
It never creates a customer, and shows the customer only their first name.
Not installed automatically. Install it under Apps on the food database. It cannot install
where Point of Sale or Loyalty is missing.
""",
    'version': '19.0.1.5.0',
    'category': 'Point of Sale',
    'author': 'FS Crew',
    'website': 'https://github.com/xjjohnson/fs-crew-odoo',
    'license': 'LGPL-3',
    'depends': ['fs_crew', 'point_of_sale', 'pos_loyalty'],
    'assets': {
        'point_of_sale._assets_pos': [
            'fs_crew_pos_phone/static/src/register/**/*',
        ],
        'point_of_sale.customer_display_assets': [
            'fs_crew_pos_phone/static/src/display/**/*',
        ],
    },
    'installable': True,
    'application': False,
}
