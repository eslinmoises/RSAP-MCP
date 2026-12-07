import unittest

from robot_mcp.revit_offsets import matched_offsets


class RevitOffsetsTest(unittest.TestCase):
    def test_exact_axis_gets_transverse_offset_without_relocating_joint(self):
        beam = {"id": "30", "physical": "40", "section": "W310X79",
                "start": [0, 0, 0], "end": [3000, 0, 0]}
        physical = {
            "id": "40", "section": "W310X79", "start": [3000, 0, 0], "end": [0, 0, 0],
            "yz_justification": "Uniform", "y_justification": "Center", "z_justification": "Center",
            "basis_y": [0, -0.8, 0.6], "basis_z": [0, 0.6, 0.8],
            "y_offset_mm": 0.0, "z_offset_mm": -150.0,
        }
        offsets, skipped = matched_offsets([beam], [physical])
        self.assertEqual(offsets, {"30": (0.0, -90.0, -120.0)})
        self.assertEqual(skipped, {})
        physical["start"][1] = physical["end"][1] = 800
        offsets, skipped = matched_offsets([beam], [physical])
        self.assertEqual(offsets, {})
        self.assertIn("30", skipped)
