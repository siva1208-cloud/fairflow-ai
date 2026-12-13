"""Data contract, validation and baseline unit economics (brief Sections 3.2, 9.1, 9.4)."""
from dataclasses import dataclass

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Source tags (Section 9.4): a computed value takes the weakest tag of its inputs
# ---------------------------------------------------------------------------
TAG_RANK = {"Observed": 0, "Derived": 1, "Assumed": 2}


def weakest(*tags):
    return max(tags, key=lambda t: TAG_RANK[t])


@dataclass
class Metric:
    key: str
    label: str
    value: float
    unit: str
    tag: str
    help: str = ""


# ---------------------------------------------------------------------------
# Data contract (Appendix A). Column names are frozen.
# ---------------------------------------------------------------------------
COLUMNS = {
    "expenses": ["month", "category", "description", "amount_usd", "cost_type", "notes"],
    "classes": ["class_id", "date", "start_time", "duration_min", "format", "location", "delivery",
                "capacity", "attended", "no_shows", "space_cost_usd"],
    "registrations": ["class_id", "client_code", "price_tier", "price_paid_usd", "first_visit"],
    "prices": ["product", "price_usd", "classes_included", "valid_days", "tier_label", "active"],
    "instructor_profile": ["zip", "target_monthly_takehome_usd", "prep_hours_per_class",
                           "travel_hours_per_week", "admin_hours_per_week", "months_teaching",
                           "max_sponsored_classes_per_month", "max_pwyc_sessions_per_month"],
    "client_survey": ["response_id", "zip", "household_size", "income_band", "classes_per_month_now",
                      "max_comfortable_price_per_class_usd", "would_use_sliding_scale", "likely_tier",
                      "interest_in_sponsoring", "biggest_barrier", "preferred_language", "comments"],
}
REQUIRED_FILES = ["expenses", "classes", "registrations", "instructor_profile"]
OPTIONAL_FILES = ["prices", "client_survey"]
MUST_HAVE = {
    "expenses": ["month", "amount_usd", "cost_type"],
    "classes": ["class_id", "date", "duration_min", "capacity", "attended", "space_cost_usd"],
    "registrations": ["class_id", "price_tier", "price_paid_usd"],
    "instructor_profile": ["zip", "target_monthly_takehome_usd", "prep_hours_per_class",
                           "travel_hours_per_week", "admin_hours_per_week"],
    "prices": ["product", "price_usd"],
    "client_survey": ["likely_tier"],
}
NUMERIC = {
    "expenses": ["amount_usd"],
    "classes": ["duration_min", "capacity", "attended", "no_shows", "space_cost_usd"],
    "registrations": ["price_paid_usd"],
    "instructor_profile": ["target_monthly_takehome_usd", "prep_hours_per_class", "travel_hours_per_week",
                           "admin_hours_per_week", "months_teaching", "max_sponsored_classes_per_month",
                           "max_pwyc_sessions_per_month"],
    "prices": ["price_usd", "classes_included", "valid_days"],
    "client_survey": ["household_size", "classes_per_month_now", "max_comfortable_price_per_class_usd"],
}


def read_upload(uploaded):
    """Read a Streamlit UploadedFile (CSV or XLSX) into a DataFrame."""
    if uploaded.name.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(uploaded)
    return pd.read_csv(uploaded)


