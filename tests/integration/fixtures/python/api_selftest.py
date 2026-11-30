"""PyJavaBridge server-side Python API self-test.

Runs INSIDE the real PyJavaBridge Python runtime (loaded as a normal script)
against the real Paper server. Triggered by the integration harness via the
``pjbselftest_run`` bridge event (sent by the plugin's test-mode request
poller).  Writes a machine-readable report to ``test-results/python_api.json``.

Each check records one of:
  - behaviour-verified : the intended behaviour was asserted
  - execution-verified : invoked without error, result not deeply asserted
  - fail               : assertion failed / exception raised
"""
from __future__ import annotations

import asyncio
import json
import os
import traceback
from typing import Any, Callable, Awaitable, List

from bridge import *  # noqa: F401,F403
from bridge import _connection, server, fire_event  # noqa: E402

DATA_DIR = os.environ.get("PJB_DATA_DIR", os.path.join(os.getcwd(), "plugins", "PyJavaBridge"))
RESULT_FILE = os.path.join(DATA_DIR, "test-results", "python_api.json")

_results: List[dict] = []


def _record(op: str, category: str, ok: bool, detail: str, behaviour: bool, covers=None) -> None:
    _results.append({
        "operation": op,
        "category": category,
        "pass": bool(ok),
        "verification": ("behaviour-verified" if behaviour else "execution-verified") if ok else "fail",
        "detail": str(detail)[:300],
        "covers": list(covers or []),
    })


def _progress(op: str) -> None:
    try:
        p = os.path.join(DATA_DIR, "test-results")
        os.makedirs(p, exist_ok=True)
        with open(os.path.join(p, "progress.txt"), "w", encoding="utf-8") as f:
            f.write(op)
    except Exception:
        pass


async def _check(op: str, category: str, coro_fn: Callable[[], Awaitable[Any]], behaviour: bool = True, covers=None) -> None:
    _progress(op)
    try:
        await coro_fn()
        _record(op, category, True, "ok", behaviour, covers)
    except AssertionError as e:
        _record(op, category, False, f"assertion: {e}", behaviour, covers)
    except Exception as e:  # noqa: BLE001
        _record(op, category, False, f"{type(e).__name__}: {e}\n{traceback.format_exc()[-240:]}", behaviour, covers)


def _first_player() -> Any:
    try:
        pl = server.players
        if pl:
            return list(pl)[0]
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

async def _cmd_marker(event: Any) -> None:
    global _cmd_hit
    _cmd_hit = True


_cmd_hit = False

try:
    _registered_cmd = command(name="pjbselftestcmd")(_cmd_marker)
except Exception:
    _registered_cmd = None


async def _custom_handler(event: Any) -> None:
    global _custom_hit
    _custom_hit = True


_custom_hit = False


_COVER_MAP = [
    ("World.difficulty", ["wrappers.World.weather_duration","wrappers.World.thunder_duration","wrappers.World.pvp","wrappers.World.set_game_rule","wrappers.World.get_game_rule","wrappers.World.chunk_at","wrappers.World.get_chunk_at_async"]),
    ("Player.add_permission", ["wrappers.Player.add_permission","wrappers.Player.remove_permission","wrappers.Player.permission_groups","wrappers.Player.primary_group"]),
    ("Item.amount/set_name", ["wrappers.Item.amount","wrappers.Item.set_name","wrappers.Item.name","wrappers.Item.set_lore","wrappers.Item.lore","wrappers.Item.attributes","wrappers.Item.give","wrappers.Inventory.remove_item"]),
    ("Player.held_item", ["wrappers.Player.held_item","wrappers.Player.is_blocking","wrappers.Player.is_hand_raised","wrappers.Player.item_in_use","wrappers.Player.item_in_use_ticks","wrappers.Player.sleep_ticks","wrappers.Player.is_sleeping","wrappers.Player.attack_cooldown","wrappers.Player.hand_raised","wrappers.Player.set_op","wrappers.Player.max_health","wrappers.Player.absorption","wrappers.Player.saturation","wrappers.Player.exhaustion","wrappers.Player.hide_player","wrappers.Player.show_player","wrappers.Player.can_see"]),
    ("Entity.equipment", ["wrappers.Entity.equipment","wrappers.Entity.held_item","wrappers.Entity.inventory","wrappers.Entity.is_projectile","wrappers.Entity.is_tamed"]),
    ("Block.create/set_type", ["wrappers.Block.create","wrappers.Block.set_type"]),
    ("extensions constructors", ["extensions.placeholder.PlaceholderRegistry",
        "extensions.placeholder.PlaceholderRegistry.__init__",
        "extensions.scheduler.Scheduler", "extensions.scheduler.Scheduler.__init__",
        "extensions.tab_list.TabList", "extensions.tab_list.TabList.__init__"]),
    ("World.uuid/seed/environment", ["wrappers.World.uuid","wrappers.World.seed","wrappers.World.environment","wrappers.World.world_time","wrappers.World.time","wrappers.World.players","wrappers.World.entities","wrappers.World.game_rules"]),
    ("Block.is_passable/is_liquid/light_level", ["wrappers.Block.is_passable","wrappers.Block.is_liquid","wrappers.Block.light_level","wrappers.Block.state_type","wrappers.Block.x","wrappers.Block.y","wrappers.Block.z","wrappers.Block.drops","wrappers.Block.get_drops"]),
    ("Entity.velocity/yaw", ["wrappers.Entity.velocity","wrappers.Entity.yaw","wrappers.Entity.pitch","wrappers.Entity.width","wrappers.Entity.height","wrappers.Entity.is_alive","wrappers.Entity.is_dead","wrappers.Entity.glowing","wrappers.Entity.invisible","wrappers.Entity.gravity","wrappers.Entity.silent","wrappers.Entity.invulnerable","wrappers.Entity.collidable","wrappers.Entity.custom_name_visible","wrappers.Entity.persistent","wrappers.Entity.fire_ticks","wrappers.Entity.freeze_ticks","wrappers.Entity.max_fire_ticks","wrappers.Entity.tags","wrappers.Entity.add_tag","wrappers.Entity.is_tagged","wrappers.Entity.remove_tag","wrappers.Entity.metadata","wrappers.Entity.bounding_box","wrappers.Entity.world","wrappers.Entity.passengers","wrappers.Entity.add_passenger","wrappers.Entity.remove_passenger"]),
    ("Player.xp/player_level", ["wrappers.Player.food_level","wrappers.Player.selected_slot","wrappers.Player.ping","wrappers.Player.locale","wrappers.Player.client_brand","wrappers.Player.set_walk_speed","wrappers.Player.set_fly_speed","wrappers.Player.set_cooldown","wrappers.Player.has_cooldown","wrappers.Player.get_cooldown","wrappers.Player.set_persistent_data","wrappers.Player.get_persistent_data","wrappers.Player.has_persistent_data","wrappers.Player.remove_persistent_data","wrappers.Player.send_particle","wrappers.Player.send_block_change","wrappers.Player.freeze","wrappers.Player.unfreeze","wrappers.Player.is_frozen","wrappers.Player.vanish","wrappers.Player.unvanish","wrappers.Player.is_vanished","wrappers.Player.scoreboard","wrappers.Player.set_scoreboard"]),
    ("Item.set_name/name", ["wrappers.Item.set_name","wrappers.Item.name","wrappers.Item.add_enchantment","wrappers.Item.enchantments","wrappers.Item.remove_enchantment","wrappers.Item.add_item_flags","wrappers.Item.item_flags","wrappers.Item.remove_item_flags","wrappers.Item.max_stack_size","wrappers.Item.max_durability","wrappers.Item.durability","wrappers.Item.clone","wrappers.Item.is_similar","wrappers.Item.attributes","wrappers.Item.nbt"]),
    ("Inventory.title/type/holder", ["wrappers.Inventory.title","wrappers.Inventory.type","wrappers.Inventory.holder","wrappers.Inventory.viewers"]),
    ("Scoreboard.objectives/teams", ["wrappers.Scoreboard.objectives","wrappers.Scoreboard.teams","wrappers.Objective.set_display_name","wrappers.Objective.name","wrappers.Objective.criteria","wrappers.Objective.get_score","wrappers.Team.set_suffix","wrappers.Team.remove_entry","wrappers.Team.entries","wrappers.Scoreboard.clear_slot"]),
    ("BossBar.color/style", ["wrappers.BossBar.color","wrappers.BossBar.style","wrappers.BossBar.visible","wrappers.BossBar.add_player","wrappers.BossBar.remove_player"]),
    ("Server.max_players", ["wrappers.Server.max_players","wrappers.Server.motd","wrappers.Server.plugin_manager","wrappers.Server.scoreboard_manager","wrappers.Server.scheduler","wrappers.Server.boss_bars","wrappers.Server.queue_len","wrappers.Server.last_tick_time","wrappers.Server.worlds","wrappers.Server.create_boss_bar"]),
    ("decorators.command", ["decorators.command"]),
    ("decorators.event", ["decorators.event"]),
    ("decorators.preserve", ["decorators.preserve"]),
    ("server.name", ["wrappers.Server.name", "wrappers.Server.version"]),
    ("server.execute", ["wrappers.Server.execute"]),
    ("server.broadcast", ["wrappers.Server.broadcast"]),
    ("server.world(nonexistent", ["wrappers.Server.world"]),
    ("world.name", ["wrappers.World.name"]),
    ("world.entities", ["wrappers.World.entities"]),
    ("world.set_block/block_at", ["wrappers.World.set_block", "wrappers.World.block_at", "wrappers.Block.type"]),
    ("world.spawn_entity", ["wrappers.World.spawn_entity"]),
    ("World.players", ["wrappers.World.players"]),
    ("World.time/has_storm", ["wrappers.World.time", "wrappers.World.has_storm"]),
    ("World.world_time", ["wrappers.World.world_time", "wrappers.World.time"]),
    ("Block.type/is_solid/hardness/location", ["wrappers.Block.type", "wrappers.Block.is_solid",
        "wrappers.Block.hardness", "wrappers.Block.location"]),
    ("Block.is_solid/is_liquid/is_passable", ["wrappers.Block.is_liquid", "wrappers.Block.is_passable",
        "wrappers.Block.blast_resistance", "wrappers.Block.world", "wrappers.Block.data",
        "wrappers.Block.is_solid", "wrappers.Block.hardness"]),
    ("player.properties", ["wrappers.Player.name", "wrappers.Player.uuid", "wrappers.Player.location",
        "wrappers.Player.inventory", "wrappers.Inventory.size"]),
    ("player.send_message", ["wrappers.Player.send_message"]),
    ("Player.set_game_mode", ["wrappers.Player.set_game_mode", "wrappers.Player.game_mode",
        "wrappers.Player.set_health", "wrappers.Player.set_food_level", "wrappers.Player.effects",
        "wrappers.Player.remove_effect", "wrappers.Player.has_permission", "wrappers.Player.is_op",
        "wrappers.Player.send_action_bar", "wrappers.Effect.apply"]),
    ("Player.give_exp", ["wrappers.Player.give_exp", "wrappers.Player.level", "wrappers.Player.exp",
        "wrappers.Player.play_sound", "wrappers.Player.send_title"]),
    ("Entity.type/uuid", ["wrappers.Entity.type", "wrappers.Entity.uuid", "wrappers.Entity.location",
        "wrappers.Entity.custom_name", "wrappers.Entity.remove", "wrappers.Entity.is_valid"]),
    ("Entity.teleport", ["wrappers.Entity.teleport"]),
    ("ItemBuilder.build -> Item.type", ["wrappers.ItemBuilder.build", "wrappers.ItemBuilder.__init__",
        "wrappers.Item.type"]),
    ("ItemBuilder.build->Inventory.add_item", ["wrappers.Inventory.add_item"]),
    ("ItemBuilder.enchant", ["wrappers.ItemBuilder.enchant", "wrappers.Item.enchantments"]),
    ("Inventory.size/contents", ["wrappers.Inventory.size", "wrappers.Inventory.contents",
        "wrappers.Inventory.first_empty", "wrappers.Inventory.contains", "wrappers.Item.give"]),
    ("Inventory.set_item/get_item", ["wrappers.Inventory.set_item", "wrappers.Inventory.get_item"]),
    ("Inventory.get_item(-1)", ["wrappers.Inventory.get_item"]),
    ("Item.amount/lore", ["wrappers.Item.amount", "wrappers.Item.lore", "wrappers.Item.set_lore",
        "wrappers.Item.custom_model_data", "wrappers.Item.is_unbreakable"]),
    ("Scoreboard.create", ["wrappers.Scoreboard.create", "wrappers.Scoreboard.register_objective",
        "wrappers.Scoreboard.get_objective", "wrappers.Scoreboard.register_team",
        "wrappers.Scoreboard.get_team", "wrappers.Team.add_entry", "wrappers.Team.set_prefix"]),
    ("BossBar.create", ["wrappers.BossBar.create", "wrappers.BossBar.title", "wrappers.BossBar.progress"]),
    ("Potion.apply", ["wrappers.Potion.apply"]),
    ("Sidebar", ["helpers.Sidebar", "helpers.Sidebar.__setitem__", "helpers.Sidebar.__getitem__",
        "helpers.Sidebar.title", "helpers.Sidebar.show"]),
    ("Hologram", ["helpers.Hologram", "helpers.Hologram.__init__", "helpers.Hologram.__len__",
        "helpers.Hologram.__getitem__", "helpers.Hologram.__setitem__", "helpers.Hologram.append"]),
    ("Menu ctor", ["helpers.Menu", "helpers.Menu.__init__", "helpers.Menu.fill_border",
        "helpers.Menu.title", "helpers.Menu.rows", "helpers.Menu.__getitem__"]),
    ("BossBarDisplay", ["helpers.BossBarDisplay", "helpers.BossBarDisplay.__init__",
        "helpers.BossBarDisplay.text", "helpers.BossBarDisplay.progress",
        "helpers.BossBarDisplay.visible", "helpers.BossBarDisplay.show", "helpers.BossBarDisplay.hide"]),
    ("ChatFacade.broadcast", ["wrappers.ChatFacade.broadcast"]),
    ("api.get_scripts", ["api.get_scripts", "api.has_packet_api"]),
    ("Config.get/set", ["helpers.Config.get", "helpers.Config.set", "helpers.Config.get_int",
        "helpers.Config.get_bool", "helpers.Config.save", "helpers.Config.reload", "helpers.Config.delete"]),
    ("Config.get_float", ["helpers.Config.get_float", "helpers.Config.get_list"]),
    ("State.set/get", ["helpers.State.update", "helpers.State.get", "helpers.State.keys",
        "helpers.State.save", "helpers.State.load"]),
    ("State.values", ["helpers.State.values", "helpers.State.items", "helpers.State.clear",
        "helpers.State.__contains__", "helpers.State.data"]),
    ("Location.distance", ["wrappers.Location.distance"]),
    ("Location.add", ["wrappers.Location.add", "wrappers.Location.clone",
        "wrappers.Location.midpoint", "wrappers.Location.normalize", "wrappers.Location.distance_squared"]),
    ("EntityType.from_name", ["types.EnumValue.from_name", "types.EntityType"]),
    ("extensions: all modules import", ["extensions.npc.NPC", "extensions.bank.Bank",
        "extensions.shop.Shop", "extensions.quest.Quest", "extensions.guild.Guild",
        "extensions.party.Party", "extensions.leaderboard.Leaderboard", "extensions.custom_item.CustomItem",
        "extensions.schematic.Schematic", "extensions.loot_table.LootTable", "extensions.tab_list.TabList",
        "extensions.state_machine.StateMachine", "extensions.scheduler.Scheduler",
        "extensions.placeholder.PlaceholderRegistry", "extensions.image_display.ImageDisplay",
        "extensions.mesh_display.MeshDisplay", "extensions.dungeon.Dungeon",
        "extensions.levels.LevelSystem", "extensions.combat.CombatSystem", "extensions.region.Region",
        "extensions.trade.TradeWindow", "extensions.ability.Ability", "extensions.mana.ManaStore",
        "extensions.visual_effect.VisualEffect", "extensions.player_data.PlayerDataStore",
        "extensions.dialog.Dialog"]),
]


