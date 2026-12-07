import unittest

from robot_mcp.revit_transfer import Frame, Segment
from robot_mcp.roof_loads import RoofZone, distribute_roof_zones


class RoofLoadTest(unittest.TestCase):
    def test_partial_pressure_preserves_force_and_transverse_moment(self):
        frame = Frame(
            {1: (0, 0, 1000), 2: (1000, 0, 1000), 3: (0, 1000, 500), 4: (1000, 1000, 500)},
            [
                Segment("1", 1, 2, "S", "M", "Beam", (0, 0, 1), (False,) * 12),
                Segment("2", 4, 3, "S", "M", "Beam", (0, 0, 1), (False,) * 12),
            ],
            {},
        )
        zone = RoofZone(0.25, 0.75, 0, 0.5, (0, 0, -1000))
        loads = distribute_roof_zones(frame, [zone], eave_y=1, ridge_z=1, fall=0.5)
        first, second = loads
        self.assertEqual((first.bar, second.bar), (1, 2))
        self.assertAlmostEqual(first.x1, 0.25)
        self.assertAlmostEqual(second.x1, 0.25)
        self.assertAlmostEqual(first.force_per_m[2], -375.0)
        self.assertAlmostEqual(second.force_per_m[2], -125.0)

    def test_missing_support_raises_instead_of_dropping_area(self):
        frame = Frame({}, [], {})
        with self.assertRaisesRegex(ValueError, "sin líneas"):
            distribute_roof_zones(
                frame, [RoofZone(0, 1, 0, 1, (0, 0, -1))], eave_y=1, ridge_z=1, fall=0.5,
            )