# ---------------------------------------------------------------------------
# Synthetic demo instructor "Maya"
# ---------------------------------------------------------------------------
def make_demo(seed=7):
    """Six months of data for a fictional Chicago teacher who runs six classes a week in two rented rooms."""
    rng = np.random.default_rng(seed)
    schedule = {  # weekday -> format, location, capacity, space cost per class, base attendance
        0: ("vinyasa", "Pilsen community room", 18, 70, 10),
        1: ("yin", "Bridgeport studio", 14, 55, 7),
        2: ("vinyasa", "Pilsen community room", 18, 70, 9),
        3: ("mat_pilates", "Bridgeport studio", 14, 55, 8),
        5: ("hatha", "Pilsen community room", 18, 70, 11),
        6: ("restorative", "Bridgeport studio", 14, 55, 6),
    }
    tiers = [  # tier, price paid per class, share of attendees
        ("drop_in", 22.0, 0.30), ("pack", 17.0, 0.30), ("membership", 12.0, 0.20),
        ("sliding_sustainer", 25.0, 0.04), ("sliding_community", 18.0, 0.08),
        ("sliding_supported", 8.0, 0.08),
    ]
    cancelled = {"2025-11-27", "2026-02-15"}  # Thanksgiving and a snow day
    classes, regs, cid = [], [], 0
    for d in pd.date_range("2025-10-01", "2026-03-31"):
        if d.weekday() not in schedule or d.date().isoformat() in cancelled:
            continue
        fmt, loc, cap, cost, base = schedule[d.weekday()]
        factor = 0.75 if d.month == 1 else 1.0  # slow January
        att = int(np.clip(round(rng.normal(base * factor, 2.5)), 2, cap))
        cid += 1
        class_id = f"C{cid:04d}"
        classes.append(dict(class_id=class_id, date=d.date().isoformat(),
                            start_time="09:00" if d.weekday() >= 5 else "18:30",
                            duration_min=60, format=fmt, location=loc, delivery="in_person",
                            capacity=cap, attended=att, no_shows=int(rng.integers(0, 3)),
                            space_cost_usd=cost))
        clients = rng.choice(90, size=att, replace=False)
        picks = rng.choice(len(tiers), size=att, p=[t[2] for t in tiers])
        for cl, i in zip(clients, picks):
            regs.append(dict(class_id=class_id, client_code=f"M{cl + 1:03d}", price_tier=tiers[i][0],
                             price_paid_usd=tiers[i][1]))
    regs = pd.DataFrame(regs)
    regs["first_visit"] = np.where(regs.duplicated("client_code"), "N", "Y")
    classes = pd.DataFrame(classes)

    fixed = [("insurance", "liability insurance", 30), ("software", "booking app", 45),
             ("marketing", "flyers and ads", 40), ("music_licensing", "music license", 15),
             ("continuing_education", "workshops (monthly avg)", 50)]
    expenses = []
    for m in sorted(classes["date"].str[:7].unique()):
        for cat, desc, amt in fixed:
            expenses.append(dict(month=m, category=cat, description=desc, amount_usd=amt,
                                 cost_type="fixed", notes=""))
        n_m = int((classes["date"].str[:7] == m).sum())
        expenses.append(dict(month=m, category="transportation", description="transit to studios",
                             amount_usd=8 * n_m, cost_type="per_class", notes="$8 per class"))
    prices = pd.DataFrame([
        dict(product="Drop-in", price_usd=22, classes_included=1, valid_days=1, tier_label="drop_in", active="Y"),
        dict(product="10-class pack", price_usd=170, classes_included=10, valid_days=120, tier_label="pack", active="Y"),
        dict(product="Monthly membership", price_usd=96, classes_included=8, valid_days=30, tier_label="membership", active="Y"),
        dict(product="Sliding scale - Sustainer", price_usd=25, classes_included=1, valid_days=1, tier_label="sliding_sustainer", active="Y"),
        dict(product="Sliding scale - Community", price_usd=18, classes_included=1, valid_days=1, tier_label="sliding_community", active="Y"),
        dict(product="Sliding scale - Supported", price_usd=8, classes_included=1, valid_days=1, tier_label="sliding_supported", active="Y"),
    ])
    profile = pd.DataFrame([dict(zip="60608", target_monthly_takehome_usd=2500, prep_hours_per_class=1.0,
                                 travel_hours_per_week=6, admin_hours_per_week=6, months_teaching=24,
                                 max_sponsored_classes_per_month=2, max_pwyc_sessions_per_month=2)])
    bands = ["under_25k", "25k_50k", "50k_75k", "75k_100k", "over_100k", "prefer_not"]
    band_price = {"under_25k": 9, "25k_50k": 13, "50k_75k": 18, "75k_100k": 22, "over_100k": 28, "prefer_not": 16}
    survey = []
    for i in range(42):
        band = rng.choice(bands, p=[0.15, 0.30, 0.22, 0.13, 0.10, 0.10])
        tier = rng.choice(["sustainer", "community", "supported", "unsure"], p=[0.15, 0.45, 0.25, 0.15])
        survey.append(dict(response_id=f"R{i + 1:03d}", zip=rng.choice(["60608", "60616", "60623", "60609"]),
                           household_size=int(rng.integers(1, 5)), income_band=band,
                           classes_per_month_now=int(rng.integers(1, 9)),
                           max_comfortable_price_per_class_usd=float(max(5, round(rng.normal(band_price[band], 3)))),
                           would_use_sliding_scale=rng.choice(["Y", "N", "unsure"], p=[0.55, 0.25, 0.20]),
                           likely_tier=tier, interest_in_sponsoring=rng.choice(["Y", "N"], p=[0.2, 0.8]),
                           biggest_barrier=rng.choice(["price", "schedule", "location", "childcare", "language"],
                                                      p=[0.40, 0.30, 0.10, 0.12, 0.08]),
                           preferred_language=rng.choice(["English", "Spanish"], p=[0.6, 0.4]), comments=""))
    return dict(expenses=pd.DataFrame(expenses), classes=classes, registrations=regs, prices=prices,
                instructor_profile=profile, client_survey=pd.DataFrame(survey))


