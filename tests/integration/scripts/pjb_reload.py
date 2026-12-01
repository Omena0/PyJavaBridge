"""Reload fixture: one command and one chat listener."""
from bridge import *


@command("reload fixture command", name="pjbreloadcmd")
async def reload_cmd(event):
    event.player.send_message("RELOAD-CMD-OK")


@event
async def player_chat(event):
    if event.message == "RELOAD-CHAT":
        event.player.send_message("RELOAD-CHAT-OK")
