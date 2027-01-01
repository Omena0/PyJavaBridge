"""Behavior tests for Pythonic wrapper properties."""
from __future__ import annotations

import unittest
import uuid
from unittest.mock import AsyncMock, patch

from bridge import Biome, Block, ChatVisibility, Chunk, Entity, EntityGoneException, MainHand, NamespacedKey, OfflinePlayer, ParticleVisibility, PDCType, Player, PlayerProfile, ProfileProperty, Plugin, PluginManager, ResourcePackStatus, Server, WeatherType, World


class OfflinePlayerTest(unittest.TestCase):
    def test_reference_constructor_resolves_uuid_or_name(self) -> None:
        account_by_uuid = OfflinePlayer(uuid="550e8400-e29b-41d4-a716-446655440000")
        account_by_name = OfflinePlayer(name="Steve")

        self.assertEqual(account_by_uuid._ref_type, "offline_player_uuid")
        self.assertEqual(account_by_uuid._ref_id, "550e8400-e29b-41d4-a716-446655440000")
        self.assertEqual(account_by_name._ref_type, "offline_player_name")
        self.assertEqual(account_by_name._ref_id, "Steve")

    def test_reference_constructor_rejects_missing_or_invalid_identity(self) -> None:
        with self.assertRaisesRegex(ValueError, "requires either uuid or name"):
            OfflinePlayer()
        with self.assertRaisesRegex(ValueError, "either uuid or name"):
            OfflinePlayer(uuid="550e8400-e29b-41d4-a716-446655440000", name="Steve")
        with self.assertRaisesRegex(ValueError, "Invalid offline player UUID"):
            OfflinePlayer(uuid="not-a-uuid")
        with self.assertRaisesRegex(ValueError, "name cannot be empty"):
            OfflinePlayer(name="")

    def test_account_properties_use_synchronous_bukkit_reads(self) -> None:
        account = OfflinePlayer.__new__(OfflinePlayer)
        values = ["Steve", "550e8400-e29b-41d4-a716-446655440000", True, True, 1, 2, False, True, False]

        with patch.object(OfflinePlayer, "_call_sync", side_effect=values) as call_sync:
            self.assertEqual(account.name, "Steve")
            self.assertEqual(account.uuid, "550e8400-e29b-41d4-a716-446655440000")
            self.assertTrue(account.is_online)
            self.assertTrue(account.has_played_before)
            self.assertEqual(account.first_played, 1)
            self.assertEqual(account.last_played, 2)
            self.assertFalse(account.is_op)
            self.assertTrue(account.is_whitelisted)
            self.assertFalse(account.is_banned)

        self.assertEqual(
            [call.args[0] for call in call_sync.call_args_list],
            ["getName", "getUniqueId", "isOnline", "hasPlayedBefore", "getFirstPlayed", "getLastPlayed", "isOp", "isWhitelisted", "isBanned"],
        )

    def test_whitelist_state_mutates_asynchronously(self) -> None:
        account = OfflinePlayer.__new__(OfflinePlayer)

        with patch.object(OfflinePlayer, "_call_ff", return_value="queued") as call_ff:
            self.assertEqual(account.set_whitelisted(True), "queued")
        self.assertEqual(call_ff.call_args.args, ("setWhitelisted", True))

    def test_server_whitelist_management_reads_fresh_state_and_awaits_updates(self) -> None:
        server = Server.__new__(Server)
        with patch.object(Server, "_call_sync", side_effect=[True, ["account"]]) as call_sync:
            self.assertTrue(server.whitelist_enabled)
            self.assertEqual(server.whitelisted_players, ["account"])
        self.assertEqual([call.args[0] for call in call_sync.call_args_list], ["hasWhitelist", "getWhitelistedPlayers"])

        with patch.object(Server, "_call", return_value="completed") as call:
            self.assertEqual(server.set_whitelist_enabled(False), "completed")
        self.assertEqual(call.call_args.args, ("setWhitelist", False))

        with self.assertRaisesRegex(TypeError, "enabled must be a bool"):
            server.set_whitelist_enabled(1)

    def test_server_ban_management_validates_and_uses_profile_or_ip_lists(self) -> None:
        server = Server.__new__(Server)
        entry = {
            "target": "203.0.113.10",
            "created_at": 100,
            "expires_at": 200,
            "source": "test",
            "reason": "temporary",
        }
        with patch.object(Server, "_call_sync", side_effect=[entry, [entry], True]) as call_sync:
            self.assertEqual(server.get_ban_entry("203.0.113.10", "ip"), entry)
            self.assertEqual(server.ban_entries("IP"), [entry])
            self.assertTrue(server.is_banned("203.0.113.10", "IP"))
        self.assertEqual(
            [call.args for call in call_sync.call_args_list],
            [
                ("getBanEntry", "203.0.113.10", "IP"),
                ("getBanEntries", "IP"),
                ("isBanned", "203.0.113.10", "IP"),
            ],
        )

        with patch.object(Server, "_call", return_value="completed") as call:
            self.assertEqual(server.ban("203.0.113.10", "temporary", 200, "test", "ip"), "completed")
            self.assertEqual(call.call_args.args, ("addBan", "203.0.113.10", "temporary", 200, "test", "IP"))
            self.assertEqual(server.pardon("203.0.113.10", "ip"), "completed")
            self.assertEqual(call.call_args.args, ("pardon", "203.0.113.10", "IP"))

        with patch.object(Server, "_call_sync", return_value=True) as call_sync:
            server.is_banned("550E8400E29B41D4A716446655440000")
            server.is_banned("2001:DB8:0:0:0:0:0:1", "IP")
        self.assertEqual(
            [call.args[1] for call in call_sync.call_args_list],
            ["550e8400-e29b-41d4-a716-446655440000", "2001:db8::1"],
        )

        with self.assertRaisesRegex(ValueError, "non-empty string"):
            server.get_ban_entry(" ")
        with self.assertRaisesRegex(ValueError, "PROFILE.*IP"):
            server.ban_entries("NAME")
        with self.assertRaisesRegex(ValueError, "IPv4 or IPv6"):
            server.is_banned("localhost", "IP")
        with self.assertRaisesRegex(ValueError, "Profile ban target must be a UUID"):
            server.is_banned("Steve")
        with self.assertRaisesRegex(TypeError, "expires_at must be an integer"):
            server.ban("target", expires_at=True)

    def test_operator_state_mutates_asynchronously(self) -> None:
        account = OfflinePlayer.__new__(OfflinePlayer)

        with patch.object(OfflinePlayer, "_call_ff", return_value="queued") as call_ff:
            self.assertEqual(account.set_op(False), "queued")
        self.assertEqual(call_ff.call_args.args, ("setOp", False))

    def test_statistics_read_synchronously_and_mutate_asynchronously(self) -> None:
        account = OfflinePlayer.__new__(OfflinePlayer)

        with patch.object(OfflinePlayer, "_call_sync", return_value=42) as call_sync:
            self.assertEqual(account.get_statistic("MINE_BLOCK", "STONE"), 42)
        self.assertEqual(call_sync.call_args.args, ("getStatistic", "MINE_BLOCK", "STONE"))

        with patch.object(OfflinePlayer, "_call_ff", return_value="queued") as call_ff:
            self.assertEqual(account.set_statistic("MINE_BLOCK", 9, "STONE"), "queued")
            self.assertEqual(call_ff.call_args.args, ("setStatistic", "MINE_BLOCK", "STONE", 9))
            self.assertEqual(account.increment_statistic("MINE_BLOCK", 2, "STONE"), "queued")
            self.assertEqual(call_ff.call_args.args, ("incrementStatistic", "MINE_BLOCK", "STONE", 2))
            self.assertEqual(account.decrement_statistic("JUMP"), "queued")
            self.assertEqual(call_ff.call_args.args, ("decrementStatistic", "JUMP"))

    def test_persistent_data_access_is_typed_and_read_only(self) -> None:
        account = OfflinePlayer.__new__(OfflinePlayer)
        key = NamespacedKey("my_plugin", "offline_value")

        with patch.object(OfflinePlayer, "_call_sync", side_effect=[42, True]) as call_sync:
            self.assertEqual(account.get_persistent_data_value(key, PDCType.INTEGER), 42)
            self.assertTrue(account.has_persistent_data_value(key, PDCType.INTEGER))
        self.assertEqual(call_sync.call_args_list[0].args, ("getPDCValue", key, "INTEGER"))
        self.assertEqual(call_sync.call_args_list[1].args, ("hasPDCValue", key, "INTEGER"))

        with self.assertRaisesRegex(TypeError, "value_type must be a PDCType"):
            account.get_persistent_data_value(key, "INTEGER")
        with self.assertRaisesRegex(TypeError, "value_type must be a PDCType"):
            account.has_persistent_data_value(key, "INTEGER")


