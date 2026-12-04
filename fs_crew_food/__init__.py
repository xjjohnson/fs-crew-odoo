from . import models


def post_init_hook(env):
    env['fs_crew.food.role.links'].link_groups()
