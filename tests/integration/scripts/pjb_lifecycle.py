"""Lifecycle fixture: commands, a chat listener, and a permission attachment."""
from bridge import *


@command("lifecycle fixture", name="pjblife")
async def life_command(event):
    event.player.send_message("LIFE-OK")


@command("grant lifecycle permission", name="pjblifegrant")
async def life_grant(event):
    await event.player.add_permission("pjb.lifecycle.test", True)
    event.player.send_message("LIFE-GRANT-OK")


@event
async def player_chat(event):
    if event.message == "LIFE-CHAT":
        event.player.send_message("LIFE-CHAT-OK")
