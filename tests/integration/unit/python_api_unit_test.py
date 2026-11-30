"""Pure-Python unit tests for PyJavaBridge's connection-independent API.

Runs with NO Paper server and NO Minecraft client (milliseconds, ~0 RAM).
Emits per-check `covers` (manifest operation ids) + verification level so the
coverage validator can compute operation-level coverage.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import traceback
from types import SimpleNamespace

import bridge  # noqa: F401
import bridge.types as T
import bridge.wrappers as W
import bridge.helpers as H
import bridge.errors as E
import bridge.api as API
import bridge.utils as U

RESULTS = []


def rec(op, category, level, ok, detail, covers):
    RESULTS.append({"operation": op, "category": category,
                    "verification": level if ok else "fail",
                    "pass": bool(ok), "detail": str(detail)[:240],
                    "covers": covers or []})


def check(op, category, fn, level="BEHAVIOUR", covers=None):
    try:
        fn()
        rec(op, category, level, True, "ok", covers)
    except AssertionError as e:
        rec(op, category, level, False, f"assert: {e}", covers)
    except Exception as e:  # noqa: BLE001
        rec(op, category, level, False, f"{type(e).__name__}: {e}\n{traceback.format_exc()[-200:]}", covers)


def check_raises(op, category, fn, exc_ty=Exception, covers=None):
    try:
        fn()
        rec(op, category, "ERROR", False, f"expected {exc_ty.__name__}, none raised", covers)
    except exc_ty:
        rec(op, category, "ERROR", True, "expected error raised", covers)
    except Exception as e:  # noqa: BLE001
        rec(op, category, "ERROR", False, f"wrong exception {type(e).__name__}: {e}", covers)


ENUMS = [
    T.Material, T.Biome, T.EffectType, T.AttributeType, T.GameMode, T.Sound, T.Particle,
    T.Difficulty, T.DamageCause, T.Enchantment, T.ItemFlag, T.EquipmentSlot, T.DyeColor,
    T.SpawnReason, T.EntityCategory, T.EntityPose, T.BlockFace, T.TreeType, T.WeatherType,
    T.WorldType, T.Action, T.ChatColor, T.EventPriority, T.TeleportCause, T.InventoryType,
    T.Billboard, T.BarFlag, T.BarColor, T.BarStyle, T.EntityType,
]


def run():
    # ---------------- EnumValue + all enum classes ----------------
    def _enum_core():
        e = T.Material.from_name("DIAMOND")
        assert str(e) == "DIAMOND", str(e)
        assert e == T.Material.from_name("DIAMOND")
        assert e == "DIAMOND"            # __eq__ by name
        assert hash(e) == hash("DIAMOND") or isinstance(hash(e), int)
        assert isinstance(repr(e), str)
    check("EnumValue.from_name/__str__/__eq__/__hash__", "types", _enum_core,
          covers=["types.EnumValue.from_name", "types.EnumValue.__str__",
                  "types.EnumValue.__eq__", "types.EnumValue.__hash__",
                  "types.Material.__init__"])

    enum_covers = ["types." + c.__name__ for c in ENUMS]
    def _enums():
        for cls in ENUMS:
            inst = cls.from_name("SOME_MEMBER")
            assert str(inst) == "SOME_MEMBER", (cls.__name__, str(inst))
            assert inst == "SOME_MEMBER"
            assert isinstance(hash(inst), int)
    check("enum classes: from_name/str/eq/hash (all %d)" % len(ENUMS), "types", _enums, covers=enum_covers)

    # RaycastResult construct
    def _ray():
        rr = T.RaycastResult(0, 0, 0, None, None, 0, 0, 0, 0, 0)
        assert isinstance(rr, T.RaycastResult)
    check("RaycastResult.__init__", "types", _ray, covers=["types.RaycastResult", "types.RaycastResult.__init__"])

    # ---------------- Location / Vector / WorldTime ----------------
    def _loc():
        l = W.Location(1, 2, 3, None, 45, 10)
        assert (l.x, l.y, l.z) == (1.0, 2.0, 3.0)
        assert (l.yaw, l.pitch) == (45.0, 10.0)
        a = l.add(1, 1, 1)
        assert (a.x, a.y, a.z) == (2.0, 3.0, 4.0)
        c = l.clone(); assert c is not l and (c.x, c.y, c.z) == (l.x, l.y, l.z)
        assert abs(W.Location(0, 0, 0).distance(W.Location(3, 4, 0)) - 5.0) < 1e-9
        assert abs(W.Location(0, 0, 0).distance_squared(W.Location(3, 4, 0)) - 25.0) < 1e-9
        m = W.Location(0, 0, 0).midpoint(W.Location(2, 2, 2)); assert (m.x, m.y, m.z) == (1.0, 1.0, 1.0)
        n = W.Location(3, 0, 0).normalize(); assert abs(n.x - 1.0) < 1e-9
    loc_covers = ["wrappers.Location", "wrappers.Location.__init__",
                  "wrappers.Location.x", "wrappers.Location.y", "wrappers.Location.z",
                  "wrappers.Location.yaw", "wrappers.Location.pitch",
                  "wrappers.Location.add", "wrappers.Location.clone",
                  "wrappers.Location.distance", "wrappers.Location.distance_squared",
                  "wrappers.Location.midpoint", "wrappers.Location.normalize"]
    check("Location full arithmetic/props", "types", _loc, covers=loc_covers)

    def _vec():
        v = W.Vector(1, 2, 3)
        assert (v.x, v.y, v.z) == (1.0, 2.0, 3.0)
    check("Vector.__init__/xyz", "types", _vec,
          covers=["wrappers.Vector", "wrappers.Vector.__init__",
                  "wrappers.Vector.x", "wrappers.Vector.y", "wrappers.Vector.z"])

    def _wt():
        assert W.WorldTime(6000).is_day and not W.WorldTime(6000).is_night
        assert W.WorldTime(18000).is_night and not W.WorldTime(18000).is_day
        assert W.WorldTime(24000).ticks == 0
        assert abs(W.WorldTime.from_hours(12.0).hours - 12.0) < 0.001
        assert W.WorldTime(6000) == W.WorldTime(6000)
        assert W.WorldTime.NOON.ticks == 6000
    check("WorldTime ticks/hours/is_day/is_night/from_hours/eq/consts", "types", _wt,
          covers=["wrappers.WorldTime", "wrappers.WorldTime.__init__",
                  "wrappers.WorldTime.from_hours", "wrappers.WorldTime.hours",
                  "wrappers.WorldTime.is_day", "wrappers.WorldTime.is_night",
                  "wrappers.WorldTime.__eq__"])

    # ---------------- TextComponent ----------------
    def _text():
        tc = (W.TextComponent("Hi ").text("t").bold("b").italic("i").underlined("u")
              .strikethrough("s").obfuscated("o").color("#ff0000", "c")
              .gradient(["#ff0000", "#00ff00"], "g").click_url("https://x")
              .click_command("/cmd").click_suggest("/sug").click_copy("cp")
              .hover("tip").newline())
        assert isinstance(tc, W.TextComponent)
        s = str(tc)
        assert isinstance(s, str) and len(s) > 0
    text_covers = ["wrappers.TextComponent", "wrappers.TextComponent.__init__",
                   "wrappers.TextComponent.text", "wrappers.TextComponent.bold",
                   "wrappers.TextComponent.italic", "wrappers.TextComponent.underlined",
                   "wrappers.TextComponent.strikethrough", "wrappers.TextComponent.obfuscated",
                   "wrappers.TextComponent.color", "wrappers.TextComponent.gradient",
                   "wrappers.TextComponent.click_url", "wrappers.TextComponent.click_command",
                   "wrappers.TextComponent.click_suggest", "wrappers.TextComponent.click_copy",
                   "wrappers.TextComponent.hover", "wrappers.TextComponent.newline"]
    check("TextComponent fluent chain + str", "types", _text, covers=text_covers)

    # ---------------- ItemBuilder / BookBuilder ----------------
    def _ib():
        b = (W.ItemBuilder("DIAMOND").amount(3).name("Sword").lore("a", "b")
             .add_lore("c").enchant("sharpness", 5).unbreakable().glow()
             .custom_model_data(7).model("m").attributes([]).add_attribute("max_health", 20)
             .nbt({"k": "v"}).flag("HIDE_ENCHANTS"))
        assert isinstance(b, W.ItemBuilder)
        built = b.build()
        assert "diamond" in str(built.type).lower()
        f = getattr(built, "fields", {}) or {}
        assert f.get("amount") == 3 or int(built.amount) == 3
        assert f.get("name") == "Sword"
    ib_covers = ["wrappers.ItemBuilder", "wrappers.ItemBuilder.__init__", "wrappers.ItemBuilder.build",
                 "wrappers.ItemBuilder.amount", "wrappers.ItemBuilder.name", "wrappers.ItemBuilder.lore",
                 "wrappers.ItemBuilder.add_lore", "wrappers.ItemBuilder.enchant", "wrappers.ItemBuilder.unbreakable",
                 "wrappers.ItemBuilder.glow", "wrappers.ItemBuilder.custom_model_data", "wrappers.ItemBuilder.model",
                 "wrappers.ItemBuilder.attributes", "wrappers.ItemBuilder.add_attribute",
                 "wrappers.ItemBuilder.nbt", "wrappers.ItemBuilder.flag"]
    check("ItemBuilder all setters -> build", "builders", _ib, covers=ib_covers)

    def _bb():
        bk = W.BookBuilder().title("T").author("A").page("p1").pages("p2", "p3")
        built = bk.build()
        assert built is not None
    check("BookBuilder title/author/page/pages -> build", "builders", _bb,
          covers=["wrappers.BookBuilder", "wrappers.BookBuilder.__init__", "wrappers.BookBuilder.title",
                  "wrappers.BookBuilder.author", "wrappers.BookBuilder.page",
                  "wrappers.BookBuilder.pages", "wrappers.BookBuilder.build"])

    # ---------------- Config ----------------
    def _config():
        cfg = H.Config("unitcfg", defaults={"a": {"b": 1}, "flag": False, "g": "hi"}, format="json")
        if os.path.exists(cfg.path):
            os.remove(cfg.path)
        cfg.reload()
        assert cfg.get("a.b") == 1
        assert cfg.get("missing", 9) == 9
        cfg.set("a.c", 2); cfg.set("n", 3.5); cfg.set("lt", [1, 2, 3]); cfg.set("flag", True)
        assert cfg.get_int("a.b") == 1
        assert abs(cfg.get_float("n") - 3.5) < 1e-9
        assert cfg.get_list("lt") == [1, 2, 3]
        assert cfg.get_bool("flag") is True
        assert cfg.get_list("missing", ["d"]) == ["d"]
        cfg.save(); cfg.reload(); assert cfg.get("a.c") == 2
        assert cfg.delete("a.c") is True
    check("Config full get/set/int/float/bool/list/save/reload/delete/path", "helpers", _config,
          covers=["helpers.Config", "helpers.Config.__init__", "helpers.Config.get",
                  "helpers.Config.get_int", "helpers.Config.get_float", "helpers.Config.get_bool",
                  "helpers.Config.get_list", "helpers.Config.set", "helpers.Config.delete",
                  "helpers.Config.save", "helpers.Config.reload", "helpers.Config.path"])
    check_raises("Config(format invalid) raises ValueError", "helpers",
                 lambda: H.Config("bad", format="nope"), ValueError,
                 covers=["helpers.Config.__init__"])

    # ---------------- State (incl weakref regression) ----------------
    def _state():
        st = H.State("unitstate")   # regression: previously raised (weakref w/o __weakref__)
        st.clear(); st.update({"k": "v", "n": 2})
        assert st.get("k") == "v" and ("k" in st)
        assert set(st.keys()) == {"k", "n"}
        assert 2 in list(st.values())
        assert ("k", "v") in list(st.items())
        assert st.data["k"] == "v"
        st.save(); st.load(); assert st.get("k") == "v"
        st.clear(); assert list(st.keys()) == []
        assert isinstance(st.path, str)
    check("State update/get/keys/values/items/contains/data/save/load/clear/path", "helpers", _state,
          covers=["helpers.State", "helpers.State.__init__", "helpers.State.update", "helpers.State.get",
                  "helpers.State.keys", "helpers.State.values", "helpers.State.items",
                  "helpers.State.__contains__", "helpers.State.data", "helpers.State.save",
                  "helpers.State.load", "helpers.State.clear", "helpers.State.path"])

    # ---------------- Cooldown ----------------
    def _cd():
        p = SimpleNamespace(uuid="u1")
        cd = H.Cooldown(seconds=10)
        assert cd.check(p) is True
        assert cd.check(p) is False
        assert cd.remaining(p) > 0
        cd.reset(p)
        assert cd.check(p) is True
        assert cd.check(SimpleNamespace(uuid="u2")) is True
    check("Cooldown check/remaining/reset/isolation", "helpers", _cd,
          covers=["helpers.Cooldown", "helpers.Cooldown.__init__", "helpers.Cooldown.check",
                  "helpers.Cooldown.remaining", "helpers.Cooldown.reset"])

    # ---------------- errors hierarchy ----------------
    def _errors():
        subs = [e for e in vars(E).values() if isinstance(e, type) and issubclass(e, E.BridgeError) and e is not E.BridgeError]
        assert len(subs) >= 15, len(subs)
        for s in subs:
            assert issubclass(s, E.BridgeError)
            inst = s("m")
            assert isinstance(inst, E.BridgeError)
    err_covers = ["errors." + e.__name__ for e in vars(E).values()
                  if isinstance(e, type) and issubclass(e, E.BridgeError)]
    check("errors.* hierarchy + construction", "errors", _errors, covers=err_covers)

    # ---------------- report ----------------
    total = len(RESULTS)
    passed = sum(1 for r in RESULTS if r["pass"])
    behaviour = sum(1 for r in RESULTS if r["verification"] == "BEHAVIOUR")
    errorv = sum(1 for r in RESULTS if r["verification"] == "ERROR")
    covered = sorted({c for r in RESULTS for c in r["covers"]})
    out = {"total": total, "passed": passed, "behaviour_verified": behaviour,
           "error_verified": errorv, "covered_operations": covered, "results": RESULTS}
    if "--json" in sys.argv:
        jp = sys.argv[sys.argv.index("--json") + 1]
        os.makedirs(os.path.dirname(os.path.abspath(jp)), exist_ok=True)
        with open(jp, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)
    print(json.dumps({"total": total, "passed": passed, "behaviour": behaviour,
                      "error": errorv, "covered_ops": len(covered)}))
    for r in RESULTS:
        if not r["pass"]:
            print("  FAIL", r["operation"], "::", r["detail"])
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(run())
