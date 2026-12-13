"""Rules-based recommendations (brief Week 6, step 1). Each rule cites the numbers it rests on."""
from .affordability import cai, supported_anchor_price


def recommendations(metrics, raw, ref, sim=None, max_items=5):
    """metrics: dict key -> Metric. ref: dict with living_wage, income, poverty_3, thresholds."""
    m = {k: v.value for k, v in metrics.items()}
    out = []

    def add(title, text, cites):
        out.append(dict(title=title, text=text, cites=cites))

    if raw.get("low_confidence"):
        add("Collect more data before acting",
            f"You uploaded about {raw['weeks']:.0f} weeks of classes. Forecasts below 8 weeks are Low confidence.",
            ["Weeks of data (Observed)"])

    if m["hourly"] < ref["living_wage"]:
        add("Your teaching pays below a living wage",
            f"Once prep, travel and admin are counted you earn ${m['hourly']:.2f} an hour, against a local "
            f"living wage of ${ref['living_wage']:.2f}. Treat this gap as the first problem to solve.",
            ["Effective hourly earnings (Assumed: hours are self-reported)", "Living wage (Assumed)"])

    by_fmt = raw["by_format"]
    worst = by_fmt["contribution"].idxmin()
    if by_fmt.loc[worst, "contribution"] < 0:
        add(f"Rethink your {worst.replace('_', ' ')} class",
            f"It loses ${-by_fmt.loc[worst, 'contribution']:.0f} each time you teach it "
            f"({by_fmt.loc[worst, 'attended']:.1f} people on average against "
            f"${by_fmt.loc[worst, 'space']:.0f} room cost). Move it, renegotiate the room, or merge it.",
            ["Contribution by format (Derived)"])

    _, drop_flag = cai(m["p"], ref["income"], ref["thresholds"])
    if m["u"] < 0.60:
        extra = max(m["gap"], 0) / raw["n"] / m["p"] if m["p"] else 0
        if drop_flag != "Accessible":
            add("Model a Supported tier before adding classes",
                f"Your rooms are {m['u']:.0%} full, and your average price of ${m['p']:.2f} is "
                f"'{drop_flag}' for a household on the median income in your ZIP. Empty seats cost you "
                "nothing to fill, so a lower tier for price-sensitive clients may raise earnings.",
                ["Utilization (Derived)", "Class Affordability Index (Assumed thresholds)"])
        else:
            add("Fill the classes you already teach",
                f"Your rooms are {m['u']:.0%} full. Each extra person adds about ${m['p']:.2f}."
                + (f" About {extra:.1f} more people per class would close your gap to the floor." if extra else ""),
                ["Utilization (Derived)", "Avg price paid per seat (Derived)"])

    space_share = raw["space"] / (raw["a"] * m["p"]) if m["p"] else 0
    if space_share > 0.40:
        add("Negotiate your room costs",
            f"Room rental takes {space_share:.0%} of what each class brings in. Ask for a revenue share or a "
            "lower rate on your least-attended slots.", ["Variable cost per class (Derived)"])

    if m["S"] > 0 and m["xsub"] == m["xsub"] and m["xsub"] < 1:
        add("Your discounts are not yet paid for",
            f"Full-price seats cover only {m['xsub']:.0%} of the shortfall on your {m['S']:.0f} subsidized "
            "seats a month. Add a Sustainer tier or a sponsor before adding more discounts.",
            ["Cross-subsidy ratio (Derived)"])

    if m["gap"] > 0 and raw["kmax"] > 0:
        add("Ask a local organization to sponsor a class",
            f"A sponsor paying ${raw['a'] * m['p']:,.0f} per class keeps your earnings where they are; "
            f"anything above that closes part of your ${m['gap']:,.0f} monthly gap while making those seats free.",
            ["Avg price paid per seat (Derived)", "Sponsored classes limit (Assumed)"])

    anchor = supported_anchor_price(ref["poverty_3"], ref["thresholds"])
    add("Size your Supported tier at about ${:.0f}".format(anchor),
        f"At ${anchor:.2f} a class, weekly attendance stays 'Accessible' for a household of three at 200% of "
        "the federal poverty guideline. This is a starting proposal, not a rule.",
        ["HHS poverty guideline (Assumed, user-entered)", "Affordability thresholds (Assumed)"])

    if sim is not None:
        add("Read the band, not just the middle",
            f"Under your chosen plan, earnings land between ${sim['p10']:,.0f} and ${sim['p90']:,.0f} in 8 out of 10 "
            f"months, and you reach your floor {sim['prob_floor']:.0%} of the time.",
            ["Simulator P10 / P90 (Assumed inputs)"])
    return out[:max_items]
