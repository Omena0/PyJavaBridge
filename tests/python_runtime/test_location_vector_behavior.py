import math
import unittest

from bridge import Location, Vector


class LocationBehaviorTest(unittest.TestCase):
    def test_add_and_subtract_vectors_preserves_world_and_rotation(self):
        origin = Location(2.5, -60, 4.25, world="world", yaw=45, pitch=-10)
        offset = Vector(1.5, 3, -4.25)

        moved = origin + offset
        difference = moved - origin

        self.assertEqual((moved.x, moved.y, moved.z), (4, -57, 0))
        self.assertIs(moved.world, origin.world)
        self.assertEqual((moved.yaw, moved.pitch), (45, -10))
        self.assertEqual((difference.x, difference.y, difference.z), (1.5, 3, -4.25))
        self.assertEqual((origin.x, origin.y, origin.z), (2.5, -60, 4.25))

    def test_distance_squared_midpoint_and_clone_have_exact_values(self):
        start = Location(1, 2, 3, world="world")
        end = Location(4, 6, 3, world="world")

        self.assertEqual(start.distance_squared(end), 25)
        self.assertEqual(start.distance(end), 5)
        midpoint = start.midpoint(end)
        self.assertEqual((midpoint.x, midpoint.y, midpoint.z), (2.5, 4, 3))

        clone = start.clone()
        self.assertIsNot(clone, start)
        self.assertEqual((clone.x, clone.y, clone.z), (1, 2, 3))
        self.assertIs(clone.world, start.world)

    def test_normalize_returns_unit_coordinates_and_zero_is_stable(self):
        location = Location(3, 4, 0, world="world", yaw=20, pitch=-5)
        normalized = location.normalize()
        self.assertTrue(math.isclose(normalized.x, 0.6))
        self.assertTrue(math.isclose(normalized.y, 0.8))
        self.assertEqual(normalized.z, 0)
        self.assertEqual((normalized.yaw, normalized.pitch), (20, -5))
        self.assertEqual((location.x, location.y, location.z), (3, 4, 0))

        zero = Location(0, 0, 0, world="world")
        stable = zero.normalize()
        self.assertIsNot(stable, zero)
        self.assertEqual((stable.x, stable.y, stable.z), (0, 0, 0))

    def test_unsupported_location_operand_fails_instead_of_coercing(self):
        location = Location(1, 2, 3)
        with self.assertRaises(TypeError):
            _ = location + (1, 2, 3)


class VectorBehaviorTest(unittest.TestCase):
    def test_vector_and_tuple_arithmetic_returns_expected_components(self):
        vector = Vector(2, -3, 4)

        added = vector + Vector(-1, 5, 0)
        subtracted = vector - [1, 2, 3]
        scaled = 3 * vector
        componentwise = vector * (0.5, 2, -1)

        self.assertEqual((added.x, added.y, added.z), (1, 2, 4))
        self.assertEqual((subtracted.x, subtracted.y, subtracted.z), (1, -5, 1))
        self.assertEqual((scaled.x, scaled.y, scaled.z), (6, -9, 12))
        self.assertEqual((componentwise.x, componentwise.y, componentwise.z), (1, -6, -4))
        self.assertEqual((vector.x, vector.y, vector.z), (2, -3, 4))

    def test_wrong_tuple_dimensions_fail_without_coercion(self):
        with self.assertRaises(TypeError):
            _ = Vector(1, 2, 3) + (4, 5)


if __name__ == "__main__":
    unittest.main()