# ---------------------------------------------------------------------------
# Validation: plain-English messages, never stack traces
# ---------------------------------------------------------------------------
def validate(data):
    """Return (clean_data, problems, warnings). Problems block the analysis; warnings do not."""
    problems, warnings, clean = [], [], {}
    for f in REQUIRED_FILES:
        if data.get(f) is None:
            problems.append(f"Please add your {f} file. The baseline needs it.")
    for f, df in data.items():
        if df is None:
            continue
        df = df.copy()
        df.columns = [str(c).strip().lower() for c in df.columns]
        missing = [c for c in MUST_HAVE[f] if c not in df.columns]
        if missing:
            problems.append(f"Your {f} file is missing these columns: {', '.join(missing)}. "
                            "Download the templates to see the exact column names.")
            continue
        for col in NUMERIC[f]:
            if col in df.columns:
                had = df[col].notna().sum()
                df[col] = pd.to_numeric(df[col], errors="coerce")
                bad = int(had - df[col].notna().sum())
                if bad:
                    problems.append(f"In your {f} file, {bad} value(s) in '{col}' are not plain numbers. "
                                    "Write 20, not $20 or twenty.")
        clean[f] = df
    if problems:
        return clean, problems, warnings

    c = clean["classes"]
    dates = pd.to_datetime(c["date"], errors="coerce")
    if dates.isna().any():
        problems.append(f"{int(dates.isna().sum())} class date(s) could not be read. "
                        "Please write dates as YYYY-MM-DD, for example 2026-03-04.")
    c["date"] = dates
    if c["attended"].isna().any() or c["capacity"].isna().any():
        problems.append("Some classes are missing the number attended or the room capacity.")
    over = int((c["attended"] > c["capacity"]).sum())
    if over:
        problems.append(f"{over} class(es) list more people attending than the room holds. Please check those rows.")
    if (c["space_cost_usd"] < 0).any() or (clean["expenses"]["amount_usd"] < 0).any():
        problems.append("Some costs are negative. Costs should be zero or more.")
    if (clean["registrations"]["price_paid_usd"] < 0).any():
        problems.append("Some prices paid are negative. Prices should be zero or more.")
    bad_type = set(clean["expenses"]["cost_type"].astype(str).str.strip()) - {"fixed", "per_class", "per_attendee"}
    if bad_type:
        problems.append(f"In your expenses file, cost_type must be fixed, per_class, or per_attendee "
                        f"(found: {', '.join(sorted(bad_type))}).")
    prof = clean["instructor_profile"]
    if len(prof) == 0:
        problems.append("Your instructor_profile file is empty. It needs one row.")
    elif len(prof) > 1:
        warnings.append("Your instructor_profile file has more than one row. FairFlow uses the first one.")
    if len(prof) and not (prof["target_monthly_takehome_usd"].iloc[0] > 0):
        problems.append("Please enter a target monthly take-home above zero in your instructor profile.")
    if problems:
        return clean, problems, warnings

    clean["instructor_profile"] = prof.iloc[[0]].reset_index(drop=True)
    clean["instructor_profile"]["zip"] = clean["instructor_profile"]["zip"].astype(str).str.split(".").str[0].str.zfill(5)
    if "client_survey" in clean and "zip" in clean["client_survey"].columns:
        z = clean["client_survey"]["zip"]
        clean["client_survey"]["zip"] = z.where(z.isna(), z.astype(str).str.split(".").str[0].str.zfill(5))
    orphan = int((~clean["registrations"]["class_id"].isin(c["class_id"])).sum())
    if orphan:
        warnings.append(f"{orphan} registration(s) point to classes that are not in your classes file. "
                        "They still count toward revenue.")
    regs_n, att_n = len(clean["registrations"]), c["attended"].sum()
    if att_n and abs(regs_n - att_n) / att_n > 0.05:
        warnings.append(f"Your registrations file has {regs_n} rows but your classes file counts {int(att_n)} "
                        "attendees. Average price per seat uses the registrations.")
    span_days = (c["date"].max() - c["date"].min()).days + 1
    if span_days < 56:
        warnings.append("You uploaded less than 8 weeks of classes, so every forecast is Low confidence.")
    return clean, problems, warnings


