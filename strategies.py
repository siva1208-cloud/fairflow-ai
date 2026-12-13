"""The four pricing strategies (brief Section 9.3). Each returns a ScenarioResult whose
assumptions list is a first-class output: (name, value, source tag)."""
from dataclasses import dataclass, field

import numpy as np

from .affordability import cai


@dataclass
class Context:
    income: float                 # median household income for the instructor's ZIP
    income_source: str            # e.g. "Assumed (placeholder)" or "Observed (ACS B19013, 2024 5-yr)"
    thresholds: tuple = (1.0, 2.5)


@dataclass
class ScenarioResult:
    name: str
    monthly_earnings: float
    hourly_earnings: float
    affordability: dict           # label -> (price, pct of income, flag)
    subsidized_seats: float
    breakeven_attendance: float
    assumptions: list             # (name, value, source)
    notes: list = field(default_factory=list)

    def worst_flag(self):
        order = {"Accessible": 0, "Stretch": 1, "Out of reach": 2}
        return min((v[2] for v in self.affordability.values()), key=order.get)  # most accessible tier on offer


def _aff(ctx, items):
    return {label: (price, *cai(price, ctx.income, ctx.thresholds)) for label, price in items}


def _common(ctx):
    return [("Median household income in your ZIP", f"${ctx.income:,.0f}", ctx.income_source),
            ("Affordability thresholds", f"{ctx.thresholds[0]}% / {ctx.thresholds[1]}%", "Assumed (default)")]


def sliding_scale(raw, ctx, q=(25.0, 18.0, 10.0), s=(0.2, 0.5, 0.3), share_source="Assumed (default)"):
    """Three self-selected tiers (Sustainer, Community, Supported) replace the current price list."""
    q, s = np.asarray(q, float), np.asarray(s, float) / np.sum(s)
    n, a, v, F = raw["n"], raw["a"], raw["v"], raw["F"]
    blended = float(q @ s)
    E = n * (a * blended - v) - F
    sub = a * n * float(s[q < raw["c_star"]].sum())
    notes = []
    if blended * a < F / n + v:
        notes.append("Fails the sustainability test: the blended price does not cover cost per class.")
    return ScenarioResult(
        "Sliding-scale membership", E, E / raw["H"],
        _aff(ctx, [("Sustainer", q[0]), ("Community", q[1]), ("Supported", q[2])]),
        sub, (F / n + v) / blended,
        [("Tier prices", f"${q[0]:.0f} / ${q[1]:.0f} / ${q[2]:.0f}", "Assumed (user-entered)"),
         ("Tier shares", f"{s[0]:.0%} / {s[1]:.0%} / {s[2]:.0%}", share_source),
         ("Attendance per class unchanged", f"{a:.1f}", "Derived")] + _common(ctx), notes)


def community_sponsored(raw, ctx, k=1, G=150.0, token=0.0):
    """k classes a month are paid for by a sponsor at a flat fee G; attendees pay a token price."""
    n, a, v, F, p = raw["n"], raw["a"], raw["v"], raw["F"], raw["p"]
    k = min(k, n)
    E = (n - k) * (a * p - v) + k * (G + a * token - v) - F
    flat_fee = a * p - a * token  # fee that leaves earnings unchanged versus teaching a regular class
    sub = raw["S"] / n * (n - k) + a * k
    notes = [f"A sponsor fee of ${flat_fee:,.0f} per class leaves your earnings unchanged; anything above adds."]
    return ScenarioResult(
        "Community-sponsored classes", E, E / raw["H"],
        _aff(ctx, [("Regular seat (avg paid)", p), ("Sponsored seat", token)]),
        sub, (F / n + v) / p,
        [("Sponsored classes per month", k, "Assumed (user-entered)"),
         ("Sponsor fee per class", f"${G:,.0f}", "Assumed (user-entered)"),
         ("Token price for attendees", f"${token:,.0f}", "Assumed (user-entered)"),
         ("Attendance in sponsored classes", f"{a:.1f}", "Derived")] + _common(ctx), notes)


def _tri_mean_var(lo, mode, hi):
    mean = (lo + mode + hi) / 3
    var = (lo ** 2 + mode ** 2 + hi ** 2 - lo * mode - lo * hi - mode * hi) / 18
    return mean, var


