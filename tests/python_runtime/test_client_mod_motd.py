import unittest

from bridge.extensions.client_mod import RichGradient, RichLine, RichMotdText, RichSpan, StatusResponse


class ClientModMotdTests(unittest.TestCase):
    def test_rich_motd_serializes_to_single_motd_object(self):
        response = StatusResponse(
            server_name="Test",
            motd=RichMotdText(
                lines=[
                    RichLine(spans=[RichSpan("Hi", color="gold", bold=True)]),
                    RichLine(text="grad", gradient=RichGradient("#55ffff", "#ff55ff")),
                ],
                background="AAAA",
            ),
        )
        data = response.to_dict()
        self.assertNotIn("motd_lines", data)
        self.assertEqual(data["server_name"], "Test")
        motd = data["motd"]
        self.assertEqual(motd["background"], "AAAA")
        self.assertEqual(motd["lines"][0]["runs"][0]["text"], "Hi")
        self.assertEqual(motd["lines"][0]["runs"][0]["color"], "gold")
        self.assertEqual(motd["lines"][0]["runs"][0]["format"]["bold"], True)
        self.assertEqual(motd["lines"][1]["text"], "grad")
        self.assertEqual(motd["lines"][1]["gradient"], {"from": "#55ffff", "to": "#ff55ff", "angle": 0.0})

    def test_more_than_two_motd_lines_is_rejected(self):
        with self.assertRaises(ValueError):
            RichMotdText(lines=["one", "two", "three"])

    def test_two_motd_lines_are_allowed(self):
        self.assertEqual(len(RichMotdText(lines=["one", "two"]).to_dict()["lines"]), 2)

    def test_plain_string_motd_is_wrapped_as_single_line(self):
        data = StatusResponse(motd="Plain").to_dict()
        self.assertEqual(data["motd"], {"lines": [{"text": "Plain"}]})


if __name__ == "__main__":
    unittest.main()
