import unittest
from eval_gate import Case, gate, score_case, summarise

CASES = [
    Case("price-1", "extraction", {"amount": 1250.0, "currency": "PKR"},
         tolerances={"amount": 0.5}),
    Case("city-1", "extraction", {"city": "Karachi"}),
    Case("tone-1", "support", {"reply": "sorry"}, contains=("reply",)),
    Case("math-1", "reasoning", {"total": 42}, tolerances={"total": 0}),
]
GOOD = {"price-1": {"amount": 1250.4, "currency": "PKR"},
        "city-1": {"city": "Karachi"},
        "tone-1": {"reply": "Sorry for the delay, fixed now."},
        "math-1": {"total": 42}}

def run(answers):
    return summarise([score_case(c, answers[c.case_id]) for c in CASES])

class EvalGateTests(unittest.TestCase):
    def test_good_answers_pass_everything(self):
        s = run(GOOD)
        self.assertEqual(s["overall"], 1.0)
        self.assertEqual(s["pass_rate"], 1.0)

    def test_numeric_tolerance_boundary(self):
        c = CASES[0]
        self.assertTrue(score_case(c, {"amount": 1250.5, "currency": "PKR"}).passed)
        r = score_case(c, {"amount": 1250.6, "currency": "PKR"})
        self.assertFalse(r.passed)
        self.assertIn("outside", r.failures[0])

    def test_missing_and_wrong_type_fields_fail_cleanly(self):
        r = score_case(CASES[1], {})
        self.assertFalse(r.passed); self.assertEqual(r.failures, ["city: missing"])
        r = score_case(CASES[1], "Karachi")
        self.assertFalse(r.passed); self.assertIn("expected object", r.failures[0])
        # bool must not sneak through a numeric tolerance check
        self.assertFalse(score_case(CASES[3], {"total": True}).passed)

    def test_contains_is_case_insensitive(self):
        self.assertTrue(score_case(CASES[2], {"reply": "SORRY about that"}).passed)

    def test_gate_passes_identical_run(self):
        ok, reasons = gate(run(GOOD), run(GOOD))
        self.assertTrue(ok); self.assertEqual(reasons, [])

    def test_gate_catches_category_collapse_and_regression(self):
        bad = dict(GOOD); bad["city-1"] = {"city": "Lahore"}
        ok, reasons = gate(run(bad), run(GOOD))
        self.assertFalse(ok)
        self.assertTrue(any("extraction" in r for r in reasons))
        self.assertTrue(any("city-1" in r for r in reasons))

    def test_gate_catches_missing_category(self):
        base = run(GOOD)
        cur = {"overall": 1.0, "pass_rate": 1.0,
               "categories": {"extraction": 1.0}, "passed_cases": base["passed_cases"]}
        ok, reasons = gate(cur, base)
        self.assertFalse(ok)
        self.assertTrue(any("missing" in r for r in reasons))

    def test_validation(self):
        with self.assertRaises(ValueError):
            summarise([])
        with self.assertRaises(ValueError):
            gate(run(GOOD), run(GOOD), max_overall_drop=-1)

if __name__ == "__main__":
    unittest.main(verbosity=2)