def tri_cdf(x, lo, mode, hi):
    if x <= lo:
        return 0.0
    if x >= hi:
        return 1.0
    if x <= mode:
        return (x - lo) ** 2 / ((hi - lo) * (mode - lo)) if mode > lo else 0.0
    return 1 - (hi - x) ** 2 / ((hi - lo) * (hi - mode))


def pay_what_you_can(raw, ctx, m=1, lo=0.0, mode=8.0, hi=20.0):
    """m sessions a month where each attendee pays what they can; price ~ triangular(lo, mode, hi)."""
    n, a, v, F, p = raw["n"], raw["a"], raw["v"], raw["F"], raw["p"]
    m = min(m, n)
    mean, var = _tri_mean_var(lo, mode, hi)
    E = (n - m) * (a * p - v) + m * (a * mean - v) - F
    p_below = tri_cdf(raw["c_star"], lo, mode, hi)
    sub = raw["S"] / n * (n - m) + a * m * p_below
    sd_session = np.sqrt(a * var)
    return ScenarioResult(
        "Pay-what-you-can sessions", E, E / raw["H"],
        _aff(ctx, [("Regular seat (avg paid)", p), ("PWYC (expected)", mean)]),
        sub, (F / n + v) / mean,
        [("PWYC sessions per month", m, "Assumed (user-entered)"),
         ("PWYC price distribution", f"triangular(min ${lo:.0f}, mode ${mode:.0f}, max ${hi:.0f})", "Assumed (default)"),
         ("Attendance in PWYC sessions", f"{a:.1f}", "Derived")] + _common(ctx),
        [f"Revenue per PWYC session: about ${a * mean:,.0f}, typically within +/- ${sd_session:,.0f}."])


def intro_package(raw, ctx, q0=30.0, j=3, new_clients=4, r=0.25, followon=96.0, retention=3):
    """An intro offer (j classes for q0) converts at rate r into a monthly product kept for `retention` months.
    The brief states this as a 90-day value; it is converted to a steady-state monthly figure so it can be
    compared with the other strategies."""
    n, a, v, F, C = raw["n"], raw["a"], raw["v"], raw["F"], raw["C"]
    value_90 = q0 + r * followon * retention
    monthly_add = new_clients * value_90  # steady state: one cohort per month, each worth value_90 over its life
    E = raw["E"] + monthly_add
    per_class_intro = q0 / j
    intro_seats = new_clients * j
    sub = raw["S"] + (intro_seats if per_class_intro < raw["c_star"] else 0)
    notes = [f"Each new client is worth about ${value_90:,.0f} over 90 days."]
    spare = n * (C - a)
    if intro_seats + new_clients * r * 8 > spare:
        notes.append(f"Capacity check: your classes have about {spare:.0f} empty seats a month; "
                     "this offer may need more classes.")
    return ScenarioResult(
        "Discounted intro package", E, E / raw["H"],
        _aff(ctx, [("Intro (per class)", per_class_intro), ("Follow-on (per class, 8/mo)", followon / 8)]),
        sub, raw["a_star"] if "a_star" in raw else (F / n + v) / raw["p"],
        [("Intro offer", f"{j} classes for ${q0:.0f}", "Assumed (user-entered)"),
         ("New intro clients per month", new_clients, "Assumed (user-entered)"),
         ("Conversion to follow-on", f"{r:.0%}", "Assumed (default)"),
         ("Follow-on price per month", f"${followon:,.0f}", "Assumed (user-entered)"),
         ("Months retained", retention, "Assumed (default)"),
         ("Uses empty seats; no added classes or costs", "-", "Assumed (default)")] + _common(ctx), notes)


def survey_shares(survey):
    """Tier shares from the client survey (ignoring 'unsure'), with source tag and response count."""
    if survey is None or "likely_tier" not in survey.columns:
        return None
    t = survey["likely_tier"].astype(str).str.lower()
    t = t[t.isin(["sustainer", "community", "supported"])]
    if len(t) < 5:
        return None
    vc = t.value_counts(normalize=True)
    shares = tuple(float(vc.get(k, 0.0)) for k in ["sustainer", "community", "supported"])
    return shares, f"Assumed (survey, {len(t)} responses)", len(t)