class PlayerProfileTest(unittest.TestCase):
    def test_profile_property_signed_state_tracks_signature_presence(self) -> None:
        self.assertTrue(ProfileProperty("textures", "opaque-value", "").is_signed)
        self.assertFalse(ProfileProperty("textures", "opaque-value").is_signed)

    def test_profile_identity_mutation_validates_then_queues(self) -> None:
        profile = PlayerProfile.__new__(PlayerProfile)
        with patch.object(PlayerProfile, "_call", return_value="queued") as call:
            with self.assertRaisesRegex(ValueError, "name cannot be empty"):
                profile.set_name("")
            with self.assertRaisesRegex(ValueError, "Invalid player profile UUID"):
                profile.set_uuid("not-a-uuid")

            self.assertEqual(profile.set_name("Steve"), "queued")
            self.assertEqual(call.call_args.args, ("setName", "Steve"))
            self.assertEqual(
                profile.set_uuid("550e8400-e29b-41d4-a716-446655440000"),
                "queued",
            )
            self.assertEqual(
                call.call_args.args,
                ("setId", uuid.UUID("550e8400-e29b-41d4-a716-446655440000")),
            )

    def test_profile_texture_api_validates_urls_and_skin_models(self) -> None:
        profile = PlayerProfile.__new__(PlayerProfile)
        skin_url = "https://textures.minecraft.net/texture/example"
        cape_url = "https://textures.minecraft.net/texture/cape"

        with patch.object(PlayerProfile, "_call_sync", side_effect=[skin_url, cape_url, "SLIM", False, 0, False]) as call_sync:
            self.assertEqual(profile.skin_url, skin_url)
            self.assertEqual(profile.cape_url, cape_url)
            self.assertEqual(profile.skin_model, "SLIM")
            self.assertFalse(profile.textures_are_signed)
            self.assertEqual(profile.texture_timestamp, 0)
            self.assertFalse(profile.textures_are_empty)

        with patch.object(PlayerProfile, "_call", return_value="queued") as call:
            self.assertEqual(profile.set_skin(skin_url, "slim"), "queued")
            self.assertEqual(call.call_args.args, ("setSkin", skin_url, "SLIM"))
            self.assertEqual(profile.set_cape(cape_url), "queued")
            self.assertEqual(call.call_args.args, ("setCape", cape_url))
            self.assertEqual(profile.clear_textures(), "queued")
            self.assertEqual(call.call_args.args, ("clearTextures",))

        with self.assertRaisesRegex(ValueError, "HTTP or HTTPS"):
            profile.set_skin("file:///etc/passwd")
        with self.assertRaisesRegex(ValueError, "CLASSIC.*SLIM"):
            profile.set_skin(skin_url, "INVALID")
        with self.assertRaisesRegex(TypeError, "skin model must be a string"):
            profile.set_skin(skin_url, None)
        with self.assertRaisesRegex(TypeError, "texture URL must be a string"):
            profile.set_cape(None)

    def test_profile_properties_read_through_synchronously(self) -> None:
        profile = PlayerProfile.__new__(PlayerProfile)

        with patch.object(PlayerProfile, "_call_sync", side_effect=["Steve", "550e8400-e29b-41d4-a716-446655440000", False]) as call_sync:
            self.assertEqual(profile.name, "Steve")
            self.assertEqual(profile.uuid, "550e8400-e29b-41d4-a716-446655440000")
            self.assertFalse(profile.is_complete)

        self.assertEqual(
            [call.args[0] for call in call_sync.call_args_list],
            ["getName", "getUniqueId", "isComplete"],
        )

    def test_profile_uuid_preserves_missing_identity(self) -> None:
        profile = PlayerProfile.__new__(PlayerProfile)

        with patch.object(PlayerProfile, "_call_sync", return_value=None):
            self.assertIsNone(profile.uuid)

    def test_profile_property_management_uses_typed_values(self) -> None:
        profile = PlayerProfile.__new__(PlayerProfile)
        property_value = ProfileProperty("textures", "opaque-value", "signature")

        with patch.object(PlayerProfile, "_call_sync", return_value=[property_value]) as call_sync:
            self.assertEqual(profile.properties, [property_value])
            self.assertTrue(profile.has_property("textures"))
        self.assertEqual(call_sync.call_args_list[0].args, ("getProperties",))
        self.assertEqual(call_sync.call_args_list[1].args, ("hasProperty", "textures"))

        with patch.object(PlayerProfile, "_call_ff", return_value="queued") as call_ff:
            self.assertEqual(profile.set_property(property_value), "queued")
            self.assertEqual(call_ff.call_args.args, ("setProperty", property_value))
            with self.assertRaisesRegex(TypeError, "property must be a ProfileProperty"):
                profile.set_property("textures")
            self.assertEqual(profile.clear_properties(), "queued")
            self.assertEqual(call_ff.call_args.args, ("clearProperties",))

        with patch.object(PlayerProfile, "_call", return_value="queued") as call:
            self.assertEqual(profile.remove_property("textures"), "queued")
        self.assertEqual(call.call_args.args, ("removeProperty", "textures"))

    def test_server_profile_factory_validates_and_selects_native_overloads(self) -> None:
        server = Server.__new__(Server)
        with patch.object(Server, "_call", return_value="queued") as call:
            with self.assertRaisesRegex(ValueError, "requires a UUID or name"):
                server.create_profile()
            with self.assertRaisesRegex(ValueError, "Invalid player profile UUID"):
                server.create_profile(uuid="not-a-uuid")
            with self.assertRaisesRegex(ValueError, "name cannot be empty"):
                server.create_profile(name="")

            self.assertEqual(server.create_profile(name="Steve"), "queued")
            self.assertEqual(call.call_args.args, ("createProfile", "Steve"))
            self.assertEqual(
                server.create_profile(uuid="550e8400-e29b-41d4-a716-446655440000"),
                "queued",
            )
            self.assertEqual(
                call.call_args.args,
                ("createProfile", uuid.UUID("550e8400-e29b-41d4-a716-446655440000")),
            )
            self.assertEqual(
                server.create_profile(
                    uuid="550e8400-e29b-41d4-a716-446655440000",
                    name="Steve",
                ),
                "queued",
            )
            self.assertEqual(
                call.call_args.args,
                ("createProfile", uuid.UUID("550e8400-e29b-41d4-a716-446655440000"), "Steve"),
            )