# ---------------------------------------------------------------------------
# Baseline metrics (Section 9.1)
# ---------------------------------------------------------------------------
def baseline(clean):
    """Return (list[Metric], raw dict of model inputs for the strategy and simulator layers)."""
    c = clean["classes"].copy()
    r = clean["registrations"]
    e = clean["expenses"].copy()
    prof = clean["instructor_profile"].iloc[0]
    c["month"] = c["date"].dt.to_period("M").astype(str)
    months = c["month"].nunique()
    exp_months = max(e["month"].astype(str).nunique(), 1)
    ctype = e["cost_type"].astype(str).str.strip()

    n = len(c) / months
    F = e.loc[ctype == "fixed", "amount_usd"].sum() / exp_months
    per_class_other = (e.loc[ctype == "per_class", "amount_usd"].sum()
                       + e.loc[ctype == "per_attendee", "amount_usd"].sum()) / exp_months / n
    v = c["space_cost_usd"].mean() + per_class_other
    a = c["attended"].mean()
    C = c["capacity"].mean()
    R_total = r["price_paid_usd"].sum()
    R = R_total / months
    p = R_total / len(r) if len(r) else 0.0
    contrib = a * p - v
    E = n * contrib - F
    T = float(prof["target_monthly_takehome_usd"])
    dur = c["duration_min"].mean() / 60
    H = n * (dur + float(prof["prep_hours_per_class"])) + 4.33 * (
        float(prof["travel_hours_per_week"]) + float(prof["admin_hours_per_week"]))
    c_star = (F / n + v) / a if a else np.nan
    below = r[r["price_paid_usd"] < c_star]
    above = r[r["price_paid_usd"] >= c_star]
    gap = (c_star - below["price_paid_usd"]).sum()
    surplus = (above["price_paid_usd"] - c_star).sum()
    span_days = (c["date"].max() - c["date"].min()).days + 1

    # per-format economics, used by the recommendations
    rev_by_class = r.groupby("class_id")["price_paid_usd"].sum()
    c["revenue"] = c["class_id"].map(rev_by_class).fillna(0)
    by_fmt = c.groupby("format").agg(classes=("class_id", "count"), attended=("attended", "mean"),
                                     capacity=("capacity", "mean"), revenue=("revenue", "mean"),
                                     space=("space_cost_usd", "mean"))
    by_fmt["contribution"] = by_fmt["revenue"] - by_fmt["space"] - per_class_other
    by_fmt["classes_per_month"] = by_fmt["classes"] / months

    tier_share = r["price_tier"].value_counts(normalize=True).to_dict()

    D, A = "Derived", "Assumed"
    metrics = [
        Metric("F", "Fixed monthly cost", F, "$/mo", D, "Expenses tagged fixed, averaged over the months observed."),
        Metric("v", "Variable cost per class", v, "$", D, "Room cost per class plus per-class and per-attendee expenses."),
        Metric("n", "Classes per month", n, "", D, "Classes taught, averaged over the months observed."),
        Metric("a", "Average attendance", a, "people", D),
        Metric("u", "Utilization", a / C if C else np.nan, "%", D, "Average attendance divided by room capacity."),
        Metric("p", "Avg price paid per seat", p, "$", D, "Revenue divided by seats sold."),
        Metric("R", "Monthly revenue", R, "$/mo", D),
        Metric("contrib", "Contribution per class", contrib, "$", D, "What one class adds after its own costs."),
        Metric("E", "Monthly net earnings", E, "$/mo", D, "Take-home before tax."),
        Metric("H", "Total monthly hours", H, "h", A, "Teaching plus prep, travel and admin from your profile (self-reported)."),
        Metric("hourly", "Effective hourly earnings", E / H if H else np.nan, "$/h", weakest(D, A),
               "Net earnings divided by every hour you work, not just teaching hours."),
        Metric("a_star", "Break-even attendance per class", (F / n + v) / p if p else np.nan, "people", D),
        Metric("n_star", "Break-even classes per month", F / contrib if contrib > 0 else np.inf, "", D),
        Metric("c_star", "Cost-covering price per seat", c_star, "$", D,
               "The price per seat that exactly covers your costs at your current attendance."),
        Metric("S", "Subsidized seats per month", len(below) / months, "seats", D, "Seats sold below the cost-covering price."),
        Metric("xsub", "Cross-subsidy ratio", surplus / gap if gap > 0 else np.nan, "x", D,
               "Surplus from full-price seats divided by the shortfall on subsidized seats."),
        Metric("gap", "Earnings gap to your floor", T - E, "$/mo", weakest(D, A),
               "Your target take-home minus what you earn now. Negative means you are above your floor."),
    ]
    raw = dict(F=F, v=v, n=n, a=a, C=C, p=p, R=R, E=E, H=H, T=T, c_star=c_star, contrib=contrib,
               S=len(below) / months, dur=dur, months=months, weeks=span_days / 7,
               low_confidence=span_days < 56, zip=str(prof["zip"]),
               att_lo=float(c["attended"].min()), att_hi=float(c["attended"].max()),
               kmax=int(prof.get("max_sponsored_classes_per_month", 2) or 0),
               mmax=int(prof.get("max_pwyc_sessions_per_month", 2) or 0),
               by_format=by_fmt, tier_share=tier_share, per_class_other=per_class_other,
               space=c["space_cost_usd"].mean())
    return metrics, raw


def metric_dict(metrics):
    return {m.key: m for m in metrics}
