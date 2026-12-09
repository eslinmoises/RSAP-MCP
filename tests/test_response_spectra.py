import runpy
import unittest
from pathlib import Path
from types import SimpleNamespace

SCRIPT = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "import_response_spectra.py"))


class Points(list):
    Clear = list.clear

    @property
    def Count(self):
        return len(self)

    def Add(self, period, ordinate):
        self.append((period, ordinate))


class ResponseSpectraTest(unittest.TestCase):
    def test_acceleration_in_si_is_preserved_in_effective_excitation(self):
        points = Points()
        params = SimpleNamespace(Spectrum=SimpleNamespace(Points=points), ExcitationDir=SimpleNamespace())
        case = SimpleNamespace(GetAnalysisParams=lambda: params, SetAnalysisParams=lambda _: None)
        SCRIPT["_set_spectrum"](case, "Prueba", "Y", [(0, 1.25), (1, 0.5)], 0.05)

        self.assertAlmostEqual(points[0][1] * params.ExcitationDir.Y, 1.25)
        self.assertAlmostEqual(points[1][1] * params.ExcitationDir.Y, 0.5)
        self.assertEqual((params.ExcitationDir.X, params.ExcitationDir.Z), (0, 0))

    def test_rejects_repeated_periods(self):
        definition = {"number": 2, "name": "Prueba", "axis": "X", "points_si": [(0, 1), (0, 2)]}
        with self.assertRaises(ValueError):
            SCRIPT["_read_definitions"]([definition], 1)


if __name__ == "__main__":
    unittest.main()
