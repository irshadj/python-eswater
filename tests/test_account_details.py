"""Tests for supplier account and meter details (synthetic values only)."""
from datetime import datetime

from eswater.models import Account


def test_financial_and_meter_details():
    account = Account.from_summary({"AccountID": "TEST", "AccountBalance": -12.5})
    assert account.balance == -12.5
    account.apply_details({
        "Account": {
            "LastBillAmount": 123.45,
            "LastBillPeriodStart": "2026-01-01",
            "LastBillPeriodEnd": "2026-06-30",
            "NextBillDueDate": "2026-12-31",
        },
        "Payment": {
            "AccountBalance": -10,
            "OutstandingInstalmentAmount": 0,
            "NextInstalmentAmount": 25,
            "NextInstalmentDate": "2027-01-01",
        },
        "Meters": [{
            "BadgeNumber": "TESTMETER",
            "LastActualRead": "100.0",
            "smartStatus": "COMM",
            "smartStatusDate": "2026-12-01",
        }],
    })
    assert account.balance == -10
    assert account.last_bill_amount == 123.45
    assert account.last_bill_period_start == datetime(2026, 1, 1)
    assert account.last_bill_period_end == datetime(2026, 6, 30)
    assert account.next_bill_due_date == datetime(2026, 12, 31)
    assert account.outstanding_instalment_amount == 0
    assert account.next_instalment_amount == 25
    assert account.next_instalment_date == datetime(2027, 1, 1)
    assert account.meters[0].last_actual_read == 100
    assert account.meters[0].smart_status == "COMM"
    assert account.meters[0].smart_status_date == datetime(2026, 12, 1)


def test_unspecified_and_invalid_values():
    account = Account.from_summary({
        "AccountID": "TEST", "AccountBalance": 0, "AccountBalanceSpecified": False,
    })
    account.apply_details({
        "Account": {"LastBillAmount": 0, "LastBillAmountSpecified": False},
        "Payment": {"NextInstalmentAmount": "NaN", "NextInstalmentDate": "invalid"},
        "Meters": [{"BadgeNumber": "TESTMETER", "LastActualRead": "unavailable"}],
    })
    assert account.balance is None
    assert account.last_bill_amount is None
    assert account.next_instalment_amount is None
    assert account.next_instalment_date is None
    assert account.meters[0].last_actual_read is None
