"""Functional cases for gameplay/UI extensions."""

from __future__ import annotations

from typing import Any, Dict
import os

from .registry import case


def _find_player(name: str) -> Any:
    from bridge import server
    for player in server.players:
        if str(getattr(player, "name", "")) == name:
            return player
    raise RuntimeError(f"player not online: {name}")

_COMBAT: Dict[str, Any] = {}


@case("ext_mana")
async def ext_mana(event: Any, data: Dict[str, Any]) -> Any:
    """Consume, restore, cap, and query mana on a real player."""
    from bridge.extensions.mana import ManaStore

    store = ManaStore(default_mana=20, default_max_mana=20, default_regen_rate=1)
    p = event.player
    initial = store[p]
    used = store.consume(p, 6)
    after_use = store[p]
    too_much = store.consume(p, 100)
    after_fail = store[p]
    store.restore(p, 4)
    after_restore = store[p]
    store[p] = 999
    capped = store[p]
    store.set_max_mana(p, 30)
    store[p] = 50
    capped_new = store[p]
    return {
        "initial": initial,
        "used": used,
        "after_use": after_use,
        "too_much": too_much,
        "after_fail": after_fail,
        "after_restore": after_restore,
        "capped": capped,
        "capped_new": capped_new,
        "max": store.max_mana(p),
    }


@case("ext_ability")
async def ext_ability(event: Any, data: Dict[str, Any]) -> Any:
    """Use an ability with cooldown + mana, and observe its real effects."""
    from bridge.extensions.ability import Ability
    from bridge.extensions.mana import ManaStore

    mana = ManaStore(default_mana=20, default_max_mana=20, default_regen_rate=0)
    ability = Ability("Probe Blast", cooldown=0.5, use_cost=12)
    ability.set_mana_store(mana)
    uses = []

    @ability.on_use
    def on_use(ab, player):
        uses.append("used")
        player.send_message("ABILITY-USE:Probe Blast")

    p = event.player
    first = ability.use(p)
    mana_after_first = mana[p]
    remaining = ability.remaining_cooldown(p)
    second = ability.use(p)
    mana_after_second = mana[p]

    expensive = Ability("Probe Expensive", cooldown=0, use_cost=999)
    expensive.set_mana_store(mana)
    denied = expensive.use(p)

    return {
        "first": first,
        "second": second,
        "denied": denied,
        "uses": uses,
        "mana_after_first": mana_after_first,
        "mana_after_second": mana_after_second,
        "remaining_positive": remaining > 0,
    }


@case("ext_combat_start")
async def ext_combat_start(event: Any, data: Dict[str, Any]) -> Any:
    """Spawn a real mob and start combat tracking."""
    from bridge import Entity, Location, server
    from bridge.extensions.combat import CombatSystem

    cs = CombatSystem(combat_timeout=float(data.get("timeout", 0.6)))
    cs.start()
    w = await server.world("world")
    loc = Location(float(data["x"]), float(data["y"]), float(data["z"]), world=w)
    entity_type = str(data.get("entity_type", "ZOMBIE")).upper()
    target = await Entity.spawn(entity_type, loc)
    _COMBAT["system"] = cs
    _COMBAT["target"] = target
    return {"uuid": str(target.uuid)}


@case("ext_combat_status")
async def ext_combat_status(event: Any, data: Dict[str, Any]) -> Any:
    """Report whether the player is in combat through the extension."""
    cs = _COMBAT["system"]
    p = event.player
    return {
        "in_combat": cs.in_combat(p),
        "remaining": cs.remaining(p),
    }


@case("ext_combat_cleanup")
async def ext_combat_cleanup(event: Any, data: Dict[str, Any]) -> Any:
    """Remove the combat test mob."""
    from bridge import server

    target = _COMBAT.pop("target", None)
    if target is not None:
        target.remove()
    await server.after(2)
    _COMBAT.pop("system", None)
    return {"removed": True}


@case("ext_tab_list")
async def ext_tab_list(event: Any, data: Dict[str, Any]) -> Any:
    """Apply a real header/footer, template, and per-player tab name."""
    from bridge.extensions.tab_list import TabEntry, TabList

    tab = TabList()
    token = str(data["token"])
    tab.header = f"&6{token}-{{player}}"
    tab.footer = "&7Online: {online}/{max}"

    @tab.template("marker")
    def marker(player, server):
        return "MARKER"

    tab.header = tab.header + " {marker}"
    group = tab.create_group("staff", prefix="&c[Staff] ")
    group.add_entry(TabEntry("PJBBot"))
    await tab.apply(event.player)
    return {"header": tab.header, "footer": tab.footer}


