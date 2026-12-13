"""Equity and Sustainability Simulator: Monte Carlo bands and two optimizer solves (brief 9.5, 9.6)."""
import itertools
import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq, linprog

from .strategies import tri_cdf

WEEKS_PER_MONTH = 4.33


@dataclass
class Scenario:
    q: tuple = (25.0, 18.0, 10.0)      # Sustainer, Community, Supported prices
    s: tuple = (0.2, 0.5, 0.3)         # tier shares
    classes_per_week: float = 6
    k: int = 1                         # sponsored classes per month
    G: float = 150.0                   # sponsor fee per class
    m: int = 1                         # pay-what-you-can sessions per month
    pwyc: tuple = (0.0, 8.0, 20.0)     # triangular min, mode, max
    conc: float = 20.0                 # Dirichlet concentration for tier-mix uncertainty
    share_source: str = "Assumed (default)"

    @property
    def n_total(self):
        return self.classes_per_week * WEEKS_PER_MONTH

    def shares(self):
        s = np.asarray(self.s, float)
        return s / s.sum()


def tri_mode(lo, mean, hi):
    """A triangular distribution is set by its MODE, not its mean. mean = (lo + mode + hi) / 3,
    so mode = 3 * mean - lo - hi, clipped into [lo, hi]. (Fix to brief 9.6, documented in METHODOLOGY.md.)"""
    return float(np.clip(3 * mean - lo - hi, lo, hi))


def expected_earnings(raw, sc, q3=None):
    q = np.array(sc.q, float)
    if q3 is not None:
        q[2] = q3
    regular = max(sc.n_total - sc.k - sc.m, 0)
    pwyc_mean = sum(sc.pwyc) / 3
    a, v = raw["a"], raw["v"]
    return regular * (a * float(q @ sc.shares()) - v) + sc.k * (sc.G - v) + sc.m * (a * pwyc_mean - v) - raw["F"]


def expected_subsidized(raw, sc):
    q = np.array(sc.q, float)
    regular = max(sc.n_total - sc.k - sc.m, 0)
    a = raw["a"]
    return (regular * a * float(sc.shares()[q < raw["c_star"]].sum()) + sc.k * a
            + sc.m * a * tri_cdf(raw["c_star"], *sc.pwyc))


def simulate(raw, sc, draws=2000, seed=1):
    """Attendance per class ~ triangular(observed min, implied mode, observed max);
    tier mix ~ Dirichlet(conc * shares); PWYC price per seat ~ triangular(sc.pwyc)."""
    rng = np.random.default_rng(seed)
    lo, hi, mean = raw["att_lo"], raw["att_hi"], raw["a"]
    mode = tri_mode(lo, mean, hi)
    regular = max(sc.n_total - sc.k - sc.m, 0)
    n_reg_draw = max(math.ceil(regular), 1)

    att_reg = rng.triangular(lo, mode, hi, size=(draws, n_reg_draw)).mean(1) * regular
    att_k = rng.triangular(lo, mode, hi, size=(draws, max(sc.k, 1))).sum(1) * (sc.k > 0)
    att_m = rng.triangular(lo, mode, hi, size=(draws, max(sc.m, 1))).sum(1) * (sc.m > 0)
    shares = rng.dirichlet(np.maximum(sc.shares() * sc.conc, 1e-3), size=draws)
    blended = shares @ np.asarray(sc.q, float)
    pw_lo, pw_mode, pw_hi = sc.pwyc
    n_pw_seats = max(int(round(mean * max(sc.m, 1))), 1)
    pwyc_price = rng.triangular(pw_lo, pw_mode, pw_hi, size=(draws, n_pw_seats)).mean(1) if pw_hi > pw_lo \
        else np.full(draws, pw_lo)

    revenue = att_reg * blended + sc.k * sc.G + att_m * pwyc_price
    earn = revenue - (regular + sc.k + sc.m) * raw["v"] - raw["F"]
    below = np.asarray(sc.q, float) < raw["c_star"]
    seats = att_reg * shares[:, below].sum(1) + att_k + att_m * tri_cdf(raw["c_star"], *sc.pwyc)
    return dict(p10=float(np.percentile(earn, 10)), p50=float(np.percentile(earn, 50)),
                p90=float(np.percentile(earn, 90)), prob_floor=float((earn >= raw["T"]).mean()),
                seats_p10=float(np.percentile(seats, 10)), seats_p50=float(np.percentile(seats, 50)),
                seats_p90=float(np.percentile(seats, 90)), earn=earn, mode=mode)


