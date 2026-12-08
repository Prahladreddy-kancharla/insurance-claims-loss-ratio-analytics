-- How concentrated are losses? Ranks paying claims by size and shows the share
-- of total incurred losses that the largest 1%, 5%, 10% and 20% account for.
with paying as (
    select
        claim_id,
        coverage_type,
        incurred_amount,
        percent_rank() over (order by incurred_amount desc) as size_rank
    from claims
    where status <> 'closed_no_pay'
),
total as (
    select sum(incurred_amount) as all_losses from paying
),
bands as (
    select unnest([0.01, 0.05, 0.10, 0.20]) as top_share
)
select
    'top ' || cast(cast(b.top_share * 100 as int) as varchar) || '% of claims' as claim_band,
    count(p.claim_id)                                              as claims,
    round(min(p.incurred_amount), 0)                               as smallest_claim_in_band,
    round(100 * sum(p.incurred_amount) / max(t.all_losses), 1)     as share_of_losses_pct,
    round(100.0 * count(*) filter (where p.coverage_type = 'bodily_injury')
          / count(*), 1)                                           as bodily_injury_pct
from bands b
join paying p on p.size_rank < b.top_share
cross join total t
group by b.top_share
order by b.top_share;