class EntityBooleanTest(unittest.TestCase):
    def test_removed_entity_is_false(self) -> None:
        entity = Entity.__new__(Entity)

        with patch.object(Entity, "_call_sync", side_effect=EntityGoneException("removed")) as call_sync:
            self.assertFalse(bool(entity))

        self.assertEqual(call_sync.call_args.args, ("isValid",))

    def test_unexpected_bridge_failure_is_not_hidden(self) -> None:
        entity = Entity.__new__(Entity)

        with patch.object(Entity, "_call_sync", side_effect=RuntimeError("bridge failed")):
            with self.assertRaisesRegex(RuntimeError, "bridge failed"):
                bool(entity)


class TypedPersistentDataTest(unittest.TestCase):
    def test_player_typed_pdc_methods_pass_the_type_name(self) -> None:
        player = Player.__new__(Player)
        key = NamespacedKey("my_plugin", "score")

        with patch.object(Player, "_call_sync", side_effect=[42, True]) as call_sync:
            self.assertEqual(player.get_persistent_data_value(key, PDCType.INTEGER), 42)
            self.assertTrue(player.has_persistent_data_value(key, PDCType.INTEGER))

        self.assertEqual(call_sync.call_args_list[0].args, ("getPDCValue", key, "INTEGER"))
        self.assertEqual(call_sync.call_args_list[1].args, ("hasPDCValue", key, "INTEGER"))

        with patch.object(Player, "_call", return_value="completed") as call:
            self.assertEqual(player.set_persistent_data_value(key, PDCType.STRING, "hello"), "completed")
        self.assertEqual(call.call_args.args, ("setPDCValue", key, "STRING", "hello"))

    def test_block_typed_pdc_methods_pass_the_type_name(self) -> None:
        block = Block.__new__(Block)
        key = NamespacedKey("my_plugin", "owner")

        with patch.object(Block, "_call_sync", return_value="Steve") as call_sync:
            self.assertEqual(block.get_persistent_data_value(key, PDCType.STRING), "Steve")
        self.assertEqual(call_sync.call_args.args, ("getBlockPDCValue", key, "STRING"))

        with patch.object(Block, "_call", return_value="queued") as call:
            self.assertEqual(block.set_persistent_data_value(key, PDCType.STRING, "Steve"), "queued")
        self.assertEqual(call.call_args.args, ("setBlockPDCValue", key, "STRING", "Steve"))

        with patch.object(Block, "_call_sync", return_value=True) as call_sync:
            self.assertTrue(block.has_persistent_data_value(key, PDCType.STRING))
        self.assertEqual(call_sync.call_args.args, ("hasBlockPDCValue", key, "STRING"))


