def post_init_hook(env):
    """Link our role groups to the Odoo groups that exist here. Adds links only; changes no user."""
    env['fs_crew.role.links'].link_groups()
