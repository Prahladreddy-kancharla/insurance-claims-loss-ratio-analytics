-- Frequency vs severity by coverage type: which coverages drive losses because
-- they happen often, and which because each claim is expensive.
with exposure as (
    select sum(earned_car_years) as car_years from policy_month
),
by_cov as (
    select
        coverage_type,
        count(*)                                           as claims,
        count(*) filter (where status = 'closed_no_pay')   as closed_no_pay,
        sum(incurred_amount)                               as incurred,
        median(incurred_amount) filter (where status <> 'closed_no_pay') as median_severity,
        quantile_cont(incurred_amount, 0.95) filter (where status <> 'closed_no_pay') as p95_severity
    from claims
    group by 1
)
select
    coverage_type,
    claims,
    round(100 * claims / car_years, 2)                           as frequency_per_100,
    round(incurred / nullif(claims - closed_no_pay, 0), 0)       as mean_severity,
    round(median_severity, 0)                                    as median_severity,
    round(p95_severity, 0)                                       as p95_severity,
    round(100.0 * closed_no_pay / claims, 1)                     as closed_without_payment_pct,
    round(100 * incurred / sum(incurred) over (), 1)             as share_of_losses_pct,
    round(100.0 * claims / sum(claims) over (), 1)               as share_of_claims_pct
from by_cov, exposure
order by share_of_losses_pct desc;
