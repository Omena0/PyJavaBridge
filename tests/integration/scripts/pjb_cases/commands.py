"""Real command registrations consumed by the Node command tests."""

from __future__ import annotations

from typing import Any

from bridge import command, Material, server


@command("Probe greeting command", name="pjbgreet", aliases=["pjbhello"], usage="/pjbgreet <name> [times]")
async def pjbgreet(event: Any, name: str, times: int = 1) -> None:
    """Reply with a deterministic greeting; exercises typed/default args."""
    for _ in range(times):
        event.player.send_message(f"GREET:{name}:{times}")


@command("Probe permission-gated marker command", name="pjbmark", permission="pjb.test.mark")
async def pjbmark(event: Any, x: int, y: int, z: int, material: str) -> None:
    """Set a real block only if the sender has the command permission."""
    w = await server.world("world")
    await w.set_block(x, y, z, Material.from_name(material.upper()))
    event.player.send_message(f"MARK-OK:{x},{y},{z},{material.upper()}")


@command("Probe print redirection", name="pjbprint")
async def pjbprint(event: Any) -> None:
    """User print() must go to stderr and never corrupt the bridge protocol."""
    print("user-script-print-should-not-corrupt-ipc")
    event.player.send_message("PRINT-OK")


@command("Probe command that always raises", name="pjbfail")
async def pjbfail(event: Any) -> None:
    """Raise from a command handler to prove the runtime survives it."""
    raise RuntimeError("intentional command failure")
