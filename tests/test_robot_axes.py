import math
import unittest

from robot_mcp.robot_axes import orient_bar


class FakeRobotBar:
    Gamma = 4.71238898038469
    Number = 1
    catalog_angle = 0

    def CalcGamma(self, x, y, z):
        return 3 * math.pi / 2

    def GetLocalMtx(self):
        a = math.radians(self.Gamma + self.catalog_angle)
        return 0, 0, 1, -math.sin(a), math.cos(a), 0, -math.cos(a), -math.sin(a), 0


class RobotAxesTest(unittest.TestCase):
    def test_corrects_vertical_section_from_the_actual_local_axes(self):
        bar = FakeRobotBar()
        dot = orient_bar(bar, (0, 1, 0))
        self.assertAlmostEqual(bar.Gamma, 270)
        self.assertAlmostEqual(dot, 1)

    def test_corrects_section_with_intrinsic_catalog_angle(self):
        bar = FakeRobotBar()
        bar.catalog_angle = 45
        orient_bar(bar, (0, 1, 0))
        self.assertAlmostEqual(bar.Gamma, 225)