class PersistentDataPropertyTest(unittest.TestCase):
    def test_player_persistent_data_is_a_property(self) -> None:
        player = Player.__new__(Player)
        expected = {"quest_stage": "3"}

        with patch.object(Player, "_call_sync", return_value=expected) as call_sync:
            self.assertIs(player.persistent_data, expected)
            self.assertIs(player.get_persistent_data(), expected)

        self.assertEqual(call_sync.call_args_list[0].args, ("getPDC",))
        self.assertEqual(call_sync.call_count, 2)

    def test_block_persistent_data_is_a_property(self) -> None:
        block = Block.__new__(Block)
        expected = {"owner": "Steve"}

        with patch.object(Block, "_call_sync", return_value=expected) as call_sync:
            self.assertIs(block.persistent_data, expected)
            self.assertIs(block.get_persistent_data(), expected)

        self.assertEqual(call_sync.call_args_list[0].args, ("getBlockPDC",))
        self.assertEqual(call_sync.call_count, 2)


class ChunkForceLoadTest(unittest.TestCase):
    def test_force_load_state_uses_chunk_api_methods(self) -> None:
        chunk = Chunk.__new__(Chunk)

        with patch.object(Chunk, "_call_sync", return_value=True) as call_sync:
            self.assertTrue(chunk.is_force_loaded)
        self.assertEqual(call_sync.call_args.args, ("isForceLoaded",))

        with patch.object(Chunk, "_call", return_value="queued") as call:
            self.assertEqual(chunk.set_force_loaded(True), "queued")
        self.assertEqual(call.call_args.args, ("setForceLoaded", True))


