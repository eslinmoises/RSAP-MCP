import unittest

from robot_mcp.revit_transfer import build_frame, intermediate_contacts


FIXED_END = [False] * 6
RELEASE = [False, False, False, False, True, True]


def member(id_, start, end, release_start=FIXED_END, release_end=FIXED_END):
    return {
        "id": id_,
        "section": "W310X79",
        "start": start,
        "end": end,
        "basis_y": [0, 1, 0],
        "basis_z": [0, 0, 1],
        "role": "StructuralRoleBeam",
        "material": "Steel ASTM A992",
        "release": {"start": release_start, "end": release_end},
    }


class RevitTransferTest(unittest.TestCase):
    def test_reports_near_interior_contact_without_cutting_receiving_bar(self):
        source = {
            "fixed": 0, "free": 1,
            "bars": [
                member("10", [0, 0, 0], [1000, 0, 0], RELEASE, RELEASE),
                member("20", [500, 0.02, 0], [500, 500, 0]),
            ],
            "supports": [{"id": "30", "point": [0.01, 0, 0],
                          "restraint": [0, 0, 0, 1, 1, 1]}],
        }
        frame = build_frame(source)
        first, tributary = frame.bars
        self.assertEqual(len(frame.nodes), 4)
        self.assertNotEqual(first.end, tributary.start)
        self.assertEqual(intermediate_contacts(frame), {1: [tributary.start]})
        self.assertEqual(first.releases, tuple(RELEASE + RELEASE))
        self.assertEqual(frame.supports, {first.start: (True, True, True, False, False, False)})

    def test_crossed_bars_without_a_source_node_remain_independent(self):
        frame = build_frame({
            "fixed": 0, "free": 1, "supports": [],
            "bars": [member("1", [0, 0, 0], [1000, 0, 0]),
                     member("2", [500, -500, 0], [500, 500, 0])],
        })
        self.assertEqual(len(frame.bars), 2)

    def test_primary_is_one_robot_bar_with_an_intermediate_source_node(self):
        frame = build_frame({
            "fixed": 0, "free": 1, "supports": [],
            "bars": [member("1", [0, 0, 0], [1000, 0, 0], RELEASE, RELEASE),
                     member("2", [500, 0, 0], [500, 500, 0])],
        })
        primary, secondary = frame.bars
        self.assertEqual((primary.source_id, secondary.source_id), ("1", "2"))
        self.assertEqual(primary.releases, tuple(RELEASE + RELEASE))
        self.assertEqual(frame.nodes[secondary.start], (500, 0, 0))


if __name__ == "__main__":
    unittest.main()
