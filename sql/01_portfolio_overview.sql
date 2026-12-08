-- Book-level KPIs by calendar / accident year.
-- Loss ratio = incurred losses (paid + case reserves) / earned premium.
-- Frequency  = claims per 100 earned car-years.  Severity = incurred per paying claim.
with premium as (
    select
        year(month_start)            as year,
        sum(earned_premium)          as earned_premium,
        sum(earned_car_years)        as earned_car_years
    from policy_month
    group by 1
),
written as (
    select year(effective_date) as year,
           count(*)             as policies_written,
           sum(written_premium) as written_premium
    from policies
    group by 1
),
losses as (
    select
        year(loss_date)                                  as year,
        count(*)                                         as claims,
        count(*) filter (where status <> 'closed_no_pay') as paying_claims,
        sum(incurred_amount)                             as incurred
    from claims
    group by 1
)
select
    p.year,
    w.policies_written,
    round(w.written_premium / 1e6, 2)                        as written_premium_m,
    round(p.earned_premium / 1e6, 2)                         as earned_premium_m,
    round(p.earned_car_years, 0)                             as earned_car_years,
    l.claims,
    round(l.incurred / 1e6, 2)                               as incurred_m,
    round(100 * l.incurred / p.earned_premium, 1)            as loss_ratio_pct,
    round(100 * l.claims / p.earned_car_years, 2)            as frequency_per_100,
    round(l.incurred / nullif(l.paying_claims, 0), 0)        as severity,
    round(p.earned_premium / p.earned_car_years, 0)          as avg_earned_premium
from premium p
join written w using (year)
left join losses l using (year)
order by p.year;