class ChunkInhabitedTimeTest(unittest.TestCase):
    def test_inhabited_time_uses_synchronous_get_and_async_set(self) -> None:
        chunk = Chunk.__new__(Chunk)

        with patch.object(Chunk, "_call_sync", return_value=1200) as call_sync:
            self.assertEqual(chunk.inhabited_time, 1200)
        self.assertEqual(call_sync.call_args.args, ("getInhabitedTime",))

        with patch.object(Chunk, "_call", return_value="queued") as call:
            self.assertEqual(chunk.set_inhabited_time(1800), "queued")
        self.assertEqual(call.call_args.args, ("setInhabitedTime", 1800))


class ChunkEntitiesTest(unittest.TestCase):
    def test_entities_property_reads_chunk_entities_synchronously(self) -> None:
        chunk = Chunk.__new__(Chunk)
        expected = [object()]

        with patch.object(Chunk, "_call_sync", return_value=expected) as call_sync:
            self.assertIs(chunk.entities, expected)
        self.assertEqual(call_sync.call_args.args, ("getEntities",))


class WorldBiomeTest(unittest.TestCase):
    def test_biome_lookup_is_sync_and_setter_accepts_enum_or_name(self) -> None:
        world = World.__new__(World)

        with patch.object(World, "_call_sync", return_value=Biome.DESERT) as call_sync:
            self.assertEqual(world.biome_at(1, 64, 2), Biome.DESERT)
        self.assertEqual(call_sync.call_args.args, ("getBiome", 1, 64, 2))

        with patch.object(World, "_call", return_value="queued") as call:
            self.assertEqual(world.set_biome(1, 64, 2, "plains"), "queued")
        self.assertEqual(call.call_args.args, ("setBiome", 1, 64, 2, Biome.PLAINS))

        with patch.object(World, "_call", return_value="queued") as call:
            self.assertEqual(world.set_biome(1, 64, 2, Biome.DESERT), "queued")
        self.assertEqual(call.call_args.args, ("setBiome", 1, 64, 2, Biome.DESERT))


class WorldPersistentDataTest(unittest.TestCase):
    def test_world_typed_pdc_remove_passes_only_the_key(self) -> None:
        world = World.__new__(World)
        key = NamespacedKey("my_plugin", "season")

        with patch.object(World, "_call", return_value="queued") as call:
            self.assertEqual(world.remove_persistent_data_value(key), "queued")
        self.assertEqual(call.call_args.args, ("removeWorldPDCValue", key))


class PluginApiTest(unittest.TestCase):
    def test_plugin_manager_uses_typed_synchronous_lookups(self) -> None:
        manager = PluginManager.__new__(PluginManager)
        expected = [Plugin.__new__(Plugin)]

        with patch.object(PluginManager, "_call_sync", side_effect=[expected, expected[0], True]) as call_sync:
            self.assertIs(manager.plugins, expected)
            self.assertIs(manager.get_plugin("Example"), expected[0])
            self.assertTrue(manager.is_plugin_enabled("Example"))

        self.assertEqual(call_sync.call_args_list[0].args, ("getPlugins",))
        self.assertEqual(call_sync.call_args_list[1].args, ("getPlugin", "Example"))
        self.assertEqual(call_sync.call_args_list[2].args, ("isPluginEnabled", "Example"))

    def test_plugin_enable_disable_accept_objects_or_exact_names(self) -> None:
        manager = PluginManager.__new__(PluginManager)
        plugin = Plugin.__new__(Plugin)

        with patch.object(PluginManager, "_call", return_value="queued") as call:
            self.assertEqual(manager.enable_plugin(plugin), "queued")
            self.assertEqual(call.call_args.args, ("enablePlugin", plugin))
            self.assertEqual(manager.disable_plugin(plugin), "queued")
            self.assertEqual(call.call_args.args, ("disablePlugin", plugin))

        with patch.object(PluginManager, "get_plugin", return_value=plugin):
            with patch.object(PluginManager, "_call", return_value="queued") as call:
                self.assertEqual(manager.enable_plugin("Example"), "queued")
                self.assertEqual(call.call_args.args, ("enablePlugin", plugin))

        with patch.object(PluginManager, "get_plugin", return_value=None):
            with self.assertRaisesRegex(ValueError, "No plugin named 'Missing'"):
                manager.disable_plugin("Missing")

        with self.assertRaises(TypeError):
            manager.enable_plugin(object())  # type: ignore[arg-type]

    def test_plugin_metadata_uses_snapshot_fields_and_live_enabled_state(self) -> None:
        plugin = Plugin.__new__(Plugin)
        plugin.fields = {
            "name": "Example",
            "version": "1.2.3",
            "description": "Example plugin",
            "data_folder": "/server/plugins/Example",
        }

        self.assertEqual(plugin.name, "Example")
        self.assertEqual(plugin.version, "1.2.3")
        self.assertEqual(plugin.description, "Example plugin")
        self.assertEqual(plugin.data_folder, "/server/plugins/Example")

        plugin.fields.pop("description")
        self.assertIsNone(plugin.description)

        with patch.object(Plugin, "_call_sync", return_value=True) as call_sync:
            self.assertTrue(plugin.enabled)
        self.assertEqual(call_sync.call_args.args, ("isEnabled",))