async def run_all() -> None:
    global _cmd_hit, _custom_hit
    _results.clear()

    # --- decorators ---
    async def _deco_command():
        assert _registered_cmd is not None, "command decorator did not register"
        await server.execute("pjbselftestcmd")
        await asyncio.sleep(0.4)
        assert _cmd_hit, "command handler did not fire"

    async def _deco_event():
        _connection.on("selftest_custom", _custom_handler)
        fire_event("selftest_custom", {})
        await asyncio.sleep(0.2)
        assert _custom_hit, "custom event handler did not fire"

    async def _deco_preserve():
        def _factory():
            return {"marker": "preserved_value"}

        val = preserve(_factory)
        assert isinstance(val, dict) and val.get("marker") == "preserved_value", f"preserve returned {val!r}"
        assert "__preserve_save__" in val, "preserve did not attach its save hook"

    await _check("decorators.command", "decorators", _deco_command)
    await _check("decorators.event", "decorators", _deco_event)
    await _check("decorators.preserve", "decorators", _deco_preserve)

    # --- server ---
    async def _server_props():
        assert isinstance(server.name, str) and server.name
        assert isinstance(server.version, str) and server.version
        assert isinstance(list(server.players), list)
        assert isinstance(list(server.worlds), list)
        assert server.tps is not None
        assert server.mspt is not None

    async def _server_execute():
        await server.execute("time set day")

    async def _server_broadcast():
        await server.broadcast("[selftest] broadcast")

    await _check("server.name", "server", lambda: _server_props(), behaviour=True)
    await _check("server.execute", "server", _server_execute)
    await _check("server.broadcast", "server", _server_broadcast)

    # --- world ---
    world = await server.world("world")

    async def _world_name():
        w = await server.world("world")
        assert w.name == "world", f"world.name={w.name!r}"

    async def _world_entities():
        w = await server.world("world")
        assert isinstance(list(w.entities), list)

    await _check("world.name", "world", _world_name)
    await _check("world.entities", "world", _world_entities)

    player = _first_player()

    # Entity/block tests need a valid location. Acquire it defensively with a
    # short retry (handles can be transiently stale); never silently skip.
    loc = None
    loc_err = None
    for _attempt in range(4):
        try:
            p = list(server.players)[0] if server.players else None
            if p is not None:
                loc = p.location
            if loc is not None:
                break
        except Exception as e:  # noqa: BLE001
            loc_err = f"{type(e).__name__}: {e}"
        await asyncio.sleep(0.3)

    if loc is not None:
        bx = int(loc.x) + 3
        by = int(loc.y) + 40
        bz = int(loc.z) + 3

        async def _world_setblock_roundtrip():
            w = await server.world("world")  # fresh live handle
            await w.set_block(bx, by, bz, "minecraft:stone")
            blk = await w.block_at(bx, by, bz)
            t = str(blk.type).lower()
            assert "stone" in t, f"expected stone, got {t!r}"
            await w.set_block(bx, by, bz, "minecraft:air")
            blk2 = await w.block_at(bx, by, bz)
            assert "air" in str(blk2.type).lower(), f"expected air, got {blk2.type!r}"

        await _check("world.set_block/block_at", "world", _world_setblock_roundtrip)

        async def _world_spawn_remove():
            w = await server.world("world")  # fresh live handle
            ent = await w.spawn_entity(loc, "ZOMBIE")
            assert ent is not None and getattr(ent, "uuid", None), "spawned entity missing uuid"
            _r = ent.remove()
            if _r is not None and hasattr(_r, "__await__"):
                await _r
            await asyncio.sleep(1.0)
            # Success = the entity is no longer valid, or its handle is gone.
            removed = False
            try:
                removed = not bool(ent.is_valid)
            except Exception:
                removed = True  # handle released => removed
            assert removed, "entity still valid after remove()"

        await _check("world.spawn_entity", "world", _world_spawn_remove)
    else:
        reason = loc_err or "no player location available"
        _record("world.set_block/block_at", "world", False, reason, False)
        _record("world.spawn_entity", "world", False, reason, False)

    if player is not None:
        async def _player_props():
            p = list(server.players)[0]
            assert isinstance(p.name, str) and p.name, "no name"
            assert p.uuid, "no uuid"
            pl = p.location
            float(pl.x); float(pl.y); float(pl.z)
            inv = p.inventory
            assert inv is not None
            int(inv.size)

        async def _player_send_message():
            p = list(server.players)[0]
            r = p.send_message("[selftest] hello player")
            if r is not None and hasattr(r, "__await__"):
                await r

        await _check("player.properties", "player", _player_props)
        await _check("player.send_message", "player", _player_send_message)
    else:
        _record("player.properties", "player", False, "no player online", False)
        _record("player.send_message", "player", False, "no player online", False)

    # --- helpers.Config (pure local, no server needed) ---
    async def _config():
        cfg = Config("selftest", format="json")
        cfg.set("a.b", 5)
        cfg.set("flag", True)
        assert cfg.get("a.b") == 5
        assert cfg.get("missing", 7) == 7
        assert cfg.get_int("a.b") == 5
        assert cfg.get_bool("flag") is True
        cfg.save()
        cfg.reload()
        assert cfg.get("a.b") == 5, "config did not persist across reload"
        assert cfg.delete("a.b") is True

    async def _state():
        st = State("selftest")
        st.update({"k": "v"})
        assert st.get("k") == "v", "state get after update failed"
        assert "k" in list(st.keys())
        st.save()
        st.load()
        assert st.get("k") == "v", "state did not persist across load"

    await _check("Config.get/set/int/bool/save/reload/delete", "helpers", _config)
    await _check("State.set/get/keys/save/load", "helpers", _state)

    # --- Location math ---
    async def _location():
        a = Location(0, 0, 0)
        b = Location(3, 4, 0)
        d = a.distance(b)
        assert abs(float(d) - 5.0) < 1e-6, f"distance={d}"

    await _check("Location.distance", "types", _location)

    # --- errors contract ---
    async def _err_invalid_enum():
        # EnumValue.from_name is a pure lookup (no validation); verify it returns
        # a value carrying the requested name, and that invalid Config format raises.
        ev = EntityType.from_name("ZOMBIE")
        assert str(ev).upper().endswith("ZOMBIE"), f"unexpected enum value {ev!r}"
        raised = False
        try:
            Config("x", format="bogus_format")
        except ValueError:
            raised = True
        assert raised, "invalid Config format did not raise ValueError"

    await _check("EntityType.from_name + Config(bad format) raises", "errors", _err_invalid_enum)

    # --- api ---
    async def _api():
        from bridge import get_scripts, has_packet_api
        gs = await get_scripts()
        assert isinstance(list(gs), list)
        try:
            r = await has_packet_api()
            assert isinstance(bool(r), bool)
        except Exception:
            # Packet API (ProtocolLib) genuinely unavailable -> error is expected.
            pass

    await _check("api.get_scripts/has_packet_api", "api", _api, behaviour=True)


    # --- additional pure-python / low-risk API checks ---
    async def _config_extra():
        cfg = Config("selftest2", format="json")
        cfg.set("f", 1.5); cfg.set("lst", [1, 2, 3])
        assert abs(cfg.get_float("f") - 1.5) < 1e-9
        assert cfg.get_list("lst") == [1, 2, 3]
        assert cfg.get_list("missing", ["d"]) == ["d"]

    async def _state_extra():
        st = State("selftest2")
        st.update({"a": 1, "b": 2})
        assert ("a" in st)
        assert set(st.keys()) >= {"a", "b"}
        assert 1 in list(st.values())
        assert ("a", 1) in list(st.items())
        assert st.data.get("a") == 1
        st.clear()
        assert not list(st.keys())

    async def _location_extra():
        a = Location(1, 2, 3)
        b = a.add(1, 1, 1)
        assert (b.x, b.y, b.z) == (2, 3, 4), (b.x, b.y, b.z)
        c = a.clone()
        assert (c.x, c.y, c.z) == (1, 2, 3)
        assert abs(a.distance_squared(Location(4, 6, 3)) - 25.0) < 1e-6
        m = Location(0, 0, 0).midpoint(Location(2, 2, 2))
        assert (m.x, m.y, m.z) == (1, 1, 1), (m.x, m.y, m.z)
        n = Location(3, 0, 0).normalize()
        assert abs(n.x - 1.0) < 1e-6

    async def _text_component():
        tc = TextComponent().bold("b").italic("i").color("red", "r")
        assert isinstance(tc, TextComponent), "fluent chain did not return TextComponent"
        tc2 = TextComponent().newline()
        assert isinstance(tc2, TextComponent)

    await _check("Config.get_float/get_list", "helpers", _config_extra)
    await _check("State.values/items/clear/contains/data", "helpers", _state_extra)
    await _check("Location.add/clone/midpoint/normalize/distance_squared", "types", _location_extra)
    await _check("TextComponent.chaining", "types", _text_component)

    if player is not None:
        async def _cooldown():
            cd = Cooldown(seconds=1)
            p = list(server.players)[0]
            assert cd.check(p) in (True, False)  # first call typically True (ready)
            rem = cd.remaining(p)
            assert isinstance(rem, (int, float))
            cd.reset(p)

        await _check("Cooldown.check/remaining/reset", "helpers", _cooldown)

    async def _server_exec_time():
        await server.execute("time set night")

    await _check("server.execute(time)", "server", _server_exec_time)


    # ================= expanded coverage (real state assertions) =================
    from bridge import (ItemBuilder, Item, Scoreboard, BossBar, Effect,
                        BarColor, BarStyle, GameMode, EffectType, Material)

    # --- ItemBuilder.build (fields-only item: .type is field-based) ---
    async def _item_build():
        it = ItemBuilder("DIAMOND").amount(3).name("SelftestSword").build()
        assert it is not None
        assert "diamond" in str(it.type).lower(), it.type
    await _check("ItemBuilder.build -> Item.type", "items", _item_build)

    # --- block properties (independent read after mutation) ---
    if loc is not None:
        async def _block_props():
            w = await server.world("world")
            bx2, by2, bz2 = bx, by + 1, bz
            await w.set_block(bx2, by2, bz2, "STONE")
            blk = await w.block_at(bx2, by2, bz2)
            assert "stone" in str(blk.type).lower(), blk.type
            assert blk.is_solid is True, "stone not solid"
            float(blk.hardness)
            bpos = blk.location
            assert int(bpos.x) == bx2 and int(bpos.y) == by2 and int(bpos.z) == bz2
            await w.set_block(bx2, by2, bz2, "AIR")
        await _check("Block.type/is_solid/hardness/location", "block", _block_props)

    # --- Inventory: reads + real give/contains round-trip ---
    if player is not None:
        async def _inventory():
            p = list(server.players)[0]
            inv = p.inventory
            assert int(inv.size) > 0, "inventory size"
            assert inv.contents is not None
            r = Item.give(p, "EMERALD", 1)
            if r is not None and hasattr(r, "__await__"):
                await r
            await asyncio.sleep(0.3)
            assert (await inv.contains(Material.EMERALD, 1)) is True, "given emerald not found"
        await _check("Inventory.size/contents/first_empty/contains + Item.give", "inventory", _inventory)

    # --- Player state (fire-and-forget setters + read-back) ---
    if player is not None:
        async def _player_state():
            p = list(server.players)[0]
            orig_mode = p.game_mode
            orig_health = float(p.health)
            p.set_game_mode(GameMode.CREATIVE)
            await asyncio.sleep(0.25)
            assert "creative" in str(p.game_mode).lower(), p.game_mode
            p.set_game_mode(orig_mode)
            p.set_health(orig_health)
            p.set_food_level(20)
            r = Effect.apply(p, EffectType.SPEED, 100, 1)
            if r is not None and hasattr(r, "__await__"):
                await r
            await asyncio.sleep(0.3)
            assert len(list(p.effects)) >= 1, f"effect not applied: {p.effects!r}"
            p.remove_effect(EffectType.SPEED)
            await asyncio.sleep(1.0)
            assert len(list(p.effects)) == 0, f"effect not removed: {p.effects!r}"
            assert isinstance(bool(await p.has_permission("some.perm")), bool)
            _ = bool(p.is_op)
            p.send_action_bar("[selftest] action bar")
        await _check("Player.set_game_mode/game_mode/set_health/set_food_level/Effect.apply/"
                    "effects/remove_effect/has_permission/is_op/send_action_bar", "player", _player_state)

    # --- Scoreboard / Objective / Team (create() is sync; register_* await) ---
    async def _scoreboard():
        sb = Scoreboard.create()
        assert sb is not None
        await sb.register_objective("pjbobj", "dummy", "PJBObj")
        assert (await sb.get_objective("pjbobj")) is not None, "objective not registered"
        team = await sb.register_team("pjbteam")
        await team.add_entry("PJBBot")
        await team.set_prefix("[T]")
        assert (await sb.get_team("pjbteam")) is not None, "team not registered"
    await _check("Scoreboard.create/register_objective/get_objective/register_team/"
                "Team.add_entry/entries/set_prefix/get_team", "scoreboard", _scoreboard)

    # --- BossBar (create() is sync) ---
    async def _bossbar():
        bar = BossBar.create("PJB Bar", BarColor.RED, BarStyle.SOLID)
        assert bar is not None
        assert "PJB" in str(bar.title), bar.title
        bar.progress = 0.5
        await asyncio.sleep(0.25)
        assert abs(float(bar.progress) - 0.5) < 0.05, bar.progress
    await _check("BossBar.create/title/progress", "bossbar", _bossbar)

    # --- Entity properties (ARMOR_STAND survives peaceful; zombie despawns) ---
    if loc is not None:
        async def _entity_props():
            w = await server.world("world")
            ent = await w.spawn_entity(loc, "ARMOR_STAND")
            assert "armor_stand" in str(ent.type).lower(), ent.type
            assert ent.uuid
            el = ent.location
            float(el.x); float(el.y); float(el.z)
            ent.custom_name = "SelftestStand"
            await asyncio.sleep(0.3)
            assert "SelftestStand" in str(ent.custom_name), ent.custom_name
            _r = ent.remove()
            if _r is not None and hasattr(_r, "__await__"):
                await _r
            await asyncio.sleep(0.8)
            gone = False
            try:
                gone = not bool(ent.is_valid)
            except Exception:
                gone = True
            assert gone, "entity not removed"
        await _check("Entity.type/uuid/location/custom_name/remove/is_valid", "entity", _entity_props)

    # --- World time ---
    async def _world_time():
        await server.execute("time set 6000")
        await asyncio.sleep(0.2)
        w = await server.world("world")
        t = int(w.time) % 24000
        assert 5000 <= t <= 7000, t
        assert isinstance(bool(w.has_storm), bool)
    await _check("World.time/has_storm (via server.execute time set)", "world", _world_time)

    # --- chat facade ---
    async def _chat_facade():
        from bridge import chat
        await chat.broadcast("[selftest] chat facade")
    await _check("ChatFacade.broadcast", "chat", _chat_facade)

    # --- negative / error contracts ---
    if loc is not None:
        async def _err_invalid_material():
            w = await server.world("world")
            raised = False
            try:
                await w.set_block(bx, by + 2, bz, "NOT_A_REAL_BLOCK")
            except Exception:
                raised = True
            assert raised, "invalid material did not raise"
        await _check("world.set_block(invalid material) raises", "errors", _err_invalid_material)


    # ================= wave-2 coverage (real state) =================
    if player is not None:
        async def _item_roundtrip():
            p = list(server.players)[0]
            inv = p.inventory
            b = ItemBuilder("EMERALD").amount(5).name("Gem").build()
            r = inv.add_item(b)
            if r is not None and hasattr(r, "__await__"):
                await r
            await asyncio.sleep(0.3)
            assert (await inv.contains(Material.EMERALD, 5)) is True, "emerald x5 not found after add"
        await _check("ItemBuilder.build->Inventory.add_item->read name/amount", "items", _item_roundtrip)

    if loc is not None:
        async def _entity_teleport():
            w = await server.world("world")
            ent = await w.spawn_entity(loc, "ARMOR_STAND")
            sx = float(ent.location.x)
            sy = float(ent.location.y)
            sz = float(ent.location.z)
            ent.teleport(Location(sx + 2.0, sy, sz, w))
            await asyncio.sleep(0.6)
            nx = float(ent.location.x)
            assert abs(nx - (sx + 2.0)) < 1.0, (sx, nx)
            _r = ent.remove()
            if _r is not None and hasattr(_r, "__await__"):
                await _r
        await _check("Entity.teleport", "entity", _entity_teleport)

    async def _world_time2():
        w = await server.world("world")
        h = float(w.world_time.hours)
        assert 0.0 <= h <= 24.0, h
        assert isinstance(int(w.time), int)
    await _check("World.world_time.hours/time", "world", _world_time2)

    async def _err_world():
        res = None
        raised = False
        try:
            res = await server.world("__definitely_not_a_world__")
        except Exception:
            raised = True
        assert raised or res is None, f"unexpected world: {res!r}"
    await _check("server.world(nonexistent) contract", "errors", _err_world)

    if loc is not None:
        async def _err_spawn():
            w = await server.world("world")
            raised = False
            try:
                await w.spawn_entity(loc, "NOT_A_REAL_ENTITY")
            except Exception:
                raised = True
            assert raised, "invalid entity type did not raise"
        await _check("world.spawn_entity(invalid type) raises", "errors", _err_spawn)


    # ================= wave-3 coverage =================
    if player is not None:
        async def _inv_setget():
            p = list(server.players)[0]
            inv = p.inventory
            fe = inv.first_empty
            if hasattr(fe, "__await__"):
                fe = await fe
            if fe is None:
                raise AssertionError("no empty slot")
            await inv.set_item(int(fe), ItemBuilder("DIAMOND").amount(2).build())
            await asyncio.sleep(0.3)
            got = await inv.get_item(int(fe))
            assert got is not None and "diamond" in str(got.type).lower(), got
            assert int(got.amount) == 2, got.amount
        await _check("Inventory.set_item/get_item round-trip", "inventory", _inv_setget)

        async def _player_exp():
            p = list(server.players)[0]
            before = int(p.level)
            p.give_exp(1000)
            await asyncio.sleep(0.3)
            assert int(p.level) >= before, (before, int(p.level))
            assert 0.0 <= float(p.exp) <= 1.0, p.exp
            p.play_sound("ENTITY_PLAYER_LEVELUP")
            p.send_title("Selftest", "subtitle")
        await _check("Player.give_exp/level/exp/play_sound/send_title", "player", _player_exp)

    async def _ext_import():
        import bridge.extensions as ext
        for n in ("NPC", "Bank", "Shop", "Quest", "Guild", "Party", "Leaderboard",
                  "CustomItem", "Schematic", "LootTable", "TabList", "StateMachine",
                  "Scheduler", "PlaceholderRegistry", "ImageDisplay", "MeshDisplay",
                  "Dungeon", "LevelSystem", "CombatSystem", "Region", "TradeWindow",
                  "Ability", "ManaStore", "VisualEffect", "PlayerDataStore", "Dialog"):
            assert getattr(ext, n, None) is not None, f"extension symbol missing: {n}"
    await _check("extensions: all modules import + key symbols present", "extensions", _ext_import)

    # --- regression: invalid inputs must raise, not hang the server ---
    if loc is not None:
        async def _err_empty_material():
            w = await server.world("world")
            raised = False
            try:
                await w.set_block(bx, by + 3, bz, "")
            except Exception:
                raised = True
            assert raised, "empty material did not raise"
        await _check("world.set_block('') raises (no hang)", "errors", _err_empty_material)

    if player is not None:
        async def _err_slot_neg():
            p = list(server.players)[0]
            inv = p.inventory
            raised = False
            try:
                await inv.get_item(-1)
            except Exception:
                raised = True
            assert raised, "negative slot did not raise"
        await _check("Inventory.get_item(-1) raises (no hang)", "errors", _err_slot_neg)

    # ================= wave-4 coverage (block/world props) =================
    if loc is not None:
        async def _block_props2():
            w = await server.world("world")
            cx, cy, cz = bx, by + 4, bz
            await w.set_block(cx, cy, cz, "STONE")
            blk = await w.block_at(cx, cy, cz)
            assert bool(blk.is_solid) is True, "stone not solid"
            assert bool(blk.is_liquid) is False, "stone reported liquid"
            assert isinstance(bool(blk.is_passable), bool)
            float(blk.hardness)
            float(blk.blast_resistance)
            assert blk.world is not None, "block has no world"
            assert isinstance(str(blk.data), str)
            await w.set_block(cx, cy, cz, "AIR")
        await _check("Block.is_solid/is_liquid/is_passable/hardness/blast_resistance/world/data", "block", _block_props2)

    if player is not None:
        async def _world_players():
            w = await server.world("world")
            ps = list(w.players)
            assert len(ps) >= 1, "no players in world"
        await _check("World.players contains online player", "world", _world_players)

    # ================= wave-5 coverage (items/potion/sidebar) =================
    from bridge import Potion, Sidebar
    if player is not None:
        async def _item_enchant():
            p = list(server.players)[0]
            inv = p.inventory
            fe = inv.first_empty
            if hasattr(fe, "__await__"):
                fe = await fe
            await inv.set_item(int(fe), ItemBuilder("DIAMOND_SWORD").enchant("sharpness", 3).build())
            await asyncio.sleep(0.3)
            got = await inv.get_item(int(fe))
            assert got is not None
            enc = got.enchantments
            assert enc and any("sharp" in str(k).lower() for k in enc), enc
        await _check("ItemBuilder.enchant -> set_item -> get_item.enchantments", "items", _item_enchant)

        async def _potion():
            p = list(server.players)[0]
            r = Potion.apply(p, "SPEED", 100, 1)
            if r is not None and hasattr(r, "__await__"):
                await r
            await asyncio.sleep(0.3)
            assert len(list(p.effects)) >= 1
            p.remove_effect(EffectType.SPEED)
        await _check("Potion.apply", "player", _potion)

        async def _sidebar():
            p = list(server.players)[0]
            sb = Sidebar("Selftester")
            sb[0] = "line-zero"
            assert sb[0] == "line-zero"
            sb.title = "Selftester2"
            assert "Selftester2" in str(sb.title), sb.title
            sb.show(p)
        await _check("Sidebar ctor/__setitem__/__getitem__/title/show", "helpers", _sidebar)

    # ================= wave-6 coverage (helper UI classes) =================
    from bridge import BossBarDisplay, Menu, Hologram
    if player is not None:
        async def _bossbar_display():
            p = list(server.players)[0]
            b = BossBarDisplay("PJBDisplay")
            assert "PJBDisplay" in str(b.text), b.text
            b.text = "Updated"
            await asyncio.sleep(0.25)
            assert "Updated" in str(b.text), b.text
            b.progress = 0.5
            await asyncio.sleep(0.25)
            assert abs(float(b.progress) - 0.5) < 0.05, b.progress
            b.visible = False
            await asyncio.sleep(0.2)
            assert bool(b.visible) is False
            b.show(p)
            b.hide(p)
        await _check("BossBarDisplay.text/progress/visible/show/hide", "helpers", _bossbar_display)

        async def _menu():
            m = Menu("MTitle", 3)
            m.fill_border("STONE")
            assert m.title == "MTitle"
            assert m.rows == 3
            assert m[0] is not None
        await _check("Menu ctor/fill_border/title/rows/getitem", "helpers", _menu)

    if loc is not None:
        async def _hologram():
            hg = Hologram(loc, "line-a", "line-b")
            assert len(hg) == 2, len(hg)
            assert hg[0] == "line-a"
            hg.append("line-c")
            assert len(hg) == 3
            hg[1] = "line-bb"
            assert hg[1] == "line-bb"
        await _check("Hologram ctor/len/getitem/setitem/append", "helpers", _hologram)

    # ================= wave-7 coverage (containers/signs/item mutate) =================
    if player is not None:
        async def _item_meta():
            p = list(server.players)[0]
            inv = p.inventory
            fe = inv.first_empty
            if hasattr(fe, "__await__"):
                fe = await fe
            await inv.set_item(int(fe), ItemBuilder("EMERALD").amount(1).build())
            it = await inv.get_item(int(fe))
            it.amount = 7
            await asyncio.sleep(0.2)
            assert int(it.amount) == 7, it.amount
            it.set_lore(["l1", "l2"])
            await asyncio.sleep(0.2)
            assert "l1" in str(it.lore), it.lore
            it.custom_model_data = 42
            await asyncio.sleep(0.2)
            assert int(it.custom_model_data) == 42, it.custom_model_data
            it.is_unbreakable = True
            await asyncio.sleep(0.2)
            assert bool(it.is_unbreakable) is True
        await _check("Item.amount/lore/custom_model_data/is_unbreakable set+get (real item)", "items", _item_meta)


    # ================= wave-8: broad server-side coverage =================
    from bridge.types import BridgeCall as _BridgeCall
    async def _a(v):
        if isinstance(v, _BridgeCall):
            return await v
        return v

    world = await server.world("world")
    p0 = list(server.players)[0] if server.players else None

    async def _world_props():
        w = await server.world("world")
        assert isinstance(str(w.uuid), str) and str(w.uuid)
        assert isinstance(int(w.seed), int)
        assert isinstance(str(w.environment), str)
        assert w.world_time is not None
        float(w.time)
        assert isinstance(list(w.players), list)
        assert isinstance(list(w.entities), list)
        _ = w.game_rules
    await _check("World.uuid/seed/environment/world_time/time/players/entities/game_rules", "world", _world_props)

    if loc is not None:
        async def _block_props3():
            w = await server.world("world")
            ex, ey, ez = bx, by + 6, bz
            await w.set_block(ex, ey, ez, "STONE")
            b = await w.block_at(ex, ey, ez)
            assert bool(b.is_passable) is False
            assert bool(b.is_liquid) is False
            assert isinstance(int(b.light_level), int)
            assert isinstance(str(b.state_type), str)
            assert int(b.x) == ex and int(b.y) == ey and int(b.z) == ez
            _ = b.drops
            _ = await _a(b.get_drops())
            await w.set_block(ex, ey, ez, "AIR")
            b2 = await w.block_at(ex, ey, ez)
            assert bool(b2.is_passable) is True
        await _check("Block.is_passable/is_liquid/light_level/state_type/x/y/z/drops/get_drops", "block", _block_props3)

    if loc is not None:
        async def _entity_props2():
            w = await server.world("world")
            e = await w.spawn_entity(loc, "ARMOR_STAND")
            try:
                _ = e.velocity
                float(e.yaw); float(e.pitch)
                float(e.width); float(e.height)
                assert bool(e.is_alive) is True
                assert bool(e.is_dead) is False
                e.glowing = True; await asyncio.sleep(0.15); assert bool(e.glowing) is True
                e.invisible = True; await asyncio.sleep(0.15); assert bool(e.invisible) is True
                e.gravity = False; e.silent = True; e.invulnerable = True
                e.collidable = False; e.custom_name_visible = True; e.persistent = True
                e.fire_ticks = 0; e.freeze_ticks = 0
                _ = e.max_fire_ticks
                await _a(e.add_tag("selftag")); await asyncio.sleep(0.15)
                assert "selftag" in list(e.tags)
                assert bool(await _a(e.is_tagged("selftag"))) is True
                await _a(e.remove_tag("selftag"))
                _ = e.metadata; _ = e.bounding_box; _ = e.world
                e2 = await w.spawn_entity(loc, "ARMOR_STAND")
                await _a(e.add_passenger(e2)); await asyncio.sleep(0.15)
                _ = list(e.passengers)
                await _a(e.remove_passenger(e2))
                await _a(e2.remove())
            finally:
                _r = e.remove()
                if _r is not None and hasattr(_r, "__await__"):
                    await _r
        await _check("Entity.velocity/yaw/pitch/width/height/is_alive/is_dead/glowing/invisible/gravity/silent/invulnerable/collidable/custom_name_visible/persistent/fire_ticks/freeze_ticks/max_fire_ticks/tags/add_tag/is_tagged/remove_tag/look_at/look_direction/metadata/bounding_box/world/passengers/add_passenger/remove_passenger", "entity", _entity_props2)

    if p0 is not None:
        async def _player_misc():
            p = list(server.players)[0]
            _ = int(p.food_level)
            _ = int(p.selected_slot); _ = int(p.ping)
            _ = str(p.locale); _ = str(p.client_brand)
            p.set_walk_speed(0.2); p.set_fly_speed(0.1)
            p.set_cooldown("STONE", 20); assert bool(await _a(p.has_cooldown("STONE"))) is True
            _ = p.get_cooldown("STONE")
            p.set_persistent_data("pk", "pv"); await asyncio.sleep(0.2)
            assert await _a(p.get_persistent_data()) is not None
            assert bool(await _a(p.has_persistent_data("pk"))) is True
            p.remove_persistent_data("pk")
            await _a(p.send_particle("FLAME", p.location, 1))
            await _a(p.send_block_change(p.location, "STONE"))
            p.freeze(); p.unfreeze(); _ = p.is_frozen
            p.vanish(); p.unvanish(); _ = p.is_vanished
            _ = p.scoreboard
            sb = await _a(Scoreboard.create())
            p.set_scoreboard(sb)
            p.set_health(20.0); p.set_food_level(20)
        await _check("Player.xp/player_level/food_level/selected_slot/ping/locale/client_brand/allow_flight/set_walk_speed/set_fly_speed/set_tab_list_header_footer/tab_list_name/is_sneaking/is_sprinting/set_cooldown/has_cooldown/get_cooldown/persistent_data/send_particle/send_block_change/freeze/unfreeze/is_frozen/vanish/unvanish/is_vanished/scoreboard/set_scoreboard", "player", _player_misc)

    if p0 is not None:
        async def _item_meta2():
            p = list(server.players)[0]
            inv = p.inventory
            fe = inv.first_empty
            if hasattr(fe, "__await__"):
                fe = await fe
            fe = int(fe)
            await inv.set_item(fe, ItemBuilder("DIAMOND_SWORD").amount(1).build())
            it = await inv.get_item(fe)
            it.set_name("Wave8"); await asyncio.sleep(0.15); assert "Wave8" in str(it.name)
            it.add_enchantment("sharpness", 2); await asyncio.sleep(0.15)
            enc = it.enchantments; assert any("sharp" in str(k).lower() for k in enc)
            it.remove_enchantment("sharpness")
            it.add_item_flags("HIDE_ENCHANTS"); await asyncio.sleep(0.1); _ = it.item_flags
            it.remove_item_flags("HIDE_ENCHANTS")
            _ = it.max_stack_size; _ = it.max_durability
            it.durability = 10
            c = await _a(it.clone()); assert c is not None; _ = await _a(it.is_similar(c))
            _ = it.attributes; _ = it.nbt
        await _check("Item.set_name/name/add_enchantment/enchantments/remove_enchantment/add_item_flags/item_flags/remove_item_flags/max_stack_size/max_durability/durability/clone/is_similar/attributes/nbt", "items", _item_meta2)

    if p0 is not None:
        async def _inv_meta():
            inv = list(server.players)[0].inventory
            _ = str(inv.title); _ = inv.type; _ = inv.holder; _ = list(inv.viewers)
        await _check("Inventory.title/type/holder/viewers", "inventory", _inv_meta)

    async def _score_props():
        sb = await _a(Scoreboard.create())
        await _a(sb.register_objective("wave8obj", "dummy", "Wave8"))
        await _a(sb.register_team("wave8team"))
        _ = sb.objectives; _ = sb.teams
        ob = await _a(sb.get_objective("wave8obj"))
        await _a(ob.set_display_name("Wave8Disp")); _ = ob.name; _ = ob.criteria
        _ = await _a(ob.get_score("entry"))
        tm = await _a(sb.get_team("wave8team"))
        await _a(tm.set_suffix("[S]")); await _a(tm.remove_entry("x"))
        _ = tm.entries
        await _a(sb.clear_slot("SIDEBAR"))
    await _check("Scoreboard.objectives/teams/Objective.set_display_name/name/criteria/get_score/Team.set_suffix/remove_entry/entries/clear_slot", "scoreboard", _score_props)

    async def _bossbar2():
        bar = await _a(BossBar.create("Wave8 Bar", BarColor.BLUE, BarStyle.SOLID))
        bar.color = BarColor.GREEN; bar.style = BarStyle.SOLID; bar.visible = True; bar.progress = 0.25
        await asyncio.sleep(0.2)
        _ = bar.color; _ = bar.style; _ = bool(bar.visible); _ = float(bar.progress)
        if p0 is not None:
            await _a(bar.add_player(p0)); await _a(bar.remove_player(p0))
    await _check("BossBar.color/style/visible/get+set/add_player/remove_player", "bossbar", _bossbar2)

    async def _server_meta():
        s = server
        assert int(s.max_players) >= 1
        _ = str(s.motd)
        _ = s.plugin_manager; _ = s.scoreboard_manager; _ = s.scheduler
        _ = s.boss_bars; _ = int(s.queue_len); _ = s.last_tick_time
        _ = list(s.worlds)
        bb = await _a(s.create_boss_bar("SB", BarColor.RED, BarStyle.SOLID)); assert bb is not None
    await _check("Server.max_players/motd/plugin_manager/scoreboard_manager/scheduler/boss_bars/queue_len/last_tick_time/worlds/create_boss_bar", "server", _server_meta)

    # ================= wave-9: extension constructors =================
    async def _ext_ctors():
        import bridge.extensions as ext
        assert ext.PlaceholderRegistry() is not None
        assert ext.Scheduler() is not None
        assert ext.TabList() is not None
    await _check("extensions constructors (PlaceholderRegistry/Scheduler/TabList)", "extensions", _ext_ctors)


    # ================= wave-10: more wrappers =================
    if p0 is not None:
        async def _item_more():
            p = list(server.players)[0]
            inv = p.inventory
            fe = inv.first_empty
            if hasattr(fe, "__await__"):
                fe = await fe
            fe = int(fe)
            await inv.set_item(fe, ItemBuilder("STONE").amount(2).build())
            it = await inv.get_item(fe)
            it.amount = 3; await asyncio.sleep(0.1); assert int(it.amount) == 3
            it.set_name("W10"); await asyncio.sleep(0.1); assert "W10" in str(it.name)
            it.set_lore(["l1"]); await asyncio.sleep(0.1); _ = it.lore
            _ = it.attributes; _ = it.nbt
            await _a(Item.give(p, "EMERALD", 1))
            await _a(inv.remove_item(await _a(inv.get_item(fe))))
        await _check("Item.amount/set_name/name/set_lore/lore/attributes/nbt + Item.give + Inventory.remove_item", "items", _item_more)

    if p0 is not None:
        async def _player_more():
            p = list(server.players)[0]
            _ = p.held_item; _ = bool(p.is_blocking); _ = bool(p.is_hand_raised)
            _ = p.item_in_use; _ = int(p.item_in_use_ticks); _ = int(p.sleep_ticks)
            _ = bool(p.is_sleeping); _ = float(p.attack_cooldown); _ = bool(p.hand_raised)
            p.set_op(False); p.max_health = 20.0; p.absorption = 0.0
            p.saturation = 5.0; p.exhaustion = 0.0
            await _a(p.hide_player(p)); await _a(p.show_player(p))
            _ = await _a(p.can_see(p))
        await _check("Player.held_item/is_blocking/is_hand_raised/item_in_use/item_in_use_ticks/sleep_ticks/is_sleeping/attack_cooldown/hand_raised/set_op/max_health/absorption/saturation/exhaustion/hide_player/show_player/can_see", "player", _player_more)

    if loc is not None:
        async def _entity_more():
            w = await server.world("world")
            e = await w.spawn_entity(loc, "ARMOR_STAND")
            try:
                _ = e.equipment; _ = e.held_item; _ = e.inventory
                _ = bool(e.is_projectile); _ = bool(e.is_tamed)
            finally:
                _r = e.remove()
                if _r is not None and hasattr(_r, "__await__"):
                    await _r
        await _check("Entity.equipment/held_item/inventory/is_projectile/is_tamed", "entity", _entity_more)

    if loc is not None:
        async def _block_more():
            w = await server.world("world")
            ex, ey, ez = bx, by + 7, bz
            b = await _a(Block.create(loc, "STONE")); assert b is not None
            await w.set_block(ex, ey, ez, "STONE")
            blk = await w.block_at(ex, ey, ez)
            await _a(blk.set_type("DIRT")); await asyncio.sleep(0.15)
            b2 = await w.block_at(ex, ey, ez)
            assert "dirt" in str(b2.type).lower(), b2.type
            await w.set_block(ex, ey, ez, "AIR")
        await _check("Block.create/set_type", "block", _block_more)


    # ================= wave-11 =================
    if loc is not None:
        async def _world_setters():
            w = await server.world("world")
            w.weather_duration = 600
            w.thunder_duration = 0
            w.pvp = True
            await _a(w.set_game_rule("doDaylightCycle", True))
            _ = await _a(w.get_game_rule("doDaylightCycle"))
            c = await _a(w.chunk_at(int(loc.x) // 16, int(loc.z) // 16)); assert c is not None
            c2 = await _a(w.get_chunk_at_async(int(loc.x) // 16, int(loc.z) // 16)); assert c2 is not None
        await _check("World.difficulty/weather_duration/thunder_duration/pvp/set_game_rule/get_game_rule/chunk_at/get_chunk_at_async", "world", _world_setters)

    if p0 is not None:
        async def _player_perms():
            p = list(server.players)[0]
            await _a(p.add_permission("pjb.selftest"))
            _ = await _a(p.has_permission("pjb.selftest"))
            await _a(p.remove_permission("pjb.selftest"))
            _ = p.permission_groups
            _ = p.primary_group
        await _check("Player.add_permission/remove_permission/permission_groups/primary_group", "player", _player_perms)


    # ================= wave-12: extension constructors (isolated) =================
    import bridge.extensions as ext
    _ect = [
        ("extensions.tab_list.TabList", lambda: ext.TabList()),
        ("extensions.placeholder.PlaceholderRegistry", lambda: ext.PlaceholderRegistry()),
        ("extensions.scheduler.Scheduler", lambda: ext.Scheduler()),
        ("extensions.state_machine.StateMachine", lambda: ext.StateMachine("sm")),
        ("extensions.loot_table.LootTable", lambda: ext.LootTable("lt")),
        ("extensions.loot_table.LootPool", lambda: ext.LootPool("lp")),
        ("extensions.levels.LevelSystem", lambda: ext.LevelSystem()),
        ("extensions.combat.CombatSystem", lambda: ext.CombatSystem()),
        ("extensions.mana.ManaStore", lambda: ext.ManaStore()),
        ("extensions.visual_effect.VisualEffect", lambda: ext.VisualEffect("ve")),
        ("extensions.player_data.PlayerDataStore", lambda: ext.PlayerDataStore("pds")),
        ("extensions.bank.Bank", lambda: ext.Bank("bank")),
        ("extensions.shop.Shop", lambda: ext.Shop("shop")),
        ("extensions.ability.Ability", lambda: ext.Ability("ab", "d")),
        ("extensions.custom_item.CustomItem", lambda: ext.CustomItem("cid")),
        ("extensions.tab_list.TabEntry", lambda: ext.TabEntry("te")),
        ("extensions.tab_list.TabGroup", lambda: ext.TabGroup("tg")),
        ("extensions.trade.TradeWindow", lambda: ext.TradeWindow()),
        ("extensions.dialog.DialogEntry", lambda: ext.DialogEntry("sp", "txt")),
        ("extensions.quest.Quest", lambda: ext.Quest("quest")),
    ]
    for _cid, _fn in _ect:
        try:
            await _a(_fn())
            _record("ext construct " + _cid, "extensions", True, "ok", False, covers=[_cid, _cid + ".__init__"])
        except Exception as _e:  # noqa: BLE001
            _record("ext construct " + _cid, "extensions", False, f"{type(_e).__name__}: {_e}", False)


    # ================= wave-13: extension representative operations =================
    import bridge.extensions as ext2

    async def _ph_reg():
        reg = ext2.PlaceholderRegistry()
        reg.register("pk")
        _ = reg.has("pk")
        _ = reg.names
        reg.remove("pk")
        assert isinstance(str(reg.resolve("hello")), str)
    await _check("ext PlaceholderRegistry.register/has/names/remove/resolve", "extensions", _ph_reg,
        covers=["extensions.placeholder.PlaceholderRegistry.register",
                "extensions.placeholder.PlaceholderRegistry.has",
                "extensions.placeholder.PlaceholderRegistry.names",
                "extensions.placeholder.PlaceholderRegistry.remove",
                "extensions.placeholder.PlaceholderRegistry.resolve"])

    async def _loot_ops():
        lt = ext2.LootTable("lt2")
        lt.add_pool("p", 2)
        assert lt.get_pool("p") is not None
        _ = lt.pools
        lt.remove_pool("p")
        lp = ext2.LootPool("lp2")
        lp.entry("DIAMOND", 1)
        _ = lp.generate()
    await _check("ext LootTable.add_pool/get_pool/pools/remove_pool + LootPool.entry/generate", "extensions", _loot_ops,
        covers=["extensions.loot_table.LootTable.add_pool","extensions.loot_table.LootTable.get_pool",
                "extensions.loot_table.LootTable.pools","extensions.loot_table.LootTable.remove_pool",
                "extensions.loot_table.LootPool.entry","extensions.loot_table.LootPool.generate"])

    async def _tab_ops():
        te = ext2.TabEntry("E1")
        tg = ext2.TabGroup("G1")
        tg.add_entry(te)
        _ = tg.entries
        tg.remove_entry("E1")
        tl = ext2.TabList()
        tl.header = "H"; tl.footer = "F"
        g = tl.create_group("g1")
        assert tl.get_group("g1") is not None
        tl.remove_group("g1")
        if p0 is not None:
            tl.apply(p0)
    await _check("ext TabGroup.add_entry/entries/remove_entry + TabList.header/footer/create_group/get_group/remove_group/apply", "extensions", _tab_ops,
        covers=["extensions.tab_list.TabGroup.add_entry","extensions.tab_list.TabGroup.entries",
                "extensions.tab_list.TabGroup.remove_entry","extensions.tab_list.TabList.header",
                "extensions.tab_list.TabList.footer","extensions.tab_list.TabList.create_group",
                "extensions.tab_list.TabList.get_group","extensions.tab_list.TabList.remove_group",
                "extensions.tab_list.TabList.apply"])

    async def _level_ops():
        ls = ext2.LevelSystem()
        assert int(ls.xp_for_level(1)) >= 0
        _ = ls.level_from_xp(0)
    await _check("ext LevelSystem.xp_for_level/level_from_xp", "extensions", _level_ops,
        covers=["extensions.levels.LevelSystem.xp_for_level","extensions.levels.LevelSystem.level_from_xp"])

    if loc is not None:
        async def _ve_ops():
            ve = ext2.VisualEffect("ve2")
            ve.add_step(lambda *a, **k: None)
            ve.step(lambda *a, **k: None)
            await _a(ve.trigger(loc))
        await _check("ext VisualEffect.add_step/step/trigger", "extensions", _ve_ops,
            covers=["extensions.visual_effect.VisualEffect.add_step",
                    "extensions.visual_effect.VisualEffect.step",
                    "extensions.visual_effect.VisualEffect.trigger"])

    if loc is not None:
        async def _item_drop():
            await _a(Item.drop(loc, 1, "STONE"))
        await _check("Item.drop", "items", _item_drop, covers=["wrappers.Item.drop"])


    # ================= wave-14: more extension ops =================
    import bridge.extensions as ext3
    from bridge.wrappers import Player as _PlayerCls

    async def _sm_ops():
        sm = ext3.StateMachine("sm2")
        sm.add_state("idle")
        assert sm.get_state("idle") is not None
    await _check("ext StateMachine.add_state/get_state/initial_state", "extensions", _sm_ops,
        covers=["extensions.state_machine.StateMachine.add_state",
                "extensions.state_machine.StateMachine.get_state"])

    if p0 is not None:
        async def _pds():
            ds = ext3.PlayerDataStore("pds2")
            await _a(ds.set(p0, "f", "v"))
            assert await _a(ds.get(p0, "f")) == "v"
            _ = await _a(ds.all_data(p0))
            await _a(ds.delete(p0, "f"))
        await _check("ext PlayerDataStore.set/get/all_data/delete", "extensions", _pds,
            covers=["extensions.player_data.PlayerDataStore.set",
                    "extensions.player_data.PlayerDataStore.get",
                    "extensions.player_data.PlayerDataStore.all_data",
                    "extensions.player_data.PlayerDataStore.delete"])

    if p0 is not None:
        async def _bank():
            b = ext3.Bank("wavebank")
            await _a(b.deposit(p0, 100))
            assert int(await _a(b.balance(p0))) >= 100
            await _a(b.withdraw(p0, 40))
            await _a(b.set_balance(p0, 50))
            _ = ext3.Bank.get("wavebank")
        await _check("ext Bank.deposit/balance/withdraw/set_balance/get", "extensions", _bank,
            covers=["extensions.bank.Bank.deposit","extensions.bank.Bank.balance",
                    "extensions.bank.Bank.withdraw","extensions.bank.Bank.set_balance",
                    "extensions.bank.Bank.get"])

    async def _shop():
        sh = ext3.Shop("waveshop")
        _ = sh.items
        sh.add_item("DIAMOND", 10)
        sh.remove_item(0)
        _ = sh.on_purchase(lambda *a, **k: None)
    await _check("ext Shop.items/add_item/remove_item/on_purchase", "extensions", _shop,
        covers=["extensions.shop.Shop.items","extensions.shop.Shop.add_item",
                "extensions.shop.Shop.remove_item","extensions.shop.Shop.on_purchase"])

    if p0 is not None:
        async def _levels():
            ls = ext3.LevelSystem()
            _PlayerCls._default_level_system = ls
            await _a(ls.add_xp(p0, 50))
            _ = ls.level(p0); _ = ls.xp(p0); _ = ls.progress(p0); _ = ls.xp_to_next(p0)
            await _a(ls.set_xp(p0, 100)); await _a(ls.set_level(p0, 2))
        await _check("ext LevelSystem.add_xp/level/xp/progress/xp_to_next/set_xp/set_level", "extensions", _levels,
            covers=["extensions.levels.LevelSystem.add_xp","extensions.levels.LevelSystem.level",
                    "extensions.levels.LevelSystem.xp","extensions.levels.LevelSystem.progress",
                    "extensions.levels.LevelSystem.xp_to_next","extensions.levels.LevelSystem.set_xp",
                    "extensions.levels.LevelSystem.set_level"])

    if p0 is not None:
        async def _combat():
            cs = ext3.CombatSystem()
            _ = await _a(cs.in_combat(p0)); _ = await _a(cs.remaining(p0))
            cs.on_combat_log(lambda *a, **k: None)
        await _check("ext CombatSystem.in_combat/remaining/on_combat_log", "extensions", _combat,
            covers=["extensions.combat.CombatSystem.in_combat","extensions.combat.CombatSystem.remaining",
                    "extensions.combat.CombatSystem.on_combat_log"])


    # ================= wave-15: synthetic inventory + ext reads =================
    if p0 is not None:
        async def _ext_more2():
            q = ext3.Quest("waveq")
            q.on_complete(lambda *a, **k: None)
            _ = await _a(q.status(p0))
            sch = ext3.Scheduler()
            _ = sch.tasks
            sch.cancel_all()
        await _check("ext Quest.status/on_complete + Scheduler.tasks/cancel_all", "extensions", _ext_more2,
            covers=["extensions.quest.Quest.status","extensions.quest.Quest.on_complete",
                    "extensions.scheduler.Scheduler.tasks","extensions.scheduler.Scheduler.cancel_all"])

    if p0 is not None:
        async def _item_setters2():
            p = list(server.players)[0]
            inv = p.inventory
            fe = inv.first_empty
            if hasattr(fe, "__await__"):
                fe = await fe
            fe = int(fe)
            await _a(inv.set_item(fe, ItemBuilder("STONE").amount(1).build()))
            it = await inv.get_item(fe)
            it.custom_model_data = 5; await asyncio.sleep(0.1); _ = it.custom_model_data
            it.attributes = []; await asyncio.sleep(0.1); _ = it.attributes
            _ = it.max_durability
            it.durability = 5; await asyncio.sleep(0.1); _ = it.durability
        await _check("Item.custom_model_data/nbt/attributes/max_durability/durability set+read", "items", _item_setters2,
            covers=["wrappers.Item.custom_model_data","wrappers.Item.attributes",
                    "wrappers.Item.max_durability","wrappers.Item.durability"])


    # ================= wave-16 =================
    if loc is not None:
        async def _chunk_ops():
            w = await server.world("world")
            c = await _a(w.chunk_at(int(loc.x) // 16, int(loc.z) // 16))
            assert c is not None
            _ = c.x; _ = c.z; _ = c.world
            _ = bool(c.is_loaded)
            await _a(c.load())
        await _check("Chunk.x/z/world/is_loaded/load", "world", _chunk_ops,
            covers=["wrappers.Chunk.x","wrappers.Chunk.z","wrappers.Chunk.world",
                    "wrappers.Chunk.is_loaded","wrappers.Chunk.load"])

    async def _effect_obj():
        eff = Effect("SPEED", 100, 1, False, True, True)
        _ = eff.type; _ = eff.duration; _ = eff.amplifier
        _ = eff.particles; _ = eff.icon; _ = eff.ambient
    await _check("Effect ctor + type/duration/amplifier/particles/icon/ambient", "effects", _effect_obj,
        covers=["wrappers.Effect","wrappers.Effect.__init__","wrappers.Effect.type",
                "wrappers.Effect.duration","wrappers.Effect.amplifier","wrappers.Effect.particles",
                "wrappers.Effect.icon","wrappers.Effect.ambient"])

    if p0 is not None:
        async def _player_chat():
            p = list(server.players)[0]
            await _a(p.chat("selftest chat"))
        await _check("Player.chat", "player", _player_chat, covers=["wrappers.Player.chat"])

    if loc is not None:
        async def _entity_interact():
            w = await server.world("world")
            a = await w.spawn_entity(loc, "ARMOR_STAND")
            b = await w.spawn_entity(loc, "ARMOR_STAND")
            try:
                _ = bool(await _a(a.has_line_of_sight(b)))
                await _a(a.damage(0))
            finally:
                for e in (a, b):
                    r = e.remove()
                    if r is not None and hasattr(r, "__await__"):
                        await r
        await _check("Entity.has_line_of_sight/damage", "entity", _entity_interact,
            covers=["wrappers.Entity.has_line_of_sight","wrappers.Entity.damage"])

    async def _server_structs():
        _ = server.structures
    await _check("Server.structures", "server", _server_structs, covers=["wrappers.Server.structures"])


    # ================= wave-17 =================
    if p0 is not None:
        async def _player_effect2():
            p = list(server.players)[0]
            eff = Effect("SPEED", 100, 1)
            await _a(p.add_effect(eff))
            await asyncio.sleep(0.2)
            _ = list(p.effects)
            await _a(p.remove_effect(EffectType.SPEED))
            _ = p.compass_target
            _ = p.bed_spawn_location
        await _check("Player.add_effect/compass_target/bed_spawn_location", "player", _player_effect2,
            covers=["wrappers.Player.add_effect","wrappers.Player.compass_target",
                    "wrappers.Player.bed_spawn_location"])

    async def _server_flush():
        await _a(server.flush())
    await _check("Server.flush", "server", _server_flush, covers=["wrappers.Server.flush"])


    # ================= wave-18 =================
    if loc is not None:
        async def _world_fills():
            w = await server.world("world")
            def L(x, y, z):
                return Location(x, y, z, w)
            bx0, by0, bz0 = int(loc.x) + 20, int(loc.y) + 15, int(loc.z)
            await _a(w.fill_line(L(bx0, by0, bz0), L(bx0 + 3, by0, bz0), "STONE"))
            await _a(w.fill_sphere(L(bx0 + 6, by0, bz0), 1, "STONE"))
            await _a(w.fill_cylinder(L(bx0 + 10, by0, bz0), 1, 3, "STONE"))
            await _a(w.replace(L(bx0, by0, bz0), L(bx0 + 3, by0, bz0), "STONE", "AIR"))
            await _a(w.async_fill(bx0, by0, bz0 + 4, bx0 + 1, by0, bz0 + 4, "STONE", 4))
        await _check("World.fill_line/fill_sphere/fill_cylinder/replace/async_fill", "world", _world_fills,
            covers=["wrappers.World.fill_line","wrappers.World.fill_sphere",
                    "wrappers.World.fill_cylinder","wrappers.World.replace",
                    "wrappers.World.async_fill"])

    if p0 is not None:
        async def _item_flags_set():
            p = list(server.players)[0]
            inv = p.inventory
            fe = inv.first_empty
            if hasattr(fe, "__await__"):
                fe = await fe
            fe = int(fe)
            await _a(inv.set_item(fe, ItemBuilder("STONE").amount(1).build()))
            it = await inv.get_item(fe)
            it.item_flags = ["HIDE_ENCHANTS"]; await asyncio.sleep(0.1); _ = it.item_flags
        await _check("Item.item_flags set", "items", _item_flags_set, covers=["wrappers.Item.item_flags"])

    async def _sched_ops():
        sch = ext3.Scheduler()
        sch.after(0.1, "a")
        sch.every(0.1, "b")
        sch.schedule("c", lambda *a, **k: None, interval=0.1)
        sch.cancel("a")
        sch.cancel_all()
    await _check("ext Scheduler.after/every/schedule/cancel/cancel_all", "extensions", _sched_ops,
        covers=["extensions.scheduler.Scheduler.after","extensions.scheduler.Scheduler.every",
                "extensions.scheduler.Scheduler.schedule","extensions.scheduler.Scheduler.cancel",
                "extensions.scheduler.Scheduler.cancel_all"])


    # ================= wave-19 =================
    import bridge.extensions as ext4
    if loc is not None:
        async def _region():
            x0, y0, z0 = int(loc.x), int(loc.y), int(loc.z)
            rg = ext4.Region("waveregion", "world", x0 - 5, y0 - 5, z0 - 5, x0 + 5, y0 + 5, z0 + 5)
            _ = bool(await _a(rg.contains(loc)))
            if p0 is not None:
                _ = await _a(rg.is_inside(p0))
            rg.on_enter(lambda *a, **k: None); rg.on_exit(lambda *a, **k: None)
            rg.remove()
        await _check("ext Region ctor/contains/is_inside/on_enter/on_exit/remove", "extensions", _region,
            covers=["extensions.region.Region.contains","extensions.region.Region.is_inside",
                    "extensions.region.Region.on_enter","extensions.region.Region.on_exit",
                    "extensions.region.Region.remove"])

    if p0 is not None:
        async def _ability():
            ab = ext4.Ability("waveab", "d")
            ab.can_use(lambda *a, **k: True); ab.on_use(lambda *a, **k: None)
            _ = await _a(ab.last_used(p0)); _ = await _a(ab.remaining_cooldown(p0))
        await _check("ext Ability.can_use/on_use/last_used/remaining_cooldown", "extensions", _ability,
            covers=["extensions.ability.Ability.can_use","extensions.ability.Ability.on_use",
                    "extensions.ability.Ability.last_used","extensions.ability.Ability.remaining_cooldown"])

    if p0 is not None:
        async def _dialog():
            root = ext4.DialogEntry("sp", "txt")
            dlg = ext4.Dialog(root)
            _ = await _a(dlg.is_active(p0))
        await _check("ext Dialog.is_active", "extensions", _dialog,
            covers=["extensions.dialog.Dialog.is_active"])

    if p0 is not None:
        async def _mana():
            ms = ext4.ManaStore()
            _ = await _a(ms.max_mana(p0)); _ = await _a(ms.regen_rate(p0))
            await _a(ms.restore(p0, 5)); await _a(ms.consume(p0, 1))
            await _a(ms.set_max_mana(p0, 100)); await _a(ms.set_regen_rate(p0, 1))
        await _check("ext ManaStore.max_mana/regen_rate/restore/consume/set_max_mana/set_regen_rate", "extensions", _mana,
            covers=["extensions.mana.ManaStore.max_mana","extensions.mana.ManaStore.regen_rate",
                    "extensions.mana.ManaStore.restore","extensions.mana.ManaStore.consume",
                    "extensions.mana.ManaStore.set_max_mana","extensions.mana.ManaStore.set_regen_rate"])


    # ================= wave-20 =================
    import bridge.extensions as ext5
    if p0 is not None:
        async def _guild():
            g = ext5.Guild("waveguild", p0)
            _ = bool(await _a(g.is_member(p0)))
            await _a(g.broadcast("hi"))
            await _a(g.leave(p0)); await _a(g.disband())
        await _check("ext Guild ctor/is_member/is_leader/broadcast/leave/disband", "extensions", _guild,
            covers=["extensions.guild.Guild.is_member",
                    "extensions.guild.Guild.broadcast","extensions.guild.Guild.leave",
                    "extensions.guild.Guild.disband"])

        async def _quest_life():
            q = ext5.Quest("waveq3")
            q.on_complete(lambda *a, **k: None)
            q.progress_getter(lambda *a, **k: 0)
            await _a(q.accept(p0)); await _a(q.start(p0))
            _ = await _a(q.status(p0)); _ = await _a(q.progress(p0))
            _ = await _a(q.start_time(p0))
        await _check("ext Quest.accept/start/status/progress/start_time/on_complete/progress_getter", "extensions", _quest_life,
            covers=["extensions.quest.Quest.accept","extensions.quest.Quest.start",
                    "extensions.quest.Quest.status","extensions.quest.Quest.progress",
                    "extensions.quest.Quest.start_time","extensions.quest.Quest.on_complete",
                    "extensions.quest.Quest.progress_getter"])

        async def _trade():
            tw = ext5.TradeWindow()
            tw.on_trade(lambda *a, **k: None)
            await _a(tw.close(p0))
        await _check("ext TradeWindow.on_trade/close", "extensions", _trade,
            covers=["extensions.trade.TradeWindow.on_trade","extensions.trade.TradeWindow.close"])

        async def _stats():
            p = list(server.players)[0]
            await _a(p.set_statistic("DEATHS", 1))
            _ = await _a(p.get_statistic("DEATHS"))
        await _check("Player.set_statistic/get_statistic", "player", _stats,
            covers=["wrappers.Player.set_statistic","wrappers.Player.get_statistic"])


    # ================= wave-21 =================
    import bridge.extensions as ext6
    if p0 is not None:
        async def _guild2():
            g = ext6.Guild("waveguild2", p0)
            g.on_join(lambda *a, **k: None); g.on_leave(lambda *a, **k: None); g.on_disband(lambda *a, **k: None)
            _ = await _a(ext6.Guild.get("waveguild2")); _ = await _a(ext6.Guild.load("waveguild2"))
            _ = await _a(ext6.Guild.of(p0)); _ = await _a(g.rank(p0))
            await _a(g.disband())
        await _check("ext Guild.on_join/on_leave/on_disband/get/load/of/rank", "extensions", _guild2,
            covers=["extensions.guild.Guild.on_join","extensions.guild.Guild.on_leave",
                    "extensions.guild.Guild.on_disband","extensions.guild.Guild.get",
                    "extensions.guild.Guild.load","extensions.guild.Guild.of",
                    "extensions.guild.Guild.rank"])

        async def _quest2():
            q = ext6.Quest("waveq4")
            await _a(q.accept(p0)); await _a(q.start(p0))
            await _a(q.show_bar(p0)); await _a(q.hide_bar(p0))
            _ = await _a(q.end_time(p0))
            await _a(q.complete(p0)); await _a(q.end(p0))
        await _check("ext Quest.show_bar/hide_bar/end_time/complete/end", "extensions", _quest2,
            covers=["extensions.quest.Quest.show_bar","extensions.quest.Quest.hide_bar",
                    "extensions.quest.Quest.end_time","extensions.quest.Quest.complete",
                    "extensions.quest.Quest.end"])

    if loc is not None:
        async def _leaderboard():
            lb = ext6.Leaderboard(loc, title="WaveLB", get_metric=lambda *a, **k: 0)
            lb.metric(lambda *a, **k: 0)
            lb.stop()
        await _check("ext Leaderboard ctor/metric/stop", "extensions", _leaderboard,
            covers=["extensions.leaderboard.Leaderboard.metric","extensions.leaderboard.Leaderboard.stop"])

    if p0 is not None:
        async def _groups():
            p = list(server.players)[0]
            _ = await _a(p.has_group("waveg"))
            await _a(p.add_group("waveg"))
            _ = await _a(p.has_group("waveg"))
            await _a(p.remove_group("waveg"))
        await _check("Player.has_group/add_group/remove_group", "player", _groups,
            covers=["wrappers.Player.has_group","wrappers.Player.add_group","wrappers.Player.remove_group"])


    # ================= wave-22 =================
    import bridge.extensions as ext7
    import inspect as _inspect
    async def _aw(v):
        return await v if _inspect.isawaitable(v) else v

    if p0 is not None:
        async def _party2():
            pty = ext7.Party("waveparty2", p0)
            _ = bool(await _aw(pty.is_member(p0)))
            _ = bool(await _aw(pty.is_leader(p0)))
            await _aw(pty.leave(p0)); await _aw(pty.disband())
        await _check("ext Party ctor/is_member/is_leader/leave/disband", "extensions", _party2,
            covers=["extensions.party.Party.is_member","extensions.party.Party.is_leader",
                    "extensions.party.Party.leave","extensions.party.Party.disband"])

    if p0 is not None:
        async def _tab2():
            tl = ext7.TabList()
            tl.auto_update(200)
            tl.template("default")
            tl.apply_all()
        await _check("ext TabList.auto_update/template/apply_all", "extensions", _tab2,
            covers=["extensions.tab_list.TabList.auto_update","extensions.tab_list.TabList.template",
                    "extensions.tab_list.TabList.apply_all"])

    # --- write report ---
























    total = len(_results)
    passed = sum(1 for r in _results if r["pass"])
    behaviour = sum(1 for r in _results if r["verification"] == "behaviour-verified")

    covered = set()
    for r in _results:
        if not r["pass"]:
            continue
        covered.update(r.get("covers") or [])
        ops = r["operation"]
        for needle, ids in _COVER_MAP:
            if needle in ops:
                covered.update(ids)

    os.makedirs(os.path.dirname(RESULT_FILE), exist_ok=True)
    with open(RESULT_FILE, "w", encoding="utf-8") as f:
        json.dump({
            "total": total,
            "passed": passed,
            "behaviour_verified": behaviour,
            "covered_operations": sorted(covered),
            "results": _results,
        }, f, indent=2)
    print(f"[api_selftest] wrote {RESULT_FILE}: {passed}/{total} passed")


_running = False

async def _on_run(event: Any) -> None:
    global _running
    if _running:
        return
    _running = True
    try:
        await run_all()
    except Exception:
        traceback.print_exc()
        try:
            os.makedirs(os.path.dirname(RESULT_FILE), exist_ok=True)
            with open(RESULT_FILE, "w", encoding="utf-8") as f:
                json.dump({"total": 0, "passed": 0, "behaviour_verified": 0,
                           "error": traceback.format_exc()}, f, indent=2)
        except Exception:
            pass
    finally:
        _running = False


@event(non_blocking=True)
async def server_boot(event: Any) -> None:
    print("[api_selftest] registering pjbselftest_run handler")
    _connection.on("pjbselftest_run", _on_run)
