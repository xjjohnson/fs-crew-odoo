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
        return ['status', 'roles', 'business_settings', 'maintenance_plans', 'reminders', 'owner_settings', 'role_text', 'parts_requests', 'repair_offers', 'push', 'checklist']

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
