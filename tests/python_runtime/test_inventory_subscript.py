import unittest

from bridge import wrappers


class InventorySubscriptTest(unittest.TestCase):
    def make(self):
        inv = wrappers.Inventory.__new__(wrappers.Inventory)
        inv._handle = None
        inv.fields = {"size": 9}
        inv._target = None
        return inv

    def test_empty_and_out_of_range_slots_read_as_none(self):
        inv = self.make()
        self.assertIsNone(inv[0])
        self.assertIsNone(inv[99])

    def test_assignment_grows_contents_and_reads_back(self):
        inv = self.make()
        inv[3] = "item"
        self.assertEqual("item", inv[3])
        self.assertIsNone(inv[1])
        self.assertTrue(hasattr(wrappers.Inventory, "get_item"))
        self.assertEqual("item", inv.get_item(3))
        self.assertIsNone(inv.get_item(99))

    def test_negative_slot_is_rejected(self):
        inv = self.make()
        with self.assertRaises(Exception):
            inv[-1]


if __name__ == "__main__":
    unittest.main()
