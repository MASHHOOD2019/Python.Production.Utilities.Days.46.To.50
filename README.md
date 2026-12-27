# Python Days 46-50

Daily engineering programs by **Mashhood Ali**. One real, tested program per day, industrial patterns, no toy examples.

Day 46 (dependency auditor) lives in `code-foundry`; this repository carries the Python programs from Day 47 onward for the 46-50 block.

## Programs

- Day 47: idempotent CSV importer (`day-47-idempotent-csv-import/`)

## Day 49: AI Answer Regression Gate

[`day-49-eval-regression-gate/`](day-49-eval-regression-gate/) - the check
that stops a prompt or model change from silently making a client's AI
answers worse. Golden cases are scored field by field (exact match, numeric
with tolerance, substring), aggregated per category, and compared against a
stored baseline. The gate fails if the overall score drops beyond budget, if
any single category collapses, or if a previously passing case regresses,
and it names the exact cases. Pure deterministic functions, no network.
8 unit tests.

![Day 49 actual test output](docs/screenshots/day-49-output.svg)

```bash
cd day-49-eval-regression-gate
python3 -m unittest -v
```
