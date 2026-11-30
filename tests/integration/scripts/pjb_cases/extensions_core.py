"""Functional cases for stateful extensions.

Extensions are exercised through their public APIs. The Node harness verifies
results with independent evidence: files on disk, exact expected values, or
messages received by real players.
"""

from __future__ import annotations

import os
from typing import Any, Dict

from .registry import case


def _abs(path: str) -> str:
    return os.path.abspath(path)


def _find_player(name: str) -> Any:
    from bridge import server

    for player in server.players:
        if str(getattr(player, "name", "")) == name:
            return player
    raise RuntimeError(f"player not online: {name}")


@case("ext_placeholder")
async def ext_placeholder(event: Any, data: Dict[str, Any]) -> Any:
    """Register, resolve (player-aware), and remove placeholders."""
    from bridge.extensions.placeholder import PlaceholderRegistry

    registry = PlaceholderRegistry()
    registry.add("player", lambda player: str(player.name))
    registry.add("static", lambda player: "fixed-value")
    before = registry.resolve("hello %player% %static% %missing%", event.player)
    had = registry.has("static")
    registry.remove("static")
    after = registry.resolve("%static%", event.player)
    return {"before": before, "after": after, "had": had, "names": registry.names}


@case("ext_scheduler")
async def ext_scheduler(event: Any, data: Dict[str, Any]) -> Any:
    """Run repeating + one-shot tasks on real time and cancel them."""
    from bridge import server
    from bridge.extensions.scheduler import Scheduler

    sched = Scheduler()
    state = {"repeats": 0, "once": 0}

    @sched.every(0.05, name="repeat")
    def repeat() -> None:
        state["repeats"] += 1

    @sched.after(0.1, name="once")
    def once() -> None:
        state["once"] += 1

    sched.start()
    await server.after(20)
    repeats_running = state["repeats"]
    once_running = state["once"]
    task = sched.tasks["repeat"]
    run_count = task.run_count
    sched.cancel("repeat")
    await server.after(8)
    repeats_after_cancel = state["repeats"]
    sched.cancel_all()
    return {
        "repeats_running": repeats_running,
        "once_running": once_running,
        "run_count": run_count,
        "repeats_after_cancel": repeats_after_cancel,
        "tasks_left": len(sched.tasks),
    }


@case("ext_state_machine")
async def ext_state_machine(event: Any, data: Dict[str, Any]) -> Any:
    """Exercise transitions, entry/exit callbacks, unknown events, and forcing."""
    from bridge.extensions.state_machine import StateMachine

    sm = StateMachine("probe")
    idle = sm.add_state("idle")
    combat = sm.add_state("combat")
    dead = sm.add_state("dead")
    idle.transition("aggro", "combat")
    combat.transition("die", "dead")
    dead.transition("respawn", "idle")

    log = []

    @idle.on_enter
    def enter_idle(entity, old):
        log.append(f"enter:idle:{old}")

    @idle.on_exit
    def exit_idle(entity, new):
        log.append(f"exit:idle:{new}")

    @combat.on_enter
    def enter_combat(entity, old):
        log.append(f"enter:combat:{old}")

    @dead.on_enter
    def enter_dead(entity, old):
        log.append(f"enter:dead:{old}")

    player = event.player
    sm.attach(player)
    initial = sm.current_state(player)
    first = await sm.trigger(player, "aggro")
    second = await sm.trigger(player, "die")
    unknown = await sm.trigger(player, "bogus")
    current = sm.current_state(player)
    await sm.force_state(player, "idle")
    forced = sm.current_state(player)
    sm.detach(player)
    return {
        "initial": initial,
        "first": first,
        "second": second,
        "unknown": unknown,
        "current": current,
        "forced": forced,
        "detached": sm.current_state(player),
        "log": log,
        "initial_state": sm.initial_state,
    }


