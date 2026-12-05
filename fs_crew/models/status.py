from odoo import api, models

# Raise this only for a change the phone app cannot ignore. The app compares it
# with the number it was built for (see docs/app-detection.md).
COMPATIBLE = 1



class FsCrewStatus(models.AbstractModel):
    _name = 'fs_crew.status'
    _description = 'FS Crew add-on status (read only)'

    @api.model
    def _features(self):
        """Feature names this install provides. Other FS Crew modules extend this list."""
        return ['status', 'updater', 'request_ids', 'roles', 'access', 'push', 'food_settings']

    @api.model
    def get_status(self):
        """What the phone app asks after sign-in. Any signed-in user may call it; it holds no business data."""
        updater = self.env['fs_crew.updater']
        return {
            'addon': 'fs_crew',
            'version': updater._running_version(),
            'compatible': COMPATIBLE,
            'features': self._features(),
            'modules': updater._modules_info(),
            'restart_pending': updater._state_name() in ('restart', 'finish'),
        }

    @api.model
    def fs_crew_food_settings(self):
        """Food app settings: System Parameters whose key starts with `food_app.`, read-only, for any signed-in user.
        Never put secrets under that prefix."""
        rows = self.env['ir.config_parameter'].sudo().search_read([('key', '=like', 'food\\_app.%')], ['key', 'value'])
        return {r['key']: r['value'] for r in rows}
