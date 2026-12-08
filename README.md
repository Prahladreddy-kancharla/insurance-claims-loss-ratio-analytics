# Auto Insurance Claims & Loss Ratio Analysis

A loss ratio review of a personal auto insurance book: which segments are
profitable, which are priced below their risk, what drives claim costs, and
why customers leave. Built with SQL (DuckDB), Python and a Streamlit dashboard.

The data is a synthetic book of **40,000 customers, 67,671 policy terms and
9,752 claims** across 2023–2025, generated with the patterns a real book has
(see [Data](#data)).

## Key findings

**1. The book runs at a 66.4% loss ratio, but three segments are well above it.**

| Segment | Loss ratio | vs book | Why | Indicated rate change |
|---|---|---|---|---|
| Florida | 86.8% | +20.4 pts | Average claim $12.8k vs $7.9k book-wide: injury claims cost far more | +31% |
| Price-comparison-site customers | 82.5% | +16.1 pts | Claim 23% more often than app customers at the same price | +24% |
| Sports cars | 78.9% | +12.5 pts | 27.6 claims per 100 car-years vs 17.8 for sedans | +19% |
| Drivers aged 16–24 | 74.0% | +7.6 pts | Claim twice as often as 35–49s; current rating factor doesn't fully cover it | +12% |

Profitable segments that could absorb a smaller increase or a discount:
drivers 50–64 (58.7%), Michigan (58.4%), trucks (60.6%) and agent-sold
policies (62.9%).

**2. Bodily injury claims are 12% of claims but 41% of losses.** The average
paid injury claim is $26k (median $14k, 95th percentile $90k), against $6.4k for
collision. The largest 1% of claims (over $72k) make up 16% of all losses, and
91% of them are injury claims. The largest 10% make up 48%.

**3. Liability-only policies lose money (81.1%).** They have fewer claims, but
the claims they do have are mostly injury and property damage, which are the
expensive ones.

**4. Retention fell 3.5–7 points in 2025**, the year renewals took a 9% rate
increase. Renewal rates for customers without a claim:

| Channel | 2024 | 2025 |
|---|---|---|
| Agent | 86.6% | 79.6% |
| Direct (app) | 80.2% | 73.5% |
| Price-comparison site | 66.6% | 63.1% |

Customers who had a paid claim renew 6–10 points less often. Cohorts that
joined in 2023 kept 72–74% of customers into their second term; 2024 cohorts
kept only 65–67%.

**5. The comparison-site channel is the weakest on both sides:** the highest
loss ratio *and* the lowest retention. It brings customers who claim more and
leave sooner.

**6. Recent months look better than they really are.** Injury claims are
reported 19 days after the accident on average (90th percentile: 42 days),
against 2.5 days for collision. So the last few months are still missing claims
that have already happened: December 2025 shows a 45% loss ratio against a
rolling 12-month 63%. That gap needs an IBNR (incurred but not reported)
reserve, not a celebration.

### Recommendations

- File for a rate increase in Florida and review injury claim handling there
  (early attorney involvement, medical bill review).
- Add a rating factor for the comparison-site channel, or tighten underwriting
  on it, instead of pricing it the same as the app.
- Raise the young-driver and sports-car rating factors toward the indicated
  levels.
- Triage large injury claims early: 1 in 100 claims drives a sixth of losses.
- Target future rate increases. The 2025 across-the-board increase cost
  retention in profitable segments (agent, 50–64) that didn't need it.

## Dashboard

```bash
streamlit run app/dashboard.py
```

Five tabs: loss ratio trend, segment breakdown (switch between state, age,
vehicle, channel, coverage and new vs renewal), coverage frequency and
severity, retention by channel plus a cohort table, and claim reporting lag.

## How the numbers are calculated

- **Earned premium** is spread evenly over each 365-day term and allocated to
  calendar months (`policy_month` in `sql/00_build_model.sql`). A policy that
  starts 15 March earns 17/365 of its premium in March. Cancelled policies stop
  earning on the cancellation date.
- **Incurred losses** = paid + case reserves on open claims.
- **Loss ratio** = incurred losses ÷ earned premium, by accident year.
- **Frequency** = claims per 100 earned car-years. **Severity** = incurred ÷
  claims that paid out.
- **Indicated rate change** = how much a segment's premium would have to move
  for its loss ratio to equal the book's. It's a first-pass signal, not a full
  actuarial indication (no trending, development or credibility weighting).
- **Retention**: a term is eligible if it reached its expiry date without
  being cancelled; it counts as renewed if the customer has a next term.

## SQL

| File | What it answers | Techniques |
|---|---|---|
| `00_build_model.sql` | Loads raw data, builds monthly earned premium | `generate_series`, date math |
| `01_portfolio_overview.sql` | KPIs by year | CTEs, filtered aggregates |
| `02_loss_ratio_by_segment.sql` | Loss ratio and indicated rate change per segment | `LATERAL VALUES` unpivot |
| `03_coverage_frequency_severity.sql` | Frequency vs severity by coverage | median, percentiles, window shares |
| `04_retention.sql` | Renewal rate by year, channel, claim history | `EXISTS` subqueries |
| `05_cohort_retention.sql` | Cohort survival by quarter joined | cohort analysis |
| `06_claim_operations.sql` | Reporting lag and open claim aging | percentiles |
| `07_loss_concentration.sql` | Share of losses from the largest claims | `percent_rank` |
| `08_monthly_trend.sql` | Monthly, 3- and 12-month rolling loss ratio | window frames |

Results from the latest run are saved in `reports/results/`.

## How to run

```bash
pip install -r requirements.txt
python src/generate_data.py      # writes data/raw/*.csv
python src/run_analysis.py       # builds data/claims.duckdb, writes reports/results/
streamlit run app/dashboard.py
pytest -q                        # reconciliation tests
```

The tests check the model reconciles: no policy earns more than its premium,
full terms earn exactly their premium, every claim falls inside its policy's
coverage dates, every segment breakdown adds back up to the book total, and the
loss ratio matches a manual calculation.

## Data

All data is synthetic and generated by `src/generate_data.py` with a fixed
seed. The generator gives segments different true claim rates and costs, and
deliberately prices some of them below their risk, so the analysis has real
patterns to find. Realistic details include heavy-tailed claim costs,
injury claims reported weeks late, mid-term cancellations, claims closed
without payment, and claims not yet reported at the as-of date (which are left
out of the data, as they would be in reality).

No real customer or claims data is used.
