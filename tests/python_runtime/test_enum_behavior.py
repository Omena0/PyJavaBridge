import unittest

from bridge import EffectType, Enchantment, GameMode, Material
from bridge import ChatVisibility, MainHand, ParticleVisibility, ResourcePackStatus
from bridge.utils import _enum_from


class PublicEnumBehaviorTest(unittest.TestCase):
    def test_material_name_prefixes_normalize_to_canonical_value(self):
        lower = Material.from_name("minecraft:stone")
        upper = Material.from_name("MINECRAFT:STONE")
        canonical = Material.STONE

        self.assertEqual(str(lower), "STONE")
        self.assertEqual(lower, canonical)
        self.assertEqual(upper, canonical)
        self.assertEqual(lower.type, "org.bukkit.Material")

    def test_enum_values_compare_by_type_and_case_insensitive_name(self):
        survival = GameMode.from_name("survival")

        self.assertEqual(survival, GameMode.SURVIVAL)
        self.assertEqual(survival, "SURVIVAL")
        self.assertEqual(survival, "survival")
        self.assertNotEqual(Material.from_name("STONE"), GameMode.from_name("STONE"))
        self.assertEqual(hash(survival), hash(GameMode.SURVIVAL))

    def test_effect_and_enchantment_values_keep_their_public_names(self):
        self.assertEqual(str(EffectType.SPEED), "SPEED")
        self.assertEqual(EffectType.SPEED.type, "org.bukkit.potion.PotionEffectType")
        self.assertEqual(str(Enchantment.SHARPNESS), "SHARPNESS")
        self.assertEqual(Enchantment.SHARPNESS.type, "org.bukkit.enchantments.Enchantment")

    def test_paper_client_settings_deserialize_as_public_enum_types(self):
        values = (
            ("com.destroystokyo.paper.ClientOption$ChatVisibility", "FULL", ChatVisibility),
            ("org.bukkit.inventory.MainHand", "RIGHT", MainHand),
            ("com.destroystokyo.paper.ClientOption$ParticleVisibility", "ALL", ParticleVisibility),
            ("org.bukkit.event.player.PlayerResourcePackStatusEvent$Status", "ACCEPTED", ResourcePackStatus),
        )
        for type_name, name, expected_type in values:
            with self.subTest(type_name=type_name):
                value = _enum_from(type_name, name)
                self.assertIsInstance(value, expected_type)
                self.assertEqual(value.name, name)


if __name__ == "__main__":
    unittest.main()
