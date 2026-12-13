"""Class Affordability Index (brief Section 9.2)."""
import pandas as pd

DEFAULT_THRESHOLDS = (1.0, 2.5)  # percent of monthly median household income; Assumed
WEEKS_PER_MONTH = 4.33
HOURS_PER_YEAR = 2080
# Midpoints used when a survey reports an income band (Assumed)
INCOME_BAND_MIDPOINTS = {"under_25k": 20000, "25k_50k": 37500, "50k_75k": 62500,
                         "75k_100k": 87500, "over_100k": 125000}


def cai(price, annual_income, thresholds=DEFAULT_THRESHOLDS):
    """Cost of attending once a week, as % of monthly income, with a flag."""
    pct = WEEKS_PER_MONTH * price / (annual_income / 12) * 100
    if pct <= thresholds[0]:
        flag = "Accessible"
    elif pct <= thresholds[1]:
        flag = "Stretch"
    else:
        flag = "Out of reach"
    return pct, flag


def minutes_of_work(price, annual_income):
    """Minutes of work at the local median wage (income / 2,080 hours) to pay for one class."""
    return price / (annual_income / HOURS_PER_YEAR) * 60


def supported_anchor_price(poverty_guideline_3, thresholds=DEFAULT_THRESHOLDS):
    """Highest weekly-class price that keeps a household at 200% of the HHS guideline (size 3) Accessible."""
    income = 2 * poverty_guideline_3
    return thresholds[0] / 100 * (income / 12) / WEEKS_PER_MONTH


def cai_by_band(price, survey, thresholds=DEFAULT_THRESHOLDS):
    """Distribution of survey respondents across affordability flags at a given price."""
    if survey is None or "income_band" not in survey.columns:
        return pd.DataFrame()
    s = survey[survey["income_band"].isin(INCOME_BAND_MIDPOINTS)]
    rows = []
    for band, mid in INCOME_BAND_MIDPOINTS.items():
        k = int((s["income_band"] == band).sum())
        if k:
            pct, flag = cai(price, mid, thresholds)
            rows.append(dict(income_band=band, respondents=k, pct_of_income=pct, flag=flag))
    return pd.DataFrame(rows)
