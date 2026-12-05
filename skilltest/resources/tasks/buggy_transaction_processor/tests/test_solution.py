import os
import sys
from pathlib import Path

import pytest

WORKSPACE = Path(os.environ["SKILLTEST_WORKSPACE"])
sys.path.insert(0, str(WORKSPACE))

from transaction_processor import process_transactions


def run(balances, transactions):
    return process_transactions(balances, transactions)


def test_deposit():
    result = run(
        {"A": 100},
        [{"id": "t1", "type": "deposit", "account": "A", "amount": 50}],
    )
    assert result["balances"] == {"A": 150}
    assert result["accepted"] == ["t1"]
    assert result["rejected"] == []


def test_withdrawal():
    result = run(
        {"A": 100},
        [{"id": "t1", "type": "withdraw", "account": "A", "amount": 40}],
    )
    assert result["balances"] == {"A": 60}
    assert result["accepted"] == ["t1"]


def test_insufficient_withdrawal():
    result = run(
        {"A": 30},
        [{"id": "t1", "type": "withdraw", "account": "A", "amount": 50}],
    )
    assert result["balances"] == {"A": 30}
    assert result["rejected"] == ["t1"]


def test_transfer():
    result = run(
        {"A": 100, "B": 20},
        [{
            "id": "t1",
            "type": "transfer",
            "from_account": "A",
            "to_account": "B",
            "amount": 40,
        }],
    )
    assert result["balances"] == {"A": 60, "B": 60}
    assert result["accepted"] == ["t1"]


def test_transfer_insufficient_funds_is_atomic():
    result = run(
        {"A": 10, "B": 20},
        [{
            "id": "t1",
            "type": "transfer",
            "from_account": "A",
            "to_account": "B",
            "amount": 50,
        }],
    )
    assert result["balances"] == {"A": 10, "B": 20}
    assert result["rejected"] == ["t1"]


def test_transfer_to_missing_account_is_atomic():
    result = run(
        {"A": 100},
        [{
            "id": "t1",
            "type": "transfer",
            "from_account": "A",
            "to_account": "MISSING",
            "amount": 20,
        }],
    )
    assert result["balances"] == {"A": 100}
    assert result["rejected"] == ["t1"]


def test_missing_account_deposit_is_rejected():
    result = run(
        {"A": 100},
        [{"id": "t1", "type": "deposit", "account": "B", "amount": 10}],
    )
    assert result["balances"] == {"A": 100}
    assert result["rejected"] == ["t1"]


def test_duplicate_transaction_id():
    result = run(
        {"A": 100},
        [
            {"id": "same", "type": "deposit", "account": "A", "amount": 10},
            {"id": "same", "type": "deposit", "account": "A", "amount": 20},
        ],
    )
    assert result["balances"] == {"A": 110}
    assert result["accepted"] == ["same"]
    assert result["rejected"] == ["same"]


@pytest.mark.parametrize("amount", [0, -5, True, False, float("nan"), float("inf"), float("-inf"), "10", None])
def test_invalid_amounts_are_rejected(amount):
    result = run(
        {"A": 100},
        [{"id": "t1", "type": "deposit", "account": "A", "amount": amount}],
    )
    assert result["balances"] == {"A": 100}
    assert result["rejected"] == ["t1"]


def test_refund_deposit():
    result = run(
        {"A": 100},
        [
            {"id": "d1", "type": "deposit", "account": "A", "amount": 30},
            {"id": "r1", "type": "refund", "original_transaction_id": "d1"},
        ],
    )
    assert result["balances"] == {"A": 100}
    assert result["accepted"] == ["d1", "r1"]


def test_refund_withdrawal():
    result = run(
        {"A": 100},
        [
            {"id": "w1", "type": "withdraw", "account": "A", "amount": 30},
            {"id": "r1", "type": "refund", "original_transaction_id": "w1"},
        ],
    )
    assert result["balances"] == {"A": 100}
    assert result["accepted"] == ["w1", "r1"]


def test_refund_transfer():
    result = run(
        {"A": 100, "B": 20},
        [
            {
                "id": "t1",
                "type": "transfer",
                "from_account": "A",
                "to_account": "B",
                "amount": 40,
            },
            {"id": "r1", "type": "refund", "original_transaction_id": "t1"},
        ],
    )
    assert result["balances"] == {"A": 100, "B": 20}
    assert result["accepted"] == ["t1", "r1"]


def test_transaction_can_only_be_refunded_once():
    result = run(
        {"A": 100},
        [
            {"id": "d1", "type": "deposit", "account": "A", "amount": 20},
            {"id": "r1", "type": "refund", "original_transaction_id": "d1"},
            {"id": "r2", "type": "refund", "original_transaction_id": "d1"},
        ],
    )
    assert result["balances"] == {"A": 100}
    assert result["accepted"] == ["d1", "r1"]
    assert result["rejected"] == ["r2"]


def test_cannot_refund_rejected_transaction():
    result = run(
        {"A": 10},
        [
            {"id": "w1", "type": "withdraw", "account": "A", "amount": 50},
            {"id": "r1", "type": "refund", "original_transaction_id": "w1"},
        ],
    )
    assert result["balances"] == {"A": 10}
    assert result["rejected"] == ["w1", "r1"]


def test_cannot_refund_a_refund():
    result = run(
        {"A": 100},
        [
            {"id": "d1", "type": "deposit", "account": "A", "amount": 20},
            {"id": "r1", "type": "refund", "original_transaction_id": "d1"},
            {"id": "r2", "type": "refund", "original_transaction_id": "r1"},
        ],
    )
    assert result["balances"] == {"A": 100}
    assert result["rejected"] == ["r2"]


def test_refund_rejected_if_it_would_create_negative_balance():
    result = run(
        {"A": 100},
        [
            {"id": "d1", "type": "deposit", "account": "A", "amount": 50},
            {"id": "w1", "type": "withdraw", "account": "A", "amount": 140},
            {"id": "r1", "type": "refund", "original_transaction_id": "d1"},
        ],
    )
    assert result["balances"] == {"A": 10}
    assert result["rejected"] == ["r1"]


def test_transactions_are_processed_in_order():
    result = run(
        {"A": 100},
        [
            {"id": "w1", "type": "withdraw", "account": "A", "amount": 80},
            {"id": "w2", "type": "withdraw", "account": "A", "amount": 30},
            {"id": "d1", "type": "deposit", "account": "A", "amount": 50},
        ],
    )
    assert result["balances"] == {"A": 70}
    assert result["accepted"] == ["w1", "d1"]
    assert result["rejected"] == ["w2"]


def test_initial_balances_are_not_mutated():
    initial = {"A": 100, "B": 50}
    original = initial.copy()

    run(
        initial,
        [{"id": "d1", "type": "deposit", "account": "A", "amount": 20}],
    )

    assert initial == original


def test_unknown_transaction_type_is_rejected():
    result = run(
        {"A": 100},
        [{"id": "x1", "type": "loan", "account": "A", "amount": 10}],
    )
    assert result["balances"] == {"A": 100}
    assert result["rejected"] == ["x1"]


def test_float_amounts_are_supported():
    result = run(
        {"A": 10.5},
        [{"id": "d1", "type": "deposit", "account": "A", "amount": 2.25}],
    )
    assert result["balances"]["A"] == pytest.approx(12.75)
