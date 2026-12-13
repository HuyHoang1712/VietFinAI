from vietfin_ai.transactions.ledger import initialize, spending


def test_seed_is_repeatable_and_months_are_isolated(tmp_path):
    path = tmp_path / "demo.db"
    initialize(path)
    initialize(path)
    assert spending(path, "2026-04") == {"Ăn uống": 45000}
    assert spending(path, "2026-06") == {"Đi lại": 30000}
