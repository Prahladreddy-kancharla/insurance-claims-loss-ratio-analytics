-- Monthly loss ratio with a rolling 3-month and 12-month view.
-- Single months are noisy (one large bodily injury claim can move them a lot),
-- so the rolling windows are what you'd actually manage to.
with prem as (
    select month_start, sum(earned_premium) as earned_premium
    from policy_month
    where month_start <= date '2025-12-01'
    group by 1
),
loss as (
    select cast(date_trunc('month', loss_date) as date) as month_start,
           count(*) as claims,
           sum(incurred_amount) as incurred
    from claims
    group by 1
),
joined as (
    select p.month_start, p.earned_premium,
           coalesce(l.claims, 0) as claims, coalesce(l.incurred, 0) as incurred
    from prem p
    left join loss l using (month_start)
)
select
    month_start,
    round(earned_premium / 1e6, 3)                          as earned_premium_m,
    claims,
    round(100 * incurred / earned_premium, 1)               as loss_ratio_pct,
    round(100 * sum(incurred) over w3 / sum(earned_premium) over w3, 1)   as loss_ratio_3m_pct,
    round(100 * sum(incurred) over w12 / sum(earned_premium) over w12, 1) as loss_ratio_12m_pct
from joined
window
    w3  as (order by month_start rows between 2 preceding and current row),
    w12 as (order by month_start rows between 11 preceding and current row)
order by month_start;
