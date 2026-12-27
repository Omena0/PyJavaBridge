"""Behavior tests for Pythonic wrapper properties."""
from __future__ import annotations

import unittest
from unittest.mock import patch

from bridge import Block, Player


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


if __name__ == "__main__":
    unittest.main()
