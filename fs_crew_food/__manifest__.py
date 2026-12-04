{
    'name': 'FS Crew - Food',
    'summary': 'Real records, kitchen logs, roles and one-call actions for the food business app',
    'description': """
The food part of FS Crew, for the food business app (jellies, cookies, baked goods). Install it only on
the food business's Odoo. Batch steps, delivered state, order feedback, recipe versions, event notes and
kitchen logs as real records instead of chatter notes and surveys; food roles; one-call actions and
summary numbers for the app. The food app works without it.
""",
    'version': '19.0.0.12.0',
    'category': 'Manufacturing',
    'author': 'FS Crew',
    'website': 'https://github.com/xjjohnson/fs-crew-odoo',
    'license': 'LGPL-3',
    'depends': ['fs_crew', 'mrp', 'sale_stock', 'purchase_stock', 'account'],
    'data': [
        'security/groups.xml',
        'security/ir.model.access.csv',
        'security/rules.xml',
        'data/settings.xml',
        'views/food_views.xml',
        'views/cost_views.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
    'auto_install': False,
}
