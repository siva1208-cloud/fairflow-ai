import numpy as np
import pandas as pd
import pytest

from fairflow.model import baseline, make_demo, metric_dict, validate
from fairflow.simulator import Scenario, expected_earnings, lowest_supported_price, max_subsidized_seats, simulate, tri_mode
from fairflow.strategies import Context, community_sponsored, intro_package, pay_what_you_can, sliding_scale

CTX = Context(60000, "Assumed (test)")


@pytest.fixture(scope="module")
def model():
    clean, problems, warnings = validate(make_demo())
    assert problems == [] and warnings == []
    return clean, *baseline(clean)


def test_earnings_identity(model):
    """Net earnings from the formula equal revenue minus every cost, to the dollar."""
    clean, metrics, raw = model
    c, e = clean["classes"], clean["expenses"]
    months = raw["months"]
    costs = (c["space_cost_usd"].sum() + e["amount_usd"].sum()) / months
    revenue = clean["registrations"]["price_paid_usd"].sum() / months
    assert abs(metric_dict(metrics)["E"].value - (revenue - costs)) < 1


def test_every_metric_tagged(model):
    for m in model[1]:
        assert m.tag in {"Observed", "Derived", "Assumed"}


def test_bad_file_gives_plain_english():
    d = make_demo()
    d["classes"].loc[0, "attended"] = 999
    _, problems, _ = validate(d)
    assert any("more people attending than the room holds" in p for p in problems)


def test_sparse_four_weeks_runs():
    d = make_demo()
    d["classes"] = d["classes"][d["classes"]["date"] < "2025-10-29"]
    d["registrations"] = d["registrations"][d["registrations"]["class_id"].isin(d["classes"]["class_id"])]
    d["expenses"] = d["expenses"][d["expenses"]["month"] == "2025-10"]
    clean, problems, warnings = validate(d)
    assert problems == [] and any("8 weeks" in w for w in warnings)
    _, raw = baseline(clean)
    assert raw["low_confidence"]
    for r in [sliding_scale(raw, CTX), community_sponsored(raw, CTX), pay_what_you_can(raw, CTX), intro_package(raw, CTX)]:
        assert r.assumptions and np.isfinite(r.monthly_earnings)


def test_triangular_mode_backs_out_mean():
    assert tri_mode(2, 6, 10) == pytest.approx(6)
    rng = np.random.default_rng(0)
    assert rng.triangular(2, tri_mode(2, 5, 10), 10, 200000).mean() == pytest.approx(5, abs=0.05)


def test_simulation_centres_on_expectation(model):
    _, _, raw = model
    sc = Scenario()
    assert simulate(raw, sc, draws=4000)["p50"] == pytest.approx(expected_earnings(raw, sc), rel=0.05)


def test_optimizers_answer_or_explain(model):
    _, _, raw = model
    for sc in [Scenario(), Scenario(q=(40, 30, 10)), Scenario(q=(60, 50, 10), classes_per_week=8)]:
        q, msg = lowest_supported_price(raw, sc)
        best, msg2 = max_subsidized_seats(raw, sc)
        assert isinstance(msg, str) and isinstance(msg2, str)
        if best is not None:
            assert best["earnings"] >= raw["T"] - 1
