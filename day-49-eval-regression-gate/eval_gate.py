"""Deterministic regression gate for AI answer quality.

The problem this solves for a client: a prompt or model change silently makes
answers worse and nobody notices until a customer does. This module scores a
golden set of cases field by field (exact, numeric-with-tolerance, substring),
aggregates per category, and compares against a stored baseline. The gate
fails if the overall score drops beyond a budget, if any single category
collapses, or if a previously passing case regresses. Pure functions, no
network, no randomness: the same inputs always produce the same verdict.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Case:
    case_id: str
    category: str
    expected: dict          # field -> expected value
    tolerances: dict = field(default_factory=dict)   # numeric field -> abs tol
    contains: tuple = ()    # fields checked as case-insensitive substrings


@dataclass
class CaseResult:
    case_id: str
    category: str
    passed: bool
    field_scores: dict      # field -> 0.0/1.0
    failures: list          # human-readable reasons

    @property
    def score(self) -> float:
        return sum(self.field_scores.values()) / len(self.field_scores) if self.field_scores else 1.0


def score_case(case: Case, answer: dict) -> CaseResult:
    if not isinstance(answer, dict):
        return CaseResult(case.case_id, case.category, False, {},
                          [f"answer is {type(answer).__name__}, expected object"])
    scores, failures = {}, []
    for name, expected in case.expected.items():
        if name not in answer:
            scores[name] = 0.0; failures.append(f"{name}: missing"); continue
        got = answer[name]
        if name in case.tolerances:
            tol = case.tolerances[name]
            ok = isinstance(got, (int, float)) and not isinstance(got, bool) \
                and abs(got - expected) <= tol
            if not ok:
                failures.append(f"{name}: {got!r} outside {expected} +/- {tol}")
        elif name in case.contains:
            ok = isinstance(got, str) and str(expected).lower() in got.lower()
            if not ok:
                failures.append(f"{name}: {got!r} does not contain {expected!r}")
        else:
            ok = got == expected
            if not ok:
                failures.append(f"{name}: {got!r} != {expected!r}")
        scores[name] = 1.0 if ok else 0.0
    return CaseResult(case.case_id, case.category, all(v == 1.0 for v in scores.values()),
                      scores, failures)


def summarise(results: list[CaseResult]) -> dict:
    if not results:
        raise ValueError("cannot summarise zero results")
    by_cat: dict[str, list[float]] = {}
    for r in results:
        by_cat.setdefault(r.category, []).append(r.score)
    return {
        "overall": sum(r.score for r in results) / len(results),
        "pass_rate": sum(r.passed for r in results) / len(results),
        "categories": {c: sum(v) / len(v) for c, v in sorted(by_cat.items())},
        "passed_cases": sorted(r.case_id for r in results if r.passed),
    }


def gate(current: dict, baseline: dict, max_overall_drop: float = 0.02,
         max_category_drop: float = 0.10) -> tuple[bool, list[str]]:
    """Compare a fresh summary with the stored baseline. Returns (ok, reasons)."""
    if max_overall_drop < 0 or max_category_drop < 0:
        raise ValueError("drop budgets must be non-negative")
    reasons = []
    drop = baseline["overall"] - current["overall"]
    if drop > max_overall_drop:
        reasons.append(f"overall dropped {drop:.3f} (budget {max_overall_drop})")
    for cat, base_score in baseline["categories"].items():
        now = current["categories"].get(cat)
        if now is None:
            reasons.append(f"category {cat!r} missing from current run")
        elif base_score - now > max_category_drop:
            reasons.append(f"category {cat!r} dropped {base_score - now:.3f} "
                           f"(budget {max_category_drop})")
    regressed = sorted(set(baseline["passed_cases"]) - set(current["passed_cases"]))
    if regressed:
        reasons.append(f"previously passing cases now fail: {', '.join(regressed)}")
    return (not reasons, reasons)