class PlayerTimeWeatherTest(unittest.TestCase):
    def test_player_time_reads_and_mutations_use_paper_methods(self) -> None:
        player = Player.__new__(Player)

        with patch.object(Player, "_call_sync", side_effect=[6000, 1200, True]) as call_sync:
            self.assertEqual(player.player_time, 6000)
            self.assertEqual(player.player_time_offset, 1200)
            self.assertTrue(player.is_player_time_relative)
        self.assertEqual([call.args for call in call_sync.call_args_list], [
            ("getPlayerTime",),
            ("getPlayerTimeOffset",),
            ("isPlayerTimeRelative",),
        ])

        with patch.object(Player, "_call", return_value="queued") as call:
            self.assertEqual(player.set_player_time(6000, relative=False), "queued")
        self.assertEqual(call.call_args.args, ("setPlayerTime", 6000, False))

        with patch.object(Player, "_call", return_value="queued") as call:
            self.assertEqual(player.reset_player_time(), "queued")
        self.assertEqual(call.call_args.args, ("resetPlayerTime",))

    def test_player_weather_accepts_enum_or_name_and_can_reset(self) -> None:
        player = Player.__new__(Player)

        with patch.object(Player, "_call_sync", return_value=None) as call_sync:
            self.assertIsNone(player.player_weather)
        self.assertEqual(call_sync.call_args.args, ("getPlayerWeather",))

        with patch.object(Player, "_call", return_value="queued") as call:
            self.assertEqual(player.set_player_weather("downfall"), "queued")
        self.assertEqual(call.call_args.args, ("setPlayerWeather", WeatherType.DOWNFALL))

        with patch.object(Player, "_call", return_value="queued") as call:
            self.assertEqual(player.set_player_weather(WeatherType.CLEAR), "queued")
        self.assertEqual(call.call_args.args, ("setPlayerWeather", WeatherType.CLEAR))

        with patch.object(Player, "_call", return_value="queued") as call:
            self.assertEqual(player.reset_player_weather(), "queued")
        self.assertEqual(call.call_args.args, ("resetPlayerWeather",))


class PlayerHealthScalingTest(unittest.TestCase):
    def test_health_scaling_reads_and_mutations_use_paper_methods(self) -> None:
        player = Player.__new__(Player)

        with patch.object(Player, "_call_sync", side_effect=[40.0, True]) as call_sync:
            self.assertEqual(player.health_scale, 40.0)
            self.assertTrue(player.is_health_scaled)
        self.assertEqual([call.args for call in call_sync.call_args_list], [
            ("getHealthScale",),
            ("isHealthScaled",),
        ])

        with patch.object(Player, "_call", return_value="queued") as call:
            self.assertEqual(player.set_health_scale(40.0), "queued")
        self.assertEqual(call.call_args.args, ("setHealthScale", 40.0))

        with patch.object(Player, "_call", return_value="queued") as call:
            self.assertEqual(player.set_health_scaled(True), "queued")
        self.assertEqual(call.call_args.args, ("setHealthScaled", True))


class PlayerDistanceTest(unittest.TestCase):
    def test_distance_properties_and_setters_use_paper_methods(self) -> None:
        player = Player.__new__(Player)

        with patch.object(Player, "_call_sync", side_effect=[10, 8, 4]) as call_sync:
            self.assertEqual(player.client_view_distance, 10)
            self.assertEqual(player.view_distance, 8)
            self.assertEqual(player.simulation_distance, 4)
        self.assertEqual([call.args for call in call_sync.call_args_list], [
            ("getClientViewDistance",),
            ("getViewDistance",),
            ("getSimulationDistance",),
        ])

        with patch.object(Player, "_call", return_value="queued") as call:
            self.assertEqual(player.set_view_distance(8), "queued")
        self.assertEqual(call.call_args.args, ("setViewDistance", 8))

        with patch.object(Player, "_call", return_value="queued") as call:
            self.assertEqual(player.set_simulation_distance(4), "queued")
        self.assertEqual(call.call_args.args, ("setSimulationDistance", 4))


class PlayerSpectatorTargetTest(unittest.TestCase):
    def test_spectator_target_reads_and_setter_accepts_entity_or_none(self) -> None:
        player = Player.__new__(Player)
        target = Entity.__new__(Entity)

        with patch.object(Player, "_call_sync", return_value=target) as call_sync:
            self.assertIs(player.spectator_target, target)
        self.assertEqual(call_sync.call_args.args, ("getSpectatorTarget",))

        with patch.object(Player, "_call", return_value="queued") as call:
            self.assertEqual(player.set_spectator_target(target), "queued")
        self.assertEqual(call.call_args.args, ("setSpectatorTarget", target))

        with patch.object(Player, "_call", return_value="queued") as call:
            self.assertEqual(player.set_spectator_target(None), "queued")
        self.assertEqual(call.call_args.args, ("setSpectatorTarget", None))