@case("ext_bank")
async def ext_bank(event: Any, data: Dict[str, Any]) -> Any:
    """Deposit/withdraw/transfer with real JSON persistence and error handling."""
    from bridge.extensions.bank import Bank

    name = str(data["name"])
    bank = Bank(name=name)
    p = event.player
    bank.deposit(p, 100)
    bank.withdraw(p, 30)
    insufficient = bank.withdraw(p, 1000)
    negative_raised = False
    try:
        bank.deposit(p, -5)
    except ValueError:
        negative_raised = True
    transferred = bank.transfer(p, "target-uuid", 20)
    reloaded = Bank(name=name)
    return {
        "path": _abs(bank._path),
        "player": str(bank.balance(p)),
        "target": str(reloaded.balance("target-uuid")),
        "insufficient": insufficient,
        "negative_raised": negative_raised,
        "transferred": transferred,
        "reloaded_player": str(reloaded.balance(p)),
    }


@case("ext_levels")
async def ext_levels(event: Any, data: Dict[str, Any]) -> Any:
    """Add XP across levels, persist, and observe level-up callbacks."""
    from bridge.extensions.levels import LevelSystem

    name = str(data["name"])
    levels = LevelSystem(multiplier=100.0, exponent=1.5, persist=True, name=name)
    ups = []

    @levels.on_level_up
    def on_up(player, level):
        ups.append(level)

    p = event.player
    levels.add_xp(p, 150)
    first = levels.level(p)
    levels.add_xp(p, 200)
    second = levels.level(p)
    xp = levels.xp(p)
    progress = levels.progress(p)
    to_next = levels.xp_to_next(p)
    reloaded = LevelSystem(multiplier=100.0, exponent=1.5, persist=True, name=name)
    return {
        "path": _abs(levels._path),
        "first_level": first,
        "second_level": second,
        "xp": xp,
        "progress": progress,
        "to_next": to_next,
        "reloaded_level": reloaded.level(p),
        "reloaded_xp": reloaded.xp(p),
        "level_ups": ups,
        "xp_for_1": levels.xp_for_level(1),
        "xp_for_2": levels.xp_for_level(2),
    }


@case("ext_player_data")
async def ext_player_data(event: Any, data: Dict[str, Any]) -> Any:
    """Set/get/delete persisted per-player fields and reload from disk."""
    from bridge.extensions.player_data import PlayerDataStore

    name = str(data["name"])
    store = PlayerDataStore(name)
    p = event.player
    store[p]["kills"] = 5
    store[p]["title"] = "veteran"
    path = store._path(store._key(p))
    reloaded = PlayerDataStore(name)
    reloaded._data.pop(reloaded._key(p), None)
    return {
        "path": _abs(path),
        "kills": reloaded.get(p, "kills"),
        "title": reloaded.get(p, "title"),
        "missing": reloaded.get(p, "absent", "fallback"),
        "all": reloaded.all_data(p),
    }


@case("ext_party")
async def ext_party(event: Any, data: Dict[str, Any]) -> Any:
    """Create a real party, add a second online player, broadcast, then leave."""
    from bridge.extensions.party import Party

    leader = event.player
    member = _find_player(str(data["member"]))
    party = Party(str(data["name"]), leader, max_size=4)
    joined = party.join(member)
    duplicate = party.join(member)
    party.broadcast(str(data["token"]))
    members = sorted(str(getattr(m, "name", "")) for m in party.members)
    is_member = party.is_member(member)
    party.leave(member)
    after_leave = party.size
    party.disband()
    return {
        "joined": joined,
        "duplicate": duplicate,
        "members": members,
        "is_member": is_member,
        "size_after_leave": after_leave,
        "of_leader": getattr(Party.of(leader), "name", None),
    }


@case("ext_guild")
async def ext_guild(event: Any, data: Dict[str, Any]) -> Any:
    """Create a persistent guild, promote a member, use its bank, and reload."""
    from bridge.extensions.guild import Guild

    leader = event.player
    member = _find_player(str(data["member"]))
    guild = Guild(str(data["name"]), leader)
    joined = guild.join(member)
    guild.promote(member, "officer")
    rank = guild.rank(member)
    guild.bank.deposit(member, 40)
    guild.broadcast(str(data["token"]))
    path = _abs(os.path.join(Guild._data_path, f"{guild._storage_name}.json"))
    loaded = Guild.load(str(data["name"]))
    return {
        "path": path,
        "joined": joined,
        "rank": rank,
        "size": loaded.size if loaded else -1,
        "bank": guild.bank.balance(member),
        "member_ranks": dict(guild.members),
        "member_names": dict(guild._member_names),
    }
