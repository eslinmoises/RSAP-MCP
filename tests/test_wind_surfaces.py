import unittest

from robot_mcp.wind_surfaces import export_cases


class WindSurfaceTest(unittest.TestCase):
    def test_equal_roof_pressures_y_and_cut_hole(self):
        case = {
            "id": "WX+IP+OD", "dir": "X", "sign": "+", "cond": "OD", "ip": "+",
            "roof_var": "u", "p_vals": dict(w1=0, w2=0, w3=0, w4=0, l=0, s=0, r1=-1),
            "res": dict(Fx=0, Fy=-1, Fz=79, dFy_lint=0),
        }
        source = {
            "datos": dict(LX=10, LY=8, he=7, hr=11, hx0=0, hx1=1, hy0=1, hy1=2),
            "covenin": {"casos": [case]},
            "asce": {"casos": []},
        }
        result = export_cases(source, floor_z=0.3)
        converted = result["cases"][0]
        self.assertAlmostEqual(converted["resultant_kN"][1], -0.00980665)
        self.assertAlmostEqual(converted["resultant_kN"][2], 79 * 0.00980665)
        self.assertEqual(len([s for s in converted["surfaces"] if s["kind"] == "roof"]), 5)


if __name__ == "__main__":
    unittest.main()