class PlayerListOrderTest(unittest.TestCase):
    def test_player_list_order_uses_synchronous_read_and_async_write(self) -> None:
        player = Player.__new__(Player)

        with patch.object(Player, "_call_sync", return_value=7) as call_sync:
            self.assertEqual(player.player_list_order, 7)
        self.assertEqual(call_sync.call_args.args, ("getPlayerListOrder",))

        with patch.object(Player, "_call", return_value="queued") as call:
            self.assertEqual(player.set_player_list_order(42), "queued")
        self.assertEqual(call.call_args.args, ("setPlayerListOrder", 42))


class PlayerCustomChatCompletionsTest(unittest.TestCase):
    def test_completion_updates_use_paper_method_names_and_lists(self) -> None:
        player = Player.__new__(Player)
        completions = ["spawn", "home"]

        with patch.object(Player, "_call", return_value="queued") as call:
            self.assertEqual(player.set_custom_chat_completions(completions), "queued")
            self.assertEqual(call.call_args.args, ("setCustomChatCompletions", completions))

            self.assertEqual(player.add_custom_chat_completions(completions), "queued")
            self.assertEqual(call.call_args.args, ("addCustomChatCompletions", completions))

            self.assertEqual(player.remove_custom_chat_completions(completions), "queued")
            self.assertEqual(call.call_args.args, ("removeCustomChatCompletions", completions))


class PlayerIdleDurationTest(unittest.TestCase):
    def test_idle_duration_is_synchronous_and_reset_is_async(self) -> None:
        player = Player.__new__(Player)

        with patch.object(Player, "_call_sync", return_value=0.25) as call_sync:
            self.assertEqual(player.idle_duration_seconds, 0.25)
        self.assertEqual(call_sync.call_args.args, ("getIdleDurationSeconds",))

        with patch.object(Player, "_call", return_value="queued") as call:
            self.assertEqual(player.reset_idle_duration(), "queued")
        self.assertEqual(call.call_args.args, ("resetIdleDuration",))


class PlayerClientOptionsTest(unittest.TestCase):
    def test_client_preferences_are_synchronous_properties(self) -> None:
        player = Player.__new__(Player)

        with patch.object(Player, "_call_sync", return_value=True) as call_sync:
            self.assertTrue(player.is_allowing_server_listings)
        self.assertEqual(call_sync.call_args.args, ("isAllowingServerListings",))

        with patch.object(Player, "_call_sync", return_value=False) as call_sync:
            self.assertFalse(player.is_chat_colors_enabled)
        self.assertEqual(call_sync.call_args.args, ("isChatColorsEnabled",))

        with patch.object(Player, "_call_sync", return_value=True) as call_sync:
            self.assertTrue(player.is_text_filtering_enabled)
        self.assertEqual(call_sync.call_args.args, ("isTextFilteringEnabled",))

        for property_name, method_name, value in (
            ("chat_visibility", "getChatVisibility", ChatVisibility.FULL),
            ("main_hand", "getMainHand", MainHand.RIGHT),
            ("particle_visibility", "getParticleVisibility", ParticleVisibility.ALL),
        ):
            with self.subTest(property_name=property_name):
                with patch.object(Player, "_call_sync", return_value=value) as call_sync:
                    self.assertIs(getattr(player, property_name), value)
                self.assertEqual(call_sync.call_args.args, (method_name,))

        skin_parts = {"cape": True}
        with patch.object(Player, "_call_sync", return_value=skin_parts) as call_sync:
            self.assertIs(player.skin_parts, skin_parts)
        self.assertEqual(call_sync.call_args.args, ("getSkinParts",))


class PlayerResourcePackTest(unittest.TestCase):
    def test_resource_pack_state_is_read_synchronously(self) -> None:
        player = Player.__new__(Player)

        with patch.object(Player, "_call_sync", side_effect=[ResourcePackStatus.ACCEPTED, False]) as call_sync:
            self.assertIs(player.resource_pack_status, ResourcePackStatus.ACCEPTED)
            self.assertFalse(player.has_resource_pack)

        self.assertEqual(
            [call.args for call in call_sync.call_args_list],
            [("getResourcePackStatus",), ("hasResourcePack",)],
        )

    def test_resource_pack_mutations_use_awaitable_calls_and_preserve_arguments(self) -> None:
        player = Player.__new__(Player)
        with patch.object(Player, "_call", return_value="queued") as call:
            self.assertEqual(player.set_resource_pack("https://example.test/pack.zip", "abc", "prompt", True), "queued")
            self.assertEqual(call.call_args.args, ("setResourcePack", "https://example.test/pack.zip", "abc", True, "prompt"))

            self.assertEqual(
                player.add_resource_pack("66ae4e5e-c45b-4c79-8b78-65e6a10d2fd0", "https://example.test/second.zip", "a" * 40, "second", True),
                "queued",
            )
            self.assertEqual(
                call.call_args.args,
                ("addResourcePack", "66ae4e5e-c45b-4c79-8b78-65e6a10d2fd0", "https://example.test/second.zip", "a" * 40, "second", True),
            )

            self.assertEqual(player.remove_resource_pack("66ae4e5e-c45b-4c79-8b78-65e6a10d2fd0"), "queued")
            self.assertEqual(call.call_args.args, ("removeResourcePack", "66ae4e5e-c45b-4c79-8b78-65e6a10d2fd0"))

            self.assertEqual(player.remove_resource_packs(), "queued")
            self.assertEqual(call.call_args.args, ("removeResourcePacks",))


