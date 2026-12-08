"""Generate a realistic synthetic personal-auto insurance book.

Creates three CSVs in data/raw/:
  customers.csv   one row per customer
  policies.csv    one row per 12-month policy term (renewals are new terms)
  claims.csv      one row per claim

The book has the patterns a real one has, so the analysis has something to
find: young drivers and sports cars claim more often, some segments are priced
below their risk, price-comparison-site customers are less loyal, bodily injury
claims are rare but expensive, and a 2025 rate increase hit retention.

    python src/generate_data.py --customers 40000
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

AS_OF = date(2025, 12, 31)
START = date(2023, 1, 1)

STATES = {  # share of book, premium factor, severity factor
    "OH": (0.22, 0.95, 0.95),
    "IN": (0.10, 0.92, 0.90),
    "KY": (0.08, 1.00, 1.00),
    "MI": (0.10, 1.40, 1.45),
    "PA": (0.10, 1.05, 1.05),
    "IL": (0.10, 1.05, 1.05),
    "TX": (0.12, 1.10, 1.10),
    "FL": (0.10, 1.35, 2.0),  # priced below its loss cost on purpose
    "GA": (0.08, 1.10, 1.10),
}
AGE_BANDS = {  # share, premium factor, true frequency factor
    "16-24": (0.12, 1.65, 2.10),  # underpriced segment
    "25-34": (0.22, 1.15, 1.20),
    "35-49": (0.30, 1.00, 1.00),
    "50-64": (0.24, 0.92, 0.88),
    "65+": (0.12, 1.00, 1.10),
}
VEHICLES = {  # share, premium factor, frequency factor
    "sedan": (0.38, 1.00, 1.00),
    "suv": (0.34, 1.05, 0.98),
    "truck": (0.20, 1.02, 0.95),
    "sports": (0.08, 1.35, 1.55),
}
CHANNELS = {  # share, frequency factor (adverse selection), base renewal prob
    "direct_app": (0.45, 1.00, 0.80),
    "agent": (0.30, 0.92, 0.86),
    "comparison_site": (0.25, 1.18, 0.68),
}
COVERAGE_MIX = {
    "full": {"collision": 0.45, "comprehensive": 0.25, "property_damage": 0.18,
             "bodily_injury": 0.09, "pip": 0.03},
    "liability_only": {"property_damage": 0.62, "bodily_injury": 0.28, "pip": 0.10},
}
SEVERITY = {  # lognormal (mean of log, sigma) -> realistic heavy tails
    "collision": (8.40, 0.75),
    "comprehensive": (7.45, 0.85),
    "property_damage": (8.10, 0.80),
    "bodily_injury": (9.45, 1.10),
    "pip": (8.65, 0.90),
}
REPORT_LAG_MEAN_DAYS = {"collision": 3, "comprehensive": 5, "property_damage": 4,
                        "bodily_injury": 21, "pip": 9}

BASE_PREMIUM = 1050.0
BASE_FREQUENCY = 0.165  # claims per car-year for the base segment
RATE_INCREASE_2025 = 0.09


def pick(rng: np.random.Generator, table: dict, n: int) -> np.ndarray:
    keys = list(table)
    probs = np.array([table[k][0] for k in keys])
    return rng.choice(keys, size=n, p=probs / probs.sum())


def make_customers(n: int, rng: np.random.Generator) -> pd.DataFrame:
    days = (date(2025, 9, 30) - START).days
    first = [START + timedelta(days=int(d)) for d in rng.integers(0, days, n)]
    return pd.DataFrame({
        "customer_id": [f"C{i:06d}" for i in range(n)],
        "state": pick(rng, STATES, n),
        "driver_age_band": pick(rng, AGE_BANDS, n),
        "vehicle_type": pick(rng, VEHICLES, n),
        "channel": pick(rng, CHANNELS, n),
        "coverage": rng.choice(["full", "liability_only"], n, p=[0.68, 0.32]),
        "prior_claims": rng.choice([0, 1, 2], n, p=[0.78, 0.17, 0.05]),
        "first_effective_date": first,
    })


def simulate(customers: pd.DataFrame, rng: np.random.Generator):
    policies, claims = [], []
    claim_no = 0

    for c in customers.itertuples(index=False):
        st_prem, st_sev = STATES[c.state][1], STATES[c.state][2]
        age_prem, age_freq = AGE_BANDS[c.driver_age_band][1:]
        veh_prem, veh_freq = VEHICLES[c.vehicle_type][1:]
        ch_freq, renew_base = CHANNELS[c.channel][1:]
        cov_prem = 1.55 if c.coverage == "full" else 0.95
        cov_freq = 1.0 if c.coverage == "full" else 0.55
        prior_factor = [1.0, 1.28, 1.6][c.prior_claims]

        freq = BASE_FREQUENCY * age_freq * veh_freq * ch_freq * cov_freq * prior_factor
        premium_base = BASE_PREMIUM * st_prem * age_prem * veh_prem * cov_prem * (
            [1.0, 1.25, 1.5][c.prior_claims]
        )

        eff = c.first_effective_date
        term = 1
        while eff <= AS_OF:
            exp = eff + timedelta(days=365)
            rate_up = eff.year >= 2025
            premium = premium_base * (1 + RATE_INCREASE_2025 if rate_up else 1.0)
            premium *= rng.normal(1.0, 0.04)
            if term > 1:
                premium *= 0.97  # small loyalty discount

            cancelled = None
            if rng.random() < 0.055:  # mid-term cancellation
                cancelled = eff + timedelta(days=int(rng.integers(20, 340)))
            end = min(exp, cancelled or exp, AS_OF + timedelta(days=1))
            exposure_years = max((end - eff).days, 0) / 365

            policy_id = f"P{c.customer_id[1:]}-{term:02d}"
            n_claims = rng.poisson(freq * exposure_years)
            had_claim = n_claims > 0
            for _ in range(n_claims):
                claim_no += 1
                claims.append(make_claim(claim_no, policy_id, c.coverage, eff, end, st_sev, rng))

            policies.append({
                "policy_id": policy_id,
                "customer_id": c.customer_id,
                "term_number": term,
                "effective_date": eff,
                "expiration_date": exp,
                "cancellation_date": cancelled if cancelled and cancelled <= AS_OF else None,
                "written_premium": round(premium, 2),
            })

            if cancelled or exp > AS_OF:
                break
            renew_p = renew_base - (0.09 if had_claim else 0) - (0.07 if exp.year >= 2025 else 0)
            renew_p += 0.03 * min(term - 1, 2)  # loyalty grows with tenure
            if rng.random() > renew_p:
                break
            eff, term = exp, term + 1

    return pd.DataFrame(policies), pd.DataFrame(claims)


def make_claim(n, policy_id, coverage, start, end, sev_factor, rng):
    mix = COVERAGE_MIX[coverage]
    ctype = rng.choice(list(mix), p=list(mix.values()))
    loss_date = start + timedelta(days=int(rng.integers(0, max((end - start).days, 1))))
    lag = int(rng.exponential(REPORT_LAG_MEAN_DAYS[ctype]))
    reported = loss_date + timedelta(days=lag)
    if reported > AS_OF:  # incurred but not yet reported -> not in the data
        reported = None

    mu, sigma = SEVERITY[ctype]
    # Injury claims follow local medical and legal costs fully; vehicle claims less so.
    state_adj = sev_factor if ctype in ("bodily_injury", "pip") else sev_factor**0.5
    ultimate = float(rng.lognormal(mu, sigma)) * state_adj
    age_days = (AS_OF - loss_date).days
    settle_days = rng.exponential(120 if ctype == "bodily_injury" else 35)

    if rng.random() < 0.11:
        status, paid, reserve = "closed_no_pay", 0.0, 0.0
    elif settle_days < age_days:
        status, paid, reserve = "closed", ultimate, 0.0
    else:
        frac = min(age_days / max(settle_days, 1), 0.9)
        status, paid = "open", ultimate * frac
        reserve = ultimate * (1 - frac) * rng.normal(1.0, 0.15)

    return {
        "claim_id": f"CL{n:07d}",
        "policy_id": policy_id,
        "coverage_type": ctype,
        "loss_date": loss_date,
        "reported_date": reported,
        "status": status,
        "paid_amount": round(paid, 2),
        "case_reserve": round(max(reserve, 0.0), 2),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--customers", type=int, default=40_000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default="data/raw")
    args = ap.parse_args()

    rng = np.random.default_rng(args.seed)
    customers = make_customers(args.customers, rng)
    policies, claims = simulate(customers, rng)
    claims = claims[claims["reported_date"].notna()]  # IBNR isn't visible yet

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    customers.to_csv(out / "customers.csv", index=False)
    policies.to_csv(out / "policies.csv", index=False)
    claims.to_csv(out / "claims.csv", index=False)
    print(f"customers={len(customers):,} policy_terms={len(policies):,} claims={len(claims):,}")


if __name__ == "__main__":
    main()
