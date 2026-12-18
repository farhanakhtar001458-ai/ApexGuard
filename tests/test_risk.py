"""Risk scoring tests — fixed initial weights (50/30/10/10), category bounds
LOW 0–39 / MEDIUM 40–69 / HIGH 70–100, honest handling of missing metrics."""

from __future__ import annotations

import pytest

from roadguard.analytics.risk import category_for, score_risk
from roadguard.schemas import RiskCategory


def test_default_weights_are_the_brief_values():
    r = score_risk(None, None, None, None)
    assert r.weights["ttc"] == 50.0
    assert r.weights["pet"] == 30.0
    assert r.weights["distance"] == 10.0
    assert r.weights["rel_speed"] == 10.0


def test_all_metrics_missing_scores_zero_low():
    r = score_risk(None, None, None, None)
    assert r.total == 0.0
    assert r.category == RiskCategory.LOW
    assert any("unavailable" in f for f in r.factors)


def test_worst_case_scores_high():
    # TTC→0, PET→0, distance→0, rel speed ≥ reference → full marks
    r = score_risk(0.0, 0.0, 0.0, 120.0)
    assert r.total == pytest.approx(100.0, abs=1e-6)
    assert r.category == RiskCategory.HIGH
    assert r.ttc_points == pytest.approx(50.0)
    assert r.pet_points == pytest.approx(30.0)
    assert r.distance_points == pytest.approx(10.0)


def test_component_bounds_respect_weights():
    r = score_risk(0.7, 2.0, 5.0, 60.0)
    assert 0.0 <= r.total <= 100.0
    assert r.ttc_points <= 50.0 + 1e-9
    assert r.pet_points <= 30.0 + 1e-9
    assert r.distance_points <= 10.0 + 1e-9
    assert r.rel_speed_points <= 10.0 + 1e-9
    # components are rounded to 1 dp individually; total is rounded to 1 dp
    assert r.total == pytest.approx(
        r.ttc_points + r.pet_points + r.distance_points + r.rel_speed_points, abs=0.15
    )


def test_category_boundaries():
    assert category_for(0.0) == RiskCategory.LOW
    assert category_for(39.99) == RiskCategory.LOW
    assert category_for(40.0) == RiskCategory.MEDIUM
    assert category_for(69.99) == RiskCategory.MEDIUM
    assert category_for(70.0) == RiskCategory.HIGH
    assert category_for(100.0) == RiskCategory.HIGH


def test_lower_ttc_never_lowers_score():
    worse = score_risk(0.3, None, 10.0, None)
    better = score_risk(1.4, None, 10.0, None)
    assert worse.total > better.total


def test_none_vs_worst_case_ordering():
    none_case = score_risk(None, None, None, None)
    worst = score_risk(0.1, 0.1, 1.0, 100.0)
    assert none_case.total < worst.total


def test_confidence_reflects_input_quality():
    low = score_risk(0.5, 1.0, 4.0, 50.0,
                     confidence_inputs={"track_support": 0.3, "calibration": 0.0,
                                        "persistence": 0.4})
    high = score_risk(0.5, 1.0, 4.0, 50.0,
                      confidence_inputs={"track_support": 1.0, "calibration": 1.0,
                                         "persistence": 1.0})
    assert high.confidence > low.confidence
    assert 0.0 <= low.confidence <= 1.0


def test_custom_weights_override():
    r = score_risk(0.5, None, None, None, weights={"ttc": 100.0, "pet": 0.0,
                                                   "distance": 0.0, "rel_speed": 0.0})
    # only TTC contributes, weight 100 → total = 100 * s_ttc ≤ 100
    assert r.weights["ttc"] == 100.0
    assert r.total == pytest.approx(r.ttc_points, abs=1e-6)
