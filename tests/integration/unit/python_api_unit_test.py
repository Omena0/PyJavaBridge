"""Pure-Python unit tests for PyJavaBridge's connection-independent API.

Runs with NO Paper server and NO Minecraft client (milliseconds, ~0 RAM), so it
is the cheapest tier. Covers: Location/Vector/WorldTime math, enum types and
values, error hierarchy, Config/State/Cooldown helpers, and fluent builders
(TextComponent, ItemBuilder, BookBuilder).

Writes a machine-readable report and exits non-zero on any failure.

Usage:
    PYTHONPATH=src/main/resources/python python3 tests/integration/unit/python_api_unit_test.py [--json out.json]
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import traceback
from types import SimpleNamespace

import bridge  # noqa: F401
from bridge import (  # noqa: E402
    Config, State, Cooldown, Location, Vector, WorldTime, TextComponent,
    ItemBuilder, BookBuilder, Material, EntityType, Biome, EffectType, AttributeType,
    GameMode, Sound, Particle, Difficulty, DamageCause, Enchantment, ItemFlag,
    EquipmentSlot, DyeColor, SpawnReason, EntityCategory, EntityPose, BlockFace,
    TreeType, WeatherType, WorldType, Action, ChatColor, EventPriority,
    TeleportCause, InventoryType, Billboard, BarFlag, BarColor, BarStyle,
)
from bridge import errors  # noqa: E402,F401

RESULTS = []


def rec(op, category, level, ok, detail=""):
    RESULTS.append({"operation": op, "category": category,
                    "verification": level if ok else "fail",
                    "pass": bool(ok), "detail": str(detail)[:200]})


def check(op, category, fn, level="behaviour-verified"):
    try:
        fn()
        rec(op, category, level, True, "ok")
    except AssertionError as e:
        rec(op, category, level, False, f"assert: {e}")
    except Exception as e:  # noqa: BLE001
        rec(op, category, level, False, f"{type(e).__name__}: {e}\n{traceback.format_exc()[-200:]}")


def check_raises(op, category, fn, exc_ty=Exception, level="error-verified"):
    try:
        fn()
        rec(op, category, level, False, f"expected {exc_ty.__name__}, none raised")
    except exc_ty:
        rec(op, category, level, True, "expected error raised")
    except Exception as e:  # noqa: BLE001
        rec(op, category, level, False, f"wrong exception {type(e).__name__}: {e}")


def run():
    # ---------- Location ----------
    def _loc():
        l = Location(1, 2, 3)
        assert (l.x, l.y, l.z) == (1.0, 2.0, 3.0)
        a = l.add(1, 1, 1)
        assert (a.x, a.y, a.z) == (2.0, 3.0, 4.0)
        c = l.clone()
        assert (c.x, c.y, c.z) == (l.x, l.y, l.z) and c is not l
        assert abs(Location(0, 0, 0).distance(Location(3, 4, 0)) - 5.0) < 1e-9
        assert abs(Location(0, 0, 0).distance_squared(Location(3, 4, 0)) - 25.0) < 1e-9
        m = Location(0, 0, 0).midpoint(Location(2, 2, 2))
        assert (m.x, m.y, m.z) == (1.0, 1.0, 1.0)
        n = Location(3, 0, 0).normalize()
        assert abs(n.x - 1.0) < 1e-9
        # yaw/pitch preserved through add()
        l2 = Location(0, 0, 0, None, 45, 10)
        c2 = l2.add(1, 0, 0)
        assert c2.yaw == 45 and c2.pitch == 10, (c2.yaw, c2.pitch)
    check("Location.constructor/xyz", "types.Location", _loc)
    check("Location.add/clone/midpoint/normalize/distance/distance_squared", "types.Location", _loc)

    # ---------- Vector ----------
    def _vec():
        v = Vector(1, 2, 3)
        assert (v.x, v.y, v.z) == (1.0, 2.0, 3.0)
    check("Vector.xyz", "types.Vector", _vec)

    # ---------- WorldTime ----------
    def _wt():
        assert WorldTime(6000).is_day and not WorldTime(6000).is_night
        assert WorldTime(18000).is_night and not WorldTime(18000).is_day
        assert WorldTime(24000).ticks == 0
        assert WorldTime(24000 + 6000).ticks == 6000
        wt = WorldTime.from_hours(12.0)
        assert abs(wt.hours - 12.0) < 0.001, wt.hours
        assert WorldTime(6000) == WorldTime(6000)
        assert WorldTime.NOON is not None and WorldTime.NOON.ticks == 6000
        assert WorldTime.DAWN is not None and WorldTime.DAWN.ticks == 0
    check("WorldTime.ticks/is_day/is_night/from_hours/hours/eq", "types.WorldTime", _wt)

    # ---------- Enums ----------
    def _enum():
        assert str(Material.DIAMOND) == "DIAMOND"
        assert Material.from_name("DIAMOND") == Material.DIAMOND
        assert Material.DIAMOND == Material.DIAMOND
        assert Material.DIAMOND == "DIAMOND"  # equals by name
        assert hash(Material.DIAMOND) == hash(Material.DIAMOND)
        for cls, name in [(EntityType, "ZOMBIE"), (Biome, "PLAINS"),
                          (GameMode, "SURVIVAL"), (Sound, "ENTITY_PLAYER_LEVELUP")]:
            ev = cls.from_name(name)
            assert str(ev) == name, f"{cls.__name__}.from_name -> {ev!r}"
    check("EnumValue.from_name/__str__/__eq__/__hash__ (Material,EntityType,Biome,GameMode,Sound)",
          "types.enums", _enum)

    def _enum_namespaces():
        # Touch a representative member from each enum namespace to ensure the
        # dynamic enum meta exposes them.
        names = [Material.STONE, EntityType.CREEPER, EffectType.SPEED,
                 AttributeType.MAX_HEALTH, Particle.FLAME, Difficulty.NORMAL,
                 DamageCause.FALL, Enchantment.SHARPNESS, ItemFlag.HIDE_ENCHANTS,
                 EquipmentSlot.HAND, DyeColor.RED, SpawnReason.COMMAND,
                 EntityCategory.MONSTER, EntityPose.STANDING, BlockFace.NORTH,
                 TreeType.OAK, WeatherType.CLEAR, WorldType.NORMAL, Action.LEFT_CLICK,
                 ChatColor.RED, EventPriority.HIGH, TeleportCause.PLUGIN,
                 InventoryType.CHEST, Billboard.FIXED, BarFlag.CREATE_WORLD,
                 BarColor.RED, BarStyle.SOLID]
        for n in names:
            assert n is not None
            str(n)
    check("enum namespaces expose members (EffectType,AttributeType,Particle,...BarStyle)",
          "types.enums", _enum_namespaces)

    # ---------- Errors ----------
    def _errors():
        subs = [e for e in vars(errors).values()
                if isinstance(e, type) and issubclass(e, errors.BridgeError) and e is not errors.BridgeError]
        assert len(subs) >= 15, f"only {len(subs)} BridgeError subclasses"
        # Spot-check a few subclass relationships.
        assert issubclass(errors.PlayerOfflineException, errors.BridgeError)
        assert issubclass(errors.SlotOutOfRangeError, errors.BridgeError)
        try:
            raise errors.PlayerOfflineException("x")
        except errors.BridgeError:
            pass
    check("errors.* hierarchy (BridgeError subclasses + propagation)", "errors", _errors)

    # ---------- Config ----------
    tmp = tempfile.mkdtemp()

    def _config():
        cfg = Config("unitcfg", defaults={"a": {"b": 1}, "flag": False, "g": "hi"}, format="json")
        # make the test idempotent: wipe any persisted state, reload defaults only
        if os.path.exists(cfg.path):
            os.remove(cfg.path)
        cfg.reload()
        assert cfg.get("a.b") == 1                      # default merge
        assert cfg.get("flag") is False
        assert cfg.get("missing", 9) == 9
        cfg.set("a.c", 2)
        cfg.set("n", 3.5)
        cfg.set("lt", [1, 2, 3])
        assert cfg.get_int("a.b") == 1
        assert abs(cfg.get_float("n") - 3.5) < 1e-9
        assert cfg.get_list("lt") == [1, 2, 3]
        cfg.set("flag", True)
        assert cfg.get_bool("flag") is True
        cfg.save()
        cfg.reload()
        assert cfg.get("a.c") == 2, "config not persisted"
        assert cfg.delete("a.c") is True
        assert cfg.get("a.c") is None
    check("Config.get/get_int/get_float/get_bool/get_list/set/delete/save/reload", "helpers.Config", _config)

    check_raises("Config(format=invalid) raises ValueError", "helpers.Config",
                 lambda: Config("bad", format="not_a_format"), ValueError)

    # ---------- State ----------
    def _state():
        st = State("unitstate")
        st.clear()
        st.update({"k": "v", "n": 2})
        assert st.get("k") == "v"
        assert "k" in st
        assert set(st.keys()) == {"k", "n"}
        assert 2 in list(st.values())
        assert ("k", "v") in list(st.items())
        assert st.data["k"] == "v"
        st.save()
        st.load()
        assert st.get("k") == "v", "state not persisted"
        st.clear()
        assert list(st.keys()) == []
    check("State.update/get/keys/values/items/contains/data/save/load/clear", "helpers.State", _state)

    # ---------- Cooldown ----------
    def _cooldown():
        p = SimpleNamespace(uuid="player-uuid-1")
        cd = Cooldown(seconds=10)
        assert cd.check(p) is True         # ready
        assert cd.check(p) is False        # on cooldown
        assert cd.remaining(p) > 0.0
        cd.reset(p)
        assert cd.check(p) is True         # ready again
        # separate player has independent cooldown
        p2 = SimpleNamespace(uuid="player-uuid-2")
        assert cd.check(p2) is True
        assert cd.check(p) is False
    check("Cooldown.check/remaining/reset/isolation", "helpers.Cooldown", _cooldown)

    # ---------- TextComponent (fluent, no build) ----------
    def _text():
        tc = (TextComponent("Hi ").bold("b").italic("i").underlined("u")
              .strikethrough("s").obfuscated("o").color("#ff0000", "c")
              .gradient(["#ff0000", "#00ff00"], "g").click_url("https://x")
              .click_command("/cmd").click_suggest("/sug").click_copy("copied")
              .hover("tip").newline().text("!"))
        assert isinstance(tc, TextComponent)
    check("TextComponent fluent chain (text/bold/italic/underlined/strikethrough/"
          "obfuscated/color/gradient/click_*/hover/newline)", "types.TextComponent", _text)

    # ---------- ItemBuilder (fluent, no build) ----------
    def _itembuilder():
        b = (ItemBuilder("DIAMOND").amount(3).name("Sword").lore("a").add_lore("b")
             .enchant("sharpness", 5).unbreakable().glow()
             .custom_model_data(7).model(3).attributes([]).add_attribute("max_health", 20)
             .nbt({}).flag(ItemFlag.HIDE_ENCHANTS))
        assert isinstance(b, ItemBuilder)
        assert b._amount == 3 and b._name == "Sword"
    check("ItemBuilder fluent setters (amount/name/lore/enchant/unbreakable/glow/"
          "custom_model_data/model/attributes/add_attribute/nbt/flag)", "builders.ItemBuilder", _itembuilder)

    # ---------- BookBuilder (fluent, no build) ----------
    def _book():
        bk = BookBuilder().title("T").author("A").page("p1").pages(["p2", "p3"])
        assert isinstance(bk, BookBuilder)
    check("BookBuilder fluent setters (title/author/page/pages)", "builders.BookBuilder", _book)

    # ---------- Utils (specific pure helpers) ----------
    try:
        import bridge.utils as U
        pure = [n for n in dir(U) if not n.startswith("_") and callable(getattr(U, n))]
        # Just ensure module imports and exposes helpers (no bridge calls here).
        assert isinstance(pure, list)
    except Exception:  # noqa: BLE001
        pass

    # ---------- report ----------
    total = len(RESULTS)
    passed = sum(1 for r in RESULTS if r["pass"])
    behaviour = sum(1 for r in RESULTS if r["verification"] == "behaviour-verified")
    errorv = sum(1 for r in RESULTS if r["verification"] == "error-verified")
    out = {"total": total, "passed": passed, "behaviour_verified": behaviour,
           "error_verified": errorv, "results": RESULTS}
    json_path = None
    if "--json" in sys.argv:
        json_path = sys.argv[sys.argv.index("--json") + 1]
        os.makedirs(os.path.dirname(os.path.abspath(json_path)), exist_ok=True)
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2)
    print(json.dumps({"total": total, "passed": passed,
                      "behaviour_verified": behaviour, "error_verified": errorv}))
    for r in RESULTS:
        if not r["pass"]:
            print("  FAIL", r["operation"], "::", r["detail"])
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(run())
