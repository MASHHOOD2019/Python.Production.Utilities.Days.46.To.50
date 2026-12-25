import tempfile
import unittest
from pathlib import Path

from importer import import_csv

CSV = """external_id,name,email,amount
1,Ayesha,ayesha@example.com,120.50
2,Bilal,bilal@example.com,75
1,Ayesha,ayesha@example.com,120.50
3,Bad Email,not-an-email,10
4,Negative,neg@example.com,-5
5,,missing-name@example.com,10
6,Text Amount,text@example.com,abc
"""


class ImporterTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.csv = self.dir / "in.csv"
        self.csv.write_text(CSV)
        self.state = self.dir / "state.json"

    def test_first_import(self):
        r = import_csv(self.csv, self.state)
        self.assertEqual(r.accepted, 2)
        self.assertEqual(r.duplicates, 1)
        self.assertEqual(len(r.quarantined), 4)
        reasons = {q["reason"] for q in r.quarantined}
        self.assertEqual(reasons, {"invalid email", "amount is negative",
                                   "missing name", "amount is not a number"})

    def test_reimport_is_idempotent(self):
        import_csv(self.csv, self.state)
        r = import_csv(self.csv, self.state)
        self.assertEqual(r.accepted, 0)
        self.assertEqual(r.duplicates, 3)

    def test_missing_column_rejected(self):
        bad = self.dir / "bad.csv"
        bad.write_text("external_id,name\n1,X\n")
        with self.assertRaises(ValueError):
            import_csv(bad, self.state)

    def test_no_temp_file_left_behind(self):
        import_csv(self.csv, self.state)
        self.assertEqual([p.name for p in self.dir.iterdir()
                          if p.suffix == ".tmp"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
