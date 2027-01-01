"""Tests for the curated root import surface."""
from __future__ import annotations

import unittest
import inspect
from typing import is_typeddict

import bridge
from bridge.connection import BridgeConnection


class PublicExportsTest(unittest.TestCase):
    def test_all_exports_exist_and_are_unique(self) -> None:
        self.assertEqual(len(bridge.__all__), len(set(bridge.__all__)))
        for name in bridge.__all__:
            with self.subTest(name=name):
                self.assertTrue(hasattr(bridge, name), f"missing root export: {name}")

    def test_star_import_exposes_only_the_curated_surface(self) -> None:
        namespace: dict[str, object] = {}
        exec("from bridge import *", namespace)

        self.assertEqual(set(bridge.__all__), set(namespace) - {"__builtins__"})
        self.assertEqual(bridge.AtomicAbortCount.__name__, "AtomicAbortCount")
        self.assertFalse(hasattr(bridge.AtomicAbortCount(), "set"))
        for internal_name in ("asyncio", "os", "runpy", "sys", "Any", "Callable", "Dict", "_bootstrap"):
            self.assertNotIn(internal_name, namespace)



class EventFieldsTest(unittest.TestCase):
    def test_event_fields_is_an_optional_typed_mapping(self) -> None:
        fields = bridge.EventFields
        self.assertTrue(is_typeddict(fields))
        self.assertEqual(fields.__required_keys__, frozenset())
        self.assertIn("player", fields.__optional_keys__)
        self.assertIn("from", fields.__optional_keys__)
        self.assertIn("damage", fields.__optional_keys__)


class EventOptionalFieldsTest(unittest.TestCase):
    def test_missing_optional_payload_fields_resolve_to_none(self) -> None:
        event = bridge.Event.__new__(bridge.Event)
        event.fields = {}

        for name in ("player", "entity", "block", "damage", "damage_cause", "target"):
            with self.subTest(name=name):
                self.assertIsNone(getattr(event, name))


class EventSpecificPayloadTypesTest(unittest.TestCase):
    def test_common_event_payload_typed_dicts_have_expected_required_keys(self) -> None:
        expected = {
            bridge.PlayerMoveEventFields: {"player", "from", "to"},
            bridge.PlayerInteractEventFields: {"player", "action", "hand"},
            bridge.EntityDamageEventFields: {"entity", "damage", "final_damage", "damage_cause"},
            bridge.EntityTargetEventFields: {"entity", "target", "reason"},
            bridge.InventoryClickEventFields: {"player", "inventory", "slot", "item"},
        }
        for payload, required in expected.items():
            with self.subTest(payload=payload.__name__):
                self.assertTrue(is_typeddict(payload))
                self.assertEqual(payload.__required_keys__, frozenset(required))
                self.assertTrue(bridge.EventFields.__optional_keys__.issubset(payload.__optional_keys__ | payload.__required_keys__))

    def test_event_class_accepts_payload_type_parameters(self) -> None:
        typed_event = bridge.Event[bridge.PlayerMoveEventFields]
        self.assertIs(typed_event.__origin__, bridge.Event)


class PlayerInputTypeTest(unittest.TestCase):
    def test_player_input_is_a_public_typed_mapping(self) -> None:
        self.assertTrue(is_typeddict(bridge.PlayerInput))
        self.assertEqual(
            bridge.PlayerInput.__required_keys__,
            frozenset({"forward", "backward", "left", "right", "jump", "sneak", "sprint"}),
        )

    def test_player_skin_parts_and_client_setting_enums_are_public(self) -> None:
        self.assertTrue(is_typeddict(bridge.PlayerSkinParts))
        self.assertEqual(
            bridge.PlayerSkinParts.__required_keys__,
            frozenset({"cape", "jacket", "left_sleeve", "right_sleeve", "left_pants", "right_pants", "hat"}),
        )
        self.assertEqual(bridge.MainHand.RIGHT.name, "RIGHT")
        self.assertEqual(bridge.ChatVisibility.FULL.name, "FULL")
        self.assertEqual(bridge.ParticleVisibility.ALL.name, "ALL")


class CommandFieldsTest(unittest.TestCase):
    def test_command_fields_are_optional_and_cover_command_payload(self) -> None:
        fields = bridge.CommandFields
        self.assertTrue(is_typeddict(fields))
        self.assertEqual(fields.__required_keys__, frozenset({"event", "sender", "player", "location", "world", "label", "args", "command"}))

    def test_command_context_is_available_for_annotations(self) -> None:
        self.assertTrue(hasattr(bridge.CommandContext, "__annotations__"))
        self.assertIn("fields", bridge.CommandContext.__annotations__)

