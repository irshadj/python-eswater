from datetime import date, datetime
from unittest.mock import AsyncMock, patch

import pytest

from eswater import ApiError, ESWaterClient, Meter


async def test_payment_plan_contract(client: ESWaterClient) -> None:
    with patch.object(
        client,
        "_request",
        new=AsyncMock(
            side_effect=[
                {},
                {
                    "PaymentPlans": [
                        {"DueDate": "2027-01-08", "AmountDue": 54, "AmountRemaining": 54}
                    ]
                },
            ]
        ),
    ) as request:
        rows = await client.get_payment_plan("test")
    assert rows[0].amount_due == 54
    assert rows[0].due_date.date() == date(2027, 1, 8)
    assert request.await_args.kwargs["params"] == {"accountId": "test"}


async def test_transaction_contract(client: ESWaterClient) -> None:
    with patch.object(
        client,
        "_request",
        new=AsyncMock(
            side_effect=[
                {},
                {
                    "billsAndPaymentsField": [
                        {
                            "dateField": "2026-06-23",
                            "amountField": 335.6,
                            "transactionTypeField": 1,
                        },
                        {"dateField": "2026-07-08", "amountField": -54, "transactionTypeField": 2},
                    ]
                },
            ]
        ),
    ):
        rows = await client.get_transactions("test", date(2026, 1, 1), date(2026, 12, 31))
    assert rows[0].is_bill
    assert not rows[1].is_bill
    assert rows[1].amount == -54


@pytest.mark.parametrize(
    "codes, leak, high",
    [
        ([], False, False),
        ([0], True, False),
        (["1"], False, True),
        ([0, 1], True, True),
        ([9], None, None),
    ],
)
async def test_supplier_alerts(
    client: ESWaterClient, codes: list, leak: bool | None, high: bool | None
) -> None:
    with patch.object(client, "_request", new=AsyncMock(return_value={"usageAlertState": codes})):
        alerts = await client.get_meter_alerts(Meter("serial", "test"), datetime(2026, 1, 1))
    assert alerts.leak is leak
    assert alerts.high_consumption is high


async def test_invalid_alert_is_not_no_alert(client: ESWaterClient) -> None:
    with patch.object(client, "_request", new=AsyncMock(return_value={})), pytest.raises(ApiError):
        await client.get_meter_alerts(Meter("serial", "test"), datetime(2026, 1, 1))
