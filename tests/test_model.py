"""Checks that the SQL model and the numbers it produces are internally consistent."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from run_analysis import SQL_DIR, build_model, connect, run_query  # noqa: E402


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    root = tmp_path_factory.mktemp("book")
    subprocess.run(
        [sys.executable, str(ROOT / "src" / "generate_data.py"), "--customers", "3000",
         "--out", str(root / "data" / "raw")],
        check=True,
    )
    c = connect(root)
    build_model(c)
    yield c
    c.close()


def scalar(con, sql):
    return con.execute(sql).fetchone()[0]


def test_policy_never_earns_more_than_its_premium(con):
    over = scalar(con, """
        select count(*) from (
            select p.policy_id, p.written_premium, sum(m.earned_premium) as earned
            from policies p join policy_month m using (policy_id)
            group by all
        ) where earned > written_premium + 0.01
    """)
    assert over == 0


def test_full_terms_earn_exactly_their_premium(con):
    diff = scalar(con, """
        select max(abs(p.written_premium - e.earned)) from policies p
        join (select policy_id, sum(earned_premium) as earned from policy_month group by 1) e
          using (policy_id)
        where p.cancellation_date is null and p.expiration_date <= date '2025-12-31'
    """)
    assert diff < 0.01


def test_no_negative_or_oversized_months(con):
    assert scalar(con, "select count(*) from policy_month where earned_days <= 0 or earned_days > 31") == 0


def test_claims_fall_inside_coverage(con):
    outside = scalar(con, """
        select count(*) from claims c join policies p using (policy_id)
        where c.loss_date < p.effective_date or c.loss_date >= p.coverage_end_date
    """)
    assert outside == 0


def test_every_claim_has_a_policy(con):
    assert scalar(con, "select count(*) from claims where policy_id not in (select policy_id from policies)") == 0


def test_segment_totals_reconcile_to_book(con):
    seg = run_query(con, SQL_DIR / "02_loss_ratio_by_segment.sql")
    overview = run_query(con, SQL_DIR / "01_portfolio_overview.sql")
    book_premium = overview.earned_premium_m.sum()
    # every way of slicing the book must add back up to the same total
    for _, group in seg.groupby("segment_type"):
        assert group.earned_premium_m.sum() == pytest.approx(book_premium, abs=0.05)
        assert group.claims.sum() == overview.claims.sum()


def test_loss_ratio_matches_manual_calculation(con):
    overview = run_query(con, SQL_DIR / "01_portfolio_overview.sql")
    for row in overview.itertuples():
        manual = scalar(con, f"""
            select 100 * (select sum(incurred_amount) from claims where year(loss_date) = {row.year})
                 / (select sum(earned_premium) from policy_month where year(month_start) = {row.year})
        """)
        assert row.loss_ratio_pct == pytest.approx(manual, abs=0.05)


def test_retention_is_a_valid_rate(con):
    r = run_query(con, SQL_DIR / "04_retention.sql")
    assert r.retention_pct.between(0, 100).all()
    assert (r.eligible_terms > 0).all()
