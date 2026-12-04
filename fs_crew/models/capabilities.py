from odoo import api, models, release

# Odoo apps the food and phone apps ask about. Key -> technical module name.
APPS = {
    'inventory': 'stock', 'manufacturing': 'mrp', 'surveys': 'survey', 'pointOfSale': 'point_of_sale',
    'sales': 'sale_management', 'purchase': 'purchase', 'accounting': 'account', 'website': 'website',
    'expiry': 'product_expiry', 'fieldService': 'fieldservice', 'stockValuation': 'stock_account',
}

# Fields the apps look for, by model. Only those present on this server are returned.
KEY_FIELDS = {
    'product.template': ['is_storable', 'tracking', 'use_expiration_date', 'expiration_time', 'use_time', 'removal_time',
                         'alert_time', 'standard_price', 'list_price', 'taxes_id', 'supplier_taxes_id', 'available_in_pos',
                         'pos_categ_ids', 'bom_ids', 'seller_ids', 'cost_method', 'valuation'],
    'product.product': ['qty_available', 'virtual_available', 'incoming_qty', 'outgoing_qty', 'free_qty'],
    'stock.lot': ['expiration_date', 'use_date', 'removal_date', 'alert_date', 'product_qty'],
    'stock.quant': ['inventory_quantity', 'inventory_quantity_set', 'inventory_diff_quantity', 'lot_id', 'location_id'],
    'stock.move.line': ['lot_id', 'lot_name', 'expiration_date', 'quantity', 'picked'],
    'mrp.production': ['lot_producing_id', 'lot_producing_ids', 'product_qty', 'qty_producing', 'date_start', 'bom_id'],
    'mrp.bom': ['product_qty', 'bom_line_ids', 'type'],
    'sale.order': ['commitment_date', 'carrier_id', 'pickup_location_data', 'origin', 'client_order_ref'],
    'purchase.order': ['date_planned', 'origin', 'partner_ref'],
    'account.move': ['invoice_origin', 'payment_state', 'ref'],
    'pos.order': ['session_id', 'amount_total', 'payment_ids'],
}


class FsCrewStatusCapabilities(models.AbstractModel):
    _inherit = 'fs_crew.status'

    @api.model
    def _features(self):
        return super()._features() + ['capabilities', 'request_ids', 'set_roles', 'save_plans', 'settings', 'access']

    @api.model
    def get_capabilities(self, models=None):
        """Facts about this Odoo the apps used to guess with field probes. Read only; nothing is changed.
        Any signed-in user. `models` (optional): a list of model names to also get every field name for."""
        env = self.env
        Module = env['ir.module.module'].sudo()
        installed = set(Module.search([('name', 'in', list(APPS.values())), ('state', '=', 'installed')]).mapped('name'))
        apps = {key: mod in installed for key, mod in APPS.items()}

        employee = env.ref('base.group_user')

        def on_for_everyone(xmlid):
            group = env.ref(xmlid, raise_if_not_found=False)
            return bool(group) and group in employee.sudo().all_implied_ids

        settings = {
            'storageLocations': on_for_everyone('stock.group_stock_multi_locations'),
            'lots': on_for_everyone('stock.group_production_lot'),
            'expiry': apps['expiry'],
            'variants': on_for_everyone('product.group_product_variant'),
            'units': on_for_everyone('uom.group_uom'),
            'packages': on_for_everyone('stock.group_tracking_lot'),
        }

        key_fields = {}
        for model, names in KEY_FIELDS.items():
            if model in env:
                present = env[model]._fields
                key_fields[model] = [n for n in names if n in present]

        costing = []
        if apps['stockValuation'] and 'property_cost_method' in env['product.category']._fields:
            company = env.company
            for cat in env['product.category'].sudo().with_company(company).search([]):
                costing.append({
                    'id': cat.id,
                    'name': cat.complete_name,
                    'costMethod': cat.property_cost_method or getattr(company, 'cost_method', False) or 'standard',
                    'valuation': (cat.property_valuation if 'property_valuation' in cat._fields else False)
                                 or getattr(company, 'inventory_valuation', False) or 'periodic',
                })

        out = {
            'odooVersion': release.version,
            'odooMajor': release.version_info[0],
            'apps': apps,
            'settings': settings,
            'keyFields': key_fields,
            'costing': costing,
            'currency': env.company.currency_id.name,
        }
        if models:
            out['fields'] = {m: sorted(env[m]._fields) for m in models if isinstance(m, str) and m in env}
        return out
