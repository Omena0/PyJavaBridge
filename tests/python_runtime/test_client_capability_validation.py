import unittest

from bridge.extensions.client_mod.capabilities import validate_capabilities, validate_capability


class ClientCapabilityValidationTest(unittest.TestCase):
    def test_known_registry_and_sandbox_capabilities_are_accepted(self):
        for name in [
            "draw.2d.text",
            "chat.send",
            "event.subscriptions.on",
            "inventory.set",
            "storage.list",
            "logger.info",
            "server.request",
            "menu.add_button",
            "player.health",
            "player._rw.yaw",
        ]:
            self.assertEqual(validate_capability(name), name)

    def test_unknown_or_blank_capabilities_raise_actionable_errors(self):
        for name in ["draw.2d.txt", "", "  ", None, "menu.add_bogus", "player."]:
            with self.assertRaises(ValueError):
                validate_capability(name)

    def test_capability_lists_are_validated_not_silently_filtered(self):
        self.assertEqual(
            validate_capabilities(["chat.send", "player.pos"]),
            ["chat.send", "player.pos"],
        )
        with self.assertRaises(ValueError):
            validate_capabilities(["chat.send", "unknown.capability"])
        with self.assertRaises(ValueError):
            validate_capabilities("chat.send")


if __name__ == "__main__":
    unittest.main()