def lowest_supported_price(raw, sc):
    """Smallest Supported price with expected earnings >= floor, holding everything else fixed."""
    T = raw["T"]
    if sc.shares()[2] <= 0:
        return None, "Nobody is assumed to choose the Supported tier, so its price does not change your earnings."
    f = lambda q3: expected_earnings(raw, sc, q3) - T
    top = sc.q[1]
    if f(0) >= 0:
        return 0.0, (f"Any Supported price works. Even at $0 you stay above your floor by ${f(0):,.0f} a month.")
    if f(top) < 0:
        short = -f(top)
        return None, (f"No Supported price gets you to your floor, even one equal to the Community price "
                      f"(${top:.0f}). You would still be ${short:,.0f} a month short. To close that gap, your "
                      f"floor would need to fall by ${short:,.0f}, or your costs by the same amount, or "
                      f"attendance would need to rise.")
    q3 = brentq(f, 0, top)
    return q3, f"The lowest Supported price that keeps you at your floor is ${q3:.2f} per class."


def max_subsidized_seats(raw, sc, kmax=None, mmax=None):
    """Maximize subsidized seats per month subject to: expected earnings >= floor, seats <= capacity,
    seats at each tier <= estimated demand, sponsored/PWYC counts <= your stated limits.
    Sponsored classes k and PWYC sessions m are searched over whole numbers; tier seats by linear programming."""
    kmax = raw["kmax"] if kmax is None else kmax
    mmax = raw["mmax"] if mmax is None else mmax
    a, C, v, F, T = raw["a"], raw["C"], raw["v"], raw["F"], raw["T"]
    n = sc.n_total
    q = np.asarray(sc.q, float)
    d = sc.shares() * a * n                           # seat demand per tier per month
    sub = (q < raw["c_star"]).astype(float)           # which tiers count as subsidized
    pw_mean = sum(sc.pwyc) / 3
    p_below = tri_cdf(raw["c_star"], *sc.pwyc)
    best, best_rev = None, -np.inf
    for k, m in itertools.product(range(int(kmax) + 1), range(int(mmax) + 1)):
        if k + m > n:
            continue
        need = T + F + n * v - k * sc.G - m * a * pw_mean   # revenue the tiers must bring in
        cap = (n - k - m) * C
        bounds = [(0, di) for di in d]
        # most revenue achievable with this k, m (for the "why not" message)
        rmax = linprog(-q, A_ub=[[1, 1, 1]], b_ub=[cap], bounds=bounds, method="highs")
        if rmax.success:
            best_rev = max(best_rev, -rmax.fun + k * sc.G + m * a * pw_mean)
        res = linprog(-sub, A_ub=[[1, 1, 1], list(-q)], b_ub=[cap, -need], bounds=bounds, method="highs")
        if res.success:
            seats = float(sub @ res.x) + k * a + m * a * p_below
            if best is None or seats > best["seats"]:
                best = dict(seats=seats, x=res.x, k=k, m=m,
                            earnings=float(q @ res.x) + k * sc.G + m * a * pw_mean - n * v - F)
    if best is None:
        short = T - (best_rev - n * v - F)
        return None, (f"At your current costs and these prices, no mix reaches your floor. The floor would need "
                      f"to fall by ${short:,.0f} a month, or your costs by ${short:,.0f}.")
    x = best["x"]
    msg = (f"Up to {best['seats']:.0f} subsidized seats a month while staying at your floor: "
           f"{x[2]:.0f} Supported seats, {best['k']} sponsored class(es), {best['m']} pay-what-you-can "
           f"session(s), with {x[0]:.0f} Sustainer and {x[1]:.0f} Community seats paying for it. "
           f"Expected earnings: ${best['earnings']:,.0f} a month.")
    return best, msg
