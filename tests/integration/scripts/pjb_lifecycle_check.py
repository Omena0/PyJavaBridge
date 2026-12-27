"""Persistent lifecycle oracle: reports whether a permission is attached."""
from bridge import *


@command("check lifecycle permission", name="pjbpermcheck")
async def life_check(event):
    event.player.send_message("CHECK-REACHED")
    allowed = await event.player.has_permission("pjb.lifecycle.test")
    event.player.send_message("LIFEPERM:" + str(allowed))
