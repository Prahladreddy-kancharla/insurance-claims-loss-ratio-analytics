-- Loss ratio, frequency and severity for each rating segment, all years combined.
-- One long table (segment_type, segment) so the dashboard can filter it.
-- `lr_vs_book` shows how far each segment sits from the book average, which is
-- what tells a pricing team where rates are too low or too high.
with premium as (
    select d.state, d.driver_age_band, d.vehicle_type, d.channel, d.coverage,
           d.business_type,
           sum(m.earned_premium)   as earned_premium,
           sum(m.earned_car_years) as car_years
    from policy_month m
    join policy_dim d using (policy_id)
    group by all
),
loss as (
    select d.state, d.driver_age_band, d.vehicle_type, d.channel, d.coverage,
           d.business_type,
           count(*)                                          as claims,
           count(*) filter (where c.status <> 'closed_no_pay') as paying_claims,
           sum(c.incurred_amount)                            as incurred
    from claims c
    join policy_dim d using (policy_id)
    group by all
),
cube as (
    select p.*, coalesce(l.claims, 0) as claims,
           coalesce(l.paying_claims, 0) as paying_claims,
           coalesce(l.incurred, 0) as incurred
    from premium p
    left join loss l using (state, driver_age_band, vehicle_type, channel, coverage, business_type)
),
long as (
    -- unpivot: one row per (segment type, segment value)
    select s.segment_type, s.segment, c.earned_premium, c.car_years,
           c.claims, c.paying_claims, c.incurred
    from cube c,
    lateral (values
        ('state', c.state),
        ('driver_age_band', c.driver_age_band),
        ('vehicle_type', c.vehicle_type),
        ('channel', c.channel),
        ('coverage', c.coverage),
        ('business_type', c.business_type)
    ) as s(segment_type, segment)
),
seg as (
    select
        segment_type,
        segment,
        sum(earned_premium) as earned_premium,
        sum(car_years)      as car_years,
        sum(claims)         as claims,
        sum(paying_claims)  as paying_claims,
        sum(incurred)       as incurred
    from long
    where segment is not null
    group by 1, 2
),
book as (
    select sum(incurred) / sum(earned_premium) as book_lr
    from cube
)
select
    segment_type,
    segment,
    round(earned_premium / 1e6, 2)                       as earned_premium_m,
    round(car_years, 0)                                  as car_years,
    claims,
    round(100 * incurred / earned_premium, 1)            as loss_ratio_pct,
    round(100 * (incurred / earned_premium - book_lr), 1) as lr_vs_book_pts,
    round(100 * claims / car_years, 2)                   as frequency_per_100,
    round(incurred / nullif(paying_claims, 0), 0)        as severity,
    round(earned_premium / car_years, 0)                 as avg_premium,
    -- premium change needed to bring the segment to the book loss ratio
    round(100 * (incurred / earned_premium / book_lr - 1), 1) as indicated_rate_change_pct
from seg, book
order by segment_type, loss_ratio_pct desc;
