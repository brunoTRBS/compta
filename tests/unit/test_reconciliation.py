"""Tests du contrôle de solde."""

from datetime import date

import polars as pl

from src.logic.reconciliation import account_status, check_account, statement_closing_balance


def test_closing_balance_credit_mutuel_last_row_of_last_day():
    rows = [
        {"date": "2026-10-12", "balance": 6434.10},
        {"date": "2026-10-12", "balance": 6431.50},
        {"date": "2026-10-08", "balance": 4853.38},
    ]
    assert statement_closing_balance(rows) == ("2026-10-12", 6431.50)


def test_closing_balance_none_without_balance():
    assert statement_closing_balance([{"date": "2026-10-12", "balance": None}]) is None


def _snaps(*pairs):
    return pl.DataFrame({"date": [date.fromisoformat(d) for d, _ in pairs],
                         "balance": [b for _, b in pairs]})


def _txs(*rows):
    return pl.DataFrame({
        "date": [date.fromisoformat(d) for d, _, _ in rows],
        "amount": [a for _, a, _ in rows],
        "external_id": [e for _, _, e in rows],
    }, schema_overrides={"external_id": pl.Utf8})


def test_complete_account():
    periods = check_account(
        _snaps(("2026-10-05", 168.71), ("2026-10-12", 0.96)),
        _txs(("2026-10-12", -164.75, "a"), ("2026-10-12", -3.0, "b")),
    )
    assert account_status(periods) == (True, 0.0)


def test_missing_operation_shows_gap():
    periods = check_account(
        _snaps(("2026-10-05", 168.71), ("2026-10-12", 0.96)),
        _txs(("2026-10-12", -164.75, "a")),
    )
    complete, gap = account_status(periods)
    assert complete is False
    assert gap == -3.0


def test_operations_on_start_date_not_counted():
    """Le solde de départ inclut déjà les opérations de ce jour-là."""
    periods = check_account(
        _snaps(("2026-10-05", 100.0), ("2026-10-12", 100.0)),
        _txs(("2026-10-05", -50.0, "a")),
    )
    assert account_status(periods)[0] is True


def test_participation_lines_ignored():
    periods = check_account(
        _snaps(("2026-10-01", 0.0), ("2026-10-12", 950.0)),
        _txs(("2026-10-08", 950.0, "cm_x"), ("2026-10-08", -950.0, "cm_x_part")),
    )
    assert account_status(periods)[0] is True


def test_single_snapshot_no_check():
    assert check_account(_snaps(("2026-10-12", 1.0)), _txs()) == []


class TestSplitUnmatchedManual:
    def _df(self):
        import polars as pl

        return pl.DataFrame({
            "id": ["bank", "linked", "cash", "leg"],
            "source": ["bank", "manual", "manual", "manual"],
            "external_id": ["cm_1", "cm_2", None, None],
            "amount": [-10.0, -5.0, 20.0, -3.1],
        })

    def test_manual_lines_without_bank_reference_are_set_aside(self):
        from src.logic.reconciliation import split_unmatched_manual

        on_statement, manual_only = split_unmatched_manual(self._df())
        assert on_statement["id"].to_list() == ["bank", "linked"]   # rapprochée : garde sa référence
        assert manual_only["id"].to_list() == ["cash", "leg"]

    def test_empty_and_missing_column(self):
        import polars as pl

        from src.logic.reconciliation import split_unmatched_manual

        empty = pl.DataFrame()
        assert split_unmatched_manual(empty)[0].is_empty()
        no_source = pl.DataFrame({"id": ["a"], "amount": [1.0]})
        assert split_unmatched_manual(no_source)[0].height == 1


def test_card_payment_booked_later_cancels_out_over_two_periods():
    """Achat du 28/10 (−14 €) passé par la banque le 29/10 : +14 sur la 1re période, −14 sur la 2e."""
    periods = check_account(
        _snaps(("2026-10-12", 100.0), ("2026-10-28", 90.0), ("2026-10-30", 76.0)),
        _txs(("2026-10-20", -10.0, "a"), ("2026-10-28", -14.0, "b")),
    )
    assert [p["gap"] for p in periods] == [14.0, -14.0]
    assert periods[-1]["cumulative_gap"] == 0.0
    assert account_status(periods) == (True, 0.0)


def test_real_missing_line_is_still_flagged():
    periods = check_account(
        _snaps(("2026-10-12", 100.0), ("2026-10-30", 80.0)),
        _txs(("2026-10-20", -10.0, "a")),
    )
    assert account_status(periods) == (False, -10.0)