class PlayerCookieTest(unittest.IsolatedAsyncioTestCase):
    async def test_retrieve_cookie_converts_signed_java_bytes_to_python_bytes(self) -> None:
        player = Player.__new__(Player)
        key = NamespacedKey("pyjavabridge", "test_cookie")
        with patch.object(Player, "_call", new_callable=AsyncMock, return_value=[0, 127, -128, -1]) as call:
            self.assertEqual(await player.retrieve_cookie(key), bytes([0, 127, 128, 255]))
        call.assert_awaited_once_with("retrieveCookie", key)

    async def test_retrieve_cookie_preserves_missing_value(self) -> None:
        player = Player.__new__(Player)
        key = NamespacedKey("pyjavabridge", "missing_cookie")
        with patch.object(Player, "_call", new_callable=AsyncMock, return_value=None):
            self.assertIsNone(await player.retrieve_cookie(key))

    def test_store_cookie_serializes_bytes_as_transport_safe_integer_list(self) -> None:
        player = Player.__new__(Player)
        key = NamespacedKey("pyjavabridge", "test_cookie")
        with patch.object(Player, "_call", return_value="queued") as call:
            self.assertEqual(player.store_cookie(key, bytearray([0, 128, 255])), "queued")
        call.assert_called_once_with("storeCookie", key, [0, 128, 255])

    def test_store_cookie_rejects_non_bytes_input(self) -> None:
        player = Player.__new__(Player)
        key = NamespacedKey("pyjavabridge", "test_cookie")
        with self.assertRaises(TypeError):
            player.store_cookie(key, "not bytes")  # type: ignore[arg-type]


class WorldBorderTest(unittest.TestCase):
    def test_inside_border_query_is_synchronous(self) -> None:
        world = World.__new__(World)
        location = object()

        with patch.object(World, "_call_sync", return_value=False) as call_sync:
            self.assertFalse(world.is_inside_border(location))  # type: ignore[arg-type]

        call_sync.assert_called_once_with("isInsideBorder", location)


class WorldInfoTest(unittest.TestCase):
    def test_build_height_and_sea_level_properties_are_synchronous(self) -> None:
        world = World.__new__(World)

        with patch.object(World, "_call_sync", side_effect=[-64, 320, 63]) as call_sync:
            self.assertEqual(world.min_height, -64)
            self.assertEqual(world.max_height, 320)
            self.assertEqual(world.sea_level, 63)

        self.assertEqual(
            [call.args for call in call_sync.call_args_list],
            [("getMinHeight",), ("getMaxHeight",), ("getSeaLevel",)],
        )


class WorldChunkGeneratedTest(unittest.TestCase):
    def test_chunk_generated_query_is_synchronous_and_uses_chunk_coordinates(self) -> None:
        world = World.__new__(World)

        with patch.object(World, "_call_sync", return_value=True) as call_sync:
            self.assertTrue(world.is_chunk_generated(-2, 5))

        call_sync.assert_called_once_with("isChunkGenerated", -2, 5)


class PlayerCurrentInputTest(unittest.TestCase):
    def test_current_input_is_read_synchronously(self) -> None:
        player = Player.__new__(Player)
        input_state = {"forward": True, "backward": False}

        with patch.object(Player, "_call_sync", return_value=input_state) as call_sync:
            self.assertIs(player.current_input, input_state)
        self.assertEqual(call_sync.call_args.args, ("getCurrentInput",))


class PlayerMovementSpeedsTest(unittest.TestCase):
    def test_walk_and_fly_speed_properties_are_synchronous(self) -> None:
        player = Player.__new__(Player)

        with patch.object(Player, "_call_sync", side_effect=[0.2, 0.1]) as call_sync:
            self.assertEqual(player.walk_speed, 0.2)
            self.assertEqual(player.fly_speed, 0.1)

        self.assertEqual(
            [call.args for call in call_sync.call_args_list],
            [("getWalkSpeed",), ("getFlySpeed",)],
        )


class PlayerMovementStateTest(unittest.TestCase):
    def test_gliding_and_swimming_properties_are_synchronous(self) -> None:
        player = Player.__new__(Player)

        with patch.object(Player, "_call_sync", side_effect=[True, False]) as call_sync:
            self.assertTrue(player.is_gliding)
            self.assertFalse(player.is_swimming)

        self.assertEqual(
            [call.args for call in call_sync.call_args_list],
            [("isGliding",), ("isSwimming",)],
        )


if __name__ == "__main__":
    unittest.main()
