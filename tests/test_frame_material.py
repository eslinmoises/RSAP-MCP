import runpy
import unittest
from pathlib import Path
from types import SimpleNamespace


class FrameMaterialTest(unittest.TestCase):
    def test_robot_material_ro_is_specific_weight(self):
        source = Path(__file__).resolve().parents[1] / "scripts" / "import_revit_frame.py"
        script = runpy.run_path(str(source))
        label = SimpleNamespace(Data=SimpleNamespace())
        labels = SimpleNamespace(Create=lambda kind, name: label, Store=lambda value: None)
        script["_material"](labels)
        self.assertAlmostEqual(label.Data.RO, 76982.2025)