class StructuredContainerTypesTest(unittest.TestCase):
    def test_world_and_block_payloads_are_typed_dicts(self) -> None:
        self.assertTrue(is_typeddict(bridge.WorldBorderSettings))
        self.assertEqual(bridge.WorldBorderSettings.__required_keys__, frozenset())
        self.assertTrue(is_typeddict(bridge.BlockSnapshotEntry))
        self.assertEqual(bridge.BlockSnapshotEntry.__required_keys__, frozenset({"x", "y", "z", "type"}))

    def test_spawn_raytrace_recipe_and_firework_payloads_are_typed_dicts(self) -> None:
        for payload in (bridge.BatchSpawnSpec, bridge.BlockRayTraceResult, bridge.MerchantRecipeData, bridge.FireworkEffectData):
            with self.subTest(payload=payload.__name__):
                self.assertTrue(is_typeddict(payload))
        self.assertEqual(bridge.BatchSpawnSpec.__required_keys__, frozenset({"location", "type"}))
        self.assertEqual(bridge.MerchantRecipeData.__required_keys__, frozenset({"result", "ingredients"}))
        self.assertEqual(bridge.FireworkEffectData.__required_keys__, frozenset({"type"}))

class DatapackSignatureTest(unittest.TestCase):
    def test_worldgen_and_tag_signatures_match_documented_public_api(self) -> None:
        from bridge.wrappers import Datapack

        worldgen = inspect.signature(Datapack.register_worldgen)
        tag = inspect.signature(Datapack.register_tag)

        self.assertEqual(list(worldgen.parameters), ["self", "category", "name", "json_obj"])
        self.assertEqual(list(tag.parameters), ["self", "tag_type", "name", "values", "replace"])
        self.assertIs(tag.parameters["replace"].default, False)


class PDCTypeTest(unittest.TestCase):
    def test_supported_scalar_types_are_typed_descriptors(self) -> None:
        expected = {
            "BYTE": int,
            "SHORT": int,
            "INTEGER": int,
            "LONG": int,
            "FLOAT": float,
            "DOUBLE": float,
            "STRING": str,
            "BYTE_ARRAY": list,
            "INTEGER_ARRAY": list,
            "LONG_ARRAY": list,
            "TAG_CONTAINER": dict,
            "TAG_CONTAINER_ARRAY": list,
        }
        for name in expected:
            with self.subTest(name=name):
                value_type = getattr(bridge.PDCType, name)
                self.assertEqual(value_type.name, name)
                self.assertIsInstance(value_type, bridge.PDCType)
        self.assertEqual(bridge.PDCType[int].__origin__, bridge.PDCType)

    def test_unsupported_persistent_types_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            bridge.PDCType("UNKNOWN")

class NamespacedKeyTest(unittest.TestCase):
    def test_namespace_and_key_validation(self) -> None:
        key = bridge.NamespacedKey("my_plugin", "quest/stage")
        self.assertEqual(key.namespace, "my_plugin")
        self.assertEqual(key.key, "quest/stage")
        self.assertEqual(str(key), "my_plugin:quest/stage")
        self.assertNotEqual(key, "my_plugin:quest/stage")
        self.assertEqual(bridge.NamespacedKey.from_string("minecraft:diamond"), bridge.NamespacedKey.minecraft("diamond"))
        self.assertEqual(bridge.NamespacedKey.from_string("plain"), bridge.NamespacedKey.minecraft("plain"))
        with self.assertRaises((AttributeError, TypeError)):
            key.namespace = "other"

    def test_invalid_namespaced_keys_are_rejected(self) -> None:
        for namespace, key in (("Invalid", "key"), ("plugin", "UpperCase"), ("bad namespace", "key"), ("plugin", "a:b")):
            with self.subTest(namespace=namespace, key=key):
                with self.assertRaises(ValueError):
                    bridge.NamespacedKey(namespace, key)
        with self.assertRaises(ValueError):
            bridge.NamespacedKey.from_string("plugin:")

    def test_bridge_value_round_trip_preserves_namespace_and_key(self) -> None:
        original = bridge.NamespacedKey("my_plugin", "data/value")
        encoded = BridgeConnection._serialize(None, original)
        self.assertEqual(encoded["__value__"], "NamespacedKey")
        decoded = BridgeConnection._deserialize(None, encoded)
        self.assertEqual(decoded, original)

class AtomicAbortCountTest(unittest.TestCase):
    def test_count_is_int_like_and_clamped(self) -> None:
        count = bridge.AtomicAbortCount()
        self.assertEqual(int(count), 0)
        self.assertFalse(count)

        count._set(3)
        self.assertEqual(int(count), 3)
        self.assertEqual(count, 3)
        self.assertEqual(str(count), "3")
        self.assertTrue(count)

        count._set(-1)
        self.assertEqual(int(count), 0)


class ExtensionExportsTest(unittest.TestCase):
    def test_all_extension_exports_exist_and_are_unique(self) -> None:
        import bridge.extensions as extensions

        self.assertEqual(len(extensions.__all__), len(set(extensions.__all__)))
        for name in extensions.__all__:
            with self.subTest(name=name):
                self.assertTrue(hasattr(extensions, name), f"missing extension export: {name}")

    def test_extension_star_import_matches_curated_surface(self) -> None:
        import bridge.extensions as extensions

        namespace: dict[str, object] = {}
        exec("from bridge.extensions import *", namespace)

        self.assertEqual(set(extensions.__all__), set(namespace) - {"__builtins__"})
