from __future__ import annotations

from typing import Any, Dict

from .registry import case


@case("server_create_existing_world")
async def server_create_existing_world(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import server

    name = str(server.worlds[0].name)
    world = await server.create_world(name)
    return {"requested": name, "actual": str(world.name)}


@case("offline_player_state")
async def offline_player_state(event: Any, data: Dict[str, Any]) -> Any:
    from time import time
    from uuid import uuid4

    from bridge import NamespacedKey, OfflinePlayer, PDCType, ProfileProperty, server

    player_uuid = str(event.player.uuid)
    player_name = str(event.player.name)
    by_uuid = OfflinePlayer(uuid=player_uuid)
    by_name = OfflinePlayer(name=player_name)
    profile = by_uuid.profile
    profile_by_name = await server.create_profile(name=player_name)
    profile_by_uuid = await server.create_profile(uuid=player_uuid)
    profile_by_pair = await server.create_profile(uuid=player_uuid, name=player_name)
    mutable_profile = await server.create_profile(name="PJBProfileTest")
    await mutable_profile.set_name("PJBProfileNew")
    await mutable_profile.set_uuid(str(uuid4()))
    test_skin_url = "https://textures.minecraft.net/texture/pjb-test-skin"
    test_cape_url = "https://textures.minecraft.net/texture/pjb-test-cape"
    await mutable_profile.set_skin(test_skin_url, "SLIM")
    await mutable_profile.set_cape(test_cape_url)
    profile_skin_url = mutable_profile.skin_url
    profile_cape_url = mutable_profile.cape_url
    profile_skin_model = mutable_profile.skin_model
    profile_textures_empty = mutable_profile.textures_are_empty
    await mutable_profile.clear_textures()
    test_profile_property = ProfileProperty("pjb_test", "profile-property", "test-signature")
    await profile_by_pair.set_property(test_profile_property)
    profile_property_readback = next(
        (property for property in profile_by_pair.properties if property.name == "pjb_test"),
        None,
    )
    property_was_present = profile_by_pair.has_property("pjb_test")
    property_removed = await profile_by_pair.remove_property("pjb_test")
    property_after_remove = profile_by_pair.has_property("pjb_test")
    original_op = by_uuid.is_op
    try:
        await by_uuid.set_op(not original_op)
        operator_after_update = by_uuid.is_op
    finally:
        await by_uuid.set_op(original_op)
    operator_after_restore = by_uuid.is_op
    original_whitelisted = by_uuid.is_whitelisted
    try:
        await by_uuid.set_whitelisted(not original_whitelisted)
        whitelist_after_update = by_uuid.is_whitelisted
        whitelist_contains_account = any(account.uuid == by_uuid.uuid for account in server.whitelisted_players)
    finally:
        await by_uuid.set_whitelisted(original_whitelisted)
    whitelist_after_restore = by_uuid.is_whitelisted
    whitelist_enabled_before = server.whitelist_enabled
    try:
        await server.set_whitelist_enabled(not whitelist_enabled_before)
        whitelist_enabled_after_update = server.whitelist_enabled
    finally:
        await server.set_whitelist_enabled(whitelist_enabled_before)
    whitelist_enabled_after_restore = server.whitelist_enabled
    profile_ban_target = str(uuid4())
    ip_ban_target = "203.0.113.17"
    ip_ban_expiration = int(time() * 1000) + 60_000
    try:
        profile_ban_entry = await server.ban(
            profile_ban_target, "temporary profile test", source="integration", ban_type="PROFILE"
        )
        profile_ban_lookup = server.get_ban_entry(profile_ban_target, "PROFILE")
        profile_ban_list_contains = any(
            entry["target"] == profile_ban_target for entry in server.ban_entries("PROFILE")
        )
        ip_ban_entry = await server.ban(
            ip_ban_target, "temporary IP test", ip_ban_expiration, "integration", "IP"
        )
        ip_ban_lookup = server.get_ban_entry(ip_ban_target, "IP")
        ip_ban_list_contains = any(entry["target"] == ip_ban_target for entry in server.ban_entries("IP"))
        profile_is_banned = server.is_banned(profile_ban_target, "PROFILE")
        ip_is_banned = server.is_banned(ip_ban_target, "IP")
        ipv6_ban_entry = await server.ban("2001:db8::17", ban_type="IP")
    finally:
        await server.pardon("2001:db8::17", "IP")
        await server.pardon(profile_ban_target, "PROFILE")
        await server.pardon(ip_ban_target, "IP")
    profile_is_banned_after_pardon = server.is_banned(profile_ban_target, "PROFILE")
    ip_is_banned_after_pardon = server.is_banned(ip_ban_target, "IP")
    pdc_key = NamespacedKey("pjb_test", f"offline_view_{uuid4().hex}")
    try:
        await event.player.set_persistent_data_value(pdc_key, PDCType.INTEGER, 42)
        offline_pdc_value = by_uuid.get_persistent_data_value(pdc_key, PDCType.INTEGER)
        offline_pdc_present = by_uuid.has_persistent_data_value(pdc_key, PDCType.INTEGER)
    finally:
        await event.player.remove_persistent_data(pdc_key)
    original_blocks_mined = by_uuid.get_statistic("MINE_BLOCK", "STONE")
    try:
        await by_uuid.set_statistic("MINE_BLOCK", original_blocks_mined + 7, "STONE")
        statistic_after_set = by_uuid.get_statistic("MINE_BLOCK", "STONE")
        await by_uuid.increment_statistic("MINE_BLOCK", 2, "STONE")
        statistic_after_increment = by_uuid.get_statistic("MINE_BLOCK", "STONE")
        await by_uuid.decrement_statistic("MINE_BLOCK", 2, "STONE")
        statistic_after_decrement = by_uuid.get_statistic("MINE_BLOCK", "STONE")
    finally:
        await by_uuid.set_statistic("MINE_BLOCK", original_blocks_mined, "STONE")
    statistic_after_restore = by_uuid.get_statistic("MINE_BLOCK", "STONE")
    original_zombie_kills = by_uuid.get_statistic("KILL_ENTITY", "ZOMBIE")
    try:
        await by_uuid.increment_statistic("KILL_ENTITY", 1, "ZOMBIE")
        statistic_after_entity_increment = by_uuid.get_statistic("KILL_ENTITY", "ZOMBIE")
    finally:
        await by_uuid.set_statistic("KILL_ENTITY", original_zombie_kills, "ZOMBIE")
    statistic_after_entity_restore = by_uuid.get_statistic("KILL_ENTITY", "ZOMBIE")
    return {
        "uuid": by_uuid.uuid,
        "uuid_by_name": by_name.uuid,
        "name": by_uuid.name,
        "online_by_uuid": by_uuid.is_online,
        "online_by_name": by_name.is_online,
        "has_played_before": by_uuid.has_played_before,
        "first_played": by_uuid.first_played,
        "last_played": by_uuid.last_played,
        "is_op": by_uuid.is_op,
        "operator_after_update": operator_after_update,
        "operator_after_restore": operator_after_restore,
        "is_whitelisted": by_uuid.is_whitelisted,
        "whitelist_after_update": whitelist_after_update,
        "whitelist_after_restore": whitelist_after_restore,
        "whitelist_contains_account": whitelist_contains_account,
        "whitelist_enabled_before": whitelist_enabled_before,
        "whitelist_enabled_after_update": whitelist_enabled_after_update,
        "whitelist_enabled_after_restore": whitelist_enabled_after_restore,
        "profile_ban_target": profile_ban_target,
        "profile_ban_entry": profile_ban_entry,
        "profile_ban_lookup": profile_ban_lookup,
        "profile_ban_list_contains": profile_ban_list_contains,
        "profile_is_banned": profile_is_banned,
        "profile_is_banned_after_pardon": profile_is_banned_after_pardon,
        "ip_ban_target": ip_ban_target,
        "ip_ban_expiration": ip_ban_expiration,
        "ip_ban_entry": ip_ban_entry,
        "ip_ban_lookup": ip_ban_lookup,
        "ipv6_ban_target": ipv6_ban_entry["target"],
        "ip_ban_list_contains": ip_ban_list_contains,
        "ip_is_banned": ip_is_banned,
        "ip_is_banned_after_pardon": ip_is_banned_after_pardon,
        "is_banned": by_uuid.is_banned,
        "profile_uuid": profile.uuid,
        "profile_name": profile.name,
        "profile_complete": profile.is_complete,
        "created_profile_name": profile_by_name.name,
        "created_profile_uuid": profile_by_uuid.uuid,
        "created_profile_pair_uuid": profile_by_pair.uuid,
        "modified_profile_name": mutable_profile.name,
        "modified_profile_uuid": mutable_profile.uuid,
        "profile_skin_url": profile_skin_url,
        "profile_cape_url": profile_cape_url,
        "profile_skin_model": profile_skin_model,
        "profile_textures_empty": profile_textures_empty,
        "profile_textures_empty_after_clear": mutable_profile.textures_are_empty,
        "profile_property_value": profile_property_readback.value if profile_property_readback else None,
        "profile_property_signature": profile_property_readback.signature if profile_property_readback else None,
        "profile_property_present": property_was_present,
        "profile_property_removed": property_removed,
        "profile_property_after_remove": property_after_remove,
        "pdc_value": offline_pdc_value,
        "pdc_present": offline_pdc_present,
        "statistic_before": original_blocks_mined,
        "statistic_after_set": statistic_after_set,
        "statistic_after_increment": statistic_after_increment,
        "statistic_after_decrement": statistic_after_decrement,
        "statistic_after_restore": statistic_after_restore,
        "statistic_after_entity_increment": statistic_after_entity_increment,
        "statistic_after_entity_restore": statistic_after_entity_restore,
    }


@case("server_metadata_broadcast")
async def server_metadata_broadcast(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import server

    players = sorted(str(player.name) for player in server.players)
    worlds = sorted(str(world.name) for world in server.worlds)
    token = str(data["token"])
    server.broadcast(token)
    return {
        "version": str(server.version),
        "motd": str(server.motd),
        "max_players": int(server.max_players),
        "players": players,
        "worlds": worlds,
        "broadcast": token,
    }


@case("server_plugin_metadata")
async def server_plugin_metadata(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import server

    manager = server.plugin_manager
    plugin = manager.get_plugin("PyJavaBridge")
    if plugin is None:
        return {"found": False}

    await manager.enable_plugin(plugin)
    missing_plugin_disable_rejected = False
    try:
        await manager.disable_plugin("PJB-no-such-plugin")
    except ValueError:
        missing_plugin_disable_rejected = True

    return {
        "found": True,
        "listed": any(candidate.name == plugin.name for candidate in manager.plugins),
        "missing": manager.get_plugin("PJB-no-such-plugin") is None,
        "name": plugin.name,
        "version": plugin.version,
        "description": plugin.description,
        "data_folder": plugin.data_folder,
        "enabled": plugin.enabled,
        "manager_enabled": manager.is_plugin_enabled(plugin.name),
        "missing_plugin_disable_rejected": missing_plugin_disable_rejected,
    }