@case("ext_visual_effect")
async def ext_visual_effect(event: Any, data: Dict[str, Any]) -> Any:
    """Run a multi-step effect sequence in order with real delays."""
    from bridge import Location, server
    from bridge.extensions.visual_effect import VisualEffect

    vfx = VisualEffect("probe")
    order = []

    @vfx.step
    async def first(loc):
        order.append(1)
        event.player.send_message("VFX-1")
        await server.after(3)

    @vfx.step
    def second(loc):
        order.append(2)
        event.player.send_message("VFX-2")

    w = await server.world("world")
    await vfx.trigger(Location(float(data["x"]), float(data["y"]), float(data["z"]), world=w))
    return {"order": order}


@case("ext_shop_open")
async def ext_shop_open(event: Any, data: Dict[str, Any]) -> Any:
    """Open a real shop GUI backed by a persisted bank."""
    from bridge import ItemBuilder
    from bridge.extensions.bank import Bank
    from bridge.extensions.shop import Shop

    bank = Bank(name=str(data["bank"]))
    bank.set_balance(event.player, int(data.get("balance", 100)))
    shop = Shop("Probe Shop", bank=bank)
    shop.add_item(ItemBuilder("DIAMOND").name("Shop Diamond").build(), int(data.get("price", 30)))

    @shop.on_purchase
    def on_purchase(player, item, price):
        player.send_message(f"SHOP-BUY:{item.name}:{price}")

    await shop.open(event.player)
    _COMBAT["shop"] = (shop, bank)
    return {
        "path": os.path.abspath(bank._path),
        "balance": bank.balance(event.player),
        "shop_items": len(shop.items),
    }


@case("ext_shop_balance")
async def ext_shop_balance(event: Any, data: Dict[str, Any]) -> Any:
    """Read the shop's bank balance through a fresh Bank instance."""
    from bridge.extensions.bank import Bank

    bank = Bank(name=str(data["bank"]))
    return {"balance": bank.balance(event.player)}


@case("ext_menu_probe")
async def ext_menu_probe(event: Any, data: Dict[str, Any]) -> Any:
    """Open a minimal synthetic inventory with one item for diagnostics."""
    from bridge import Inventory, Item

    inv = Inventory(size=9, title="Probe Menu")
    inv.set_item(0, Item("DIAMOND"))
    await inv.open(event.player)
    return {
        "size": inv.fields.get("size"),
        "title": inv.fields.get("title"),
        "contents": [
            (str(getattr(it, "fields", {}).get("type", "")) if it is not None else None)
            for it in (inv.fields.get("contents") or [])
        ],
    }


@case("ext_trade_open")
async def ext_trade_open(event: Any, data: Dict[str, Any]) -> Any:
    """Open a real two-player trade GUI backed by a persisted bank."""
    from bridge.extensions.bank import Bank
    from bridge.extensions.trade import TradeWindow

    p1 = _find_player("PJBBot")
    p2 = _find_player("PJBBot2")
    bank = Bank(name=str(data["bank"]))
    bank.set_balance(p1, int(data.get("balance1", 100)))
    bank.set_balance(p2, int(data.get("balance2", 100)))
    window = TradeWindow(bank=bank, delay=float(data.get("delay", 0.2)))

    @window.on_trade
    def on_trade(a, b, items_a, items_b, bal_a, bal_b):
        a.send_message(f"TRADE-DONE:{bal_a}:{bal_b}")

    window.open(p1, p2)
    _COMBAT["trade"] = window
    return {"path": os.path.abspath(bank._path), "p1": str(p1.name), "p2": str(p2.name)}


@case("ext_trade_balances")
async def ext_trade_balances(event: Any, data: Dict[str, Any]) -> Any:
    """Read both players' balances after a trade."""
    from bridge.extensions.bank import Bank

    p1 = _find_player("PJBBot")
    p2 = _find_player("PJBBot2")
    bank = Bank(name=str(data["bank"]))
    window = _COMBAT.get("trade")
    mem = None
    if window is not None and window._bank is not None:
        mem = [window._bank.balance(p1), window._bank.balance(p2)]
    return {"p1": bank.balance(p1), "p2": bank.balance(p2), "mem": mem}


@case("ext_trade_state")
async def ext_trade_state(event: Any, data: Dict[str, Any]) -> Any:
    """Report the live trade session state after GUI interactions."""
    p1 = _find_player("PJBBot")
    p2 = _find_player("PJBBot2")
    window = _COMBAT["trade"]
    session = window._sessions.get(str(p1.uuid))
    if session is None:
        return {"exists": False}
    return {
        "exists": True,
        "balance1": session.balance1,
        "balance2": session.balance2,
        "confirmed": list(session.confirmed),
        "cancelled": session._cancelled,
    }
