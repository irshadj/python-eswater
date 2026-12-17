"""Data models returned by :class:`eswater.client.ESWaterClient`.

Shapes follow the reverse-engineered API in ``docs/api.md`` (ESW/NWG portal).
Consumers depend only on these typed objects, not the raw API JSON.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from math import isfinite
from typing import Any


class Granularity(StrEnum):
    """Aggregation levels for usage queries (maps to the Get*WaterUsage calls)."""

    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"


def _parse_dt(value: Any) -> datetime | None:
    """Parse an ISO-8601 string (naive, as the API returns) into a datetime."""
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _parse_float(value: Any) -> float | None:
    try:
        number = float(value)
        return number if isfinite(number) else None
    except (TypeError, ValueError, OverflowError):
        return None


def _specified(data: dict[str, Any], key: str) -> Any:
    """Return a value only when the supplier has not marked it unspecified."""
    return None if data.get(f"{key}Specified") is False else data.get(key)


def _specified_amount(data: dict[str, Any], key: str) -> float | None:
    value = _specified(data, key)
    return None if isinstance(value, bool) else _parse_float(value)


@dataclass(slots=True)
class Meter:
    """A single smart water meter (from GetAccountDetails ``Meters[]``)."""

    serial: str  # BadgeNumber
    account_id: str
    premise_id: str | None = None
    smart_point: str | None = None
    installed_date: datetime | None = None
    last_read: float | None = None
    last_read_date: datetime | None = None
    last_actual_read: float | None = None
    smart_status: str | None = None
    smart_status_date: datetime | None = None

    @classmethod
    def from_api(cls, data: dict[str, Any], *, account_id: str, premise_id: str | None) -> Meter:
        return cls(
            serial=str(data["BadgeNumber"]),
            account_id=account_id,
            premise_id=premise_id,
            smart_point=data.get("smartPoint") or None,
            installed_date=_parse_dt(data.get("meterInstalledDate")),
            last_read=_parse_float(data.get("LastRead")),
            last_read_date=_parse_dt(data.get("LastReadDate")),
            last_actual_read=_specified_amount(data, "LastActualRead"),
            smart_status=(
                data["smartStatus"]
                if isinstance(data.get("smartStatus"), str) and data["smartStatus"]
                else None
            ),
            smart_status_date=_parse_dt(_specified(data, "smartStatusDate")),
        )


@dataclass(slots=True)
class Account:
    """A billing account + premise, owning one or more meters."""

    account_id: str
    premise_id: str | None = None
    address: str | None = None
    is_smart: bool = False
    start_date: datetime | None = None
    num_occupiers: int | None = None
    meters: list[Meter] = field(default_factory=list)
    balance: float | None = None
    last_bill_amount: float | None = None
    last_bill_period_start: datetime | None = None
    last_bill_period_end: datetime | None = None
    next_bill_due_date: datetime | None = None
    outstanding_instalment_amount: float | None = None
    next_instalment_amount: float | None = None
    next_instalment_date: datetime | None = None

    @classmethod
    def from_summary(cls, data: dict[str, Any]) -> Account:
        """Build the shell from a GetAccountSummary ``Accounts[]`` entry."""
        return cls(
            account_id=str(data["AccountID"]),
            premise_id=str(data["PremiseID"]) if data.get("PremiseID") else None,
            address=data.get("PropertyAddress"),
            balance=_specified_amount(data, "AccountBalance"),
        )

    def apply_details(self, detail: dict[str, Any]) -> None:
        """Enrich with GetAccountDetails (smart flag, start date, meters)."""
        account = detail.get("Account") or {}
        self.is_smart = bool(account.get("SmartMeter", False))
        self.start_date = _parse_dt(account.get("StartDate"))
        self.num_occupiers = account.get("NumberOfOccupiers")
        payment = detail.get("Payment") or {}
        detail_balance = _specified_amount(payment, "AccountBalance")
        if detail_balance is not None:
            self.balance = detail_balance
        self.last_bill_amount = _specified_amount(account, "LastBillAmount")
        self.last_bill_period_start = _parse_dt(_specified(account, "LastBillPeriodStart"))
        self.last_bill_period_end = _parse_dt(_specified(account, "LastBillPeriodEnd"))
        self.next_bill_due_date = _parse_dt(_specified(account, "NextBillDueDate"))
        self.outstanding_instalment_amount = _specified_amount(
            payment, "OutstandingInstalmentAmount"
        )
        self.next_instalment_amount = _specified_amount(payment, "NextInstalmentAmount")
        self.next_instalment_date = _parse_dt(_specified(payment, "NextInstalmentDate"))
        self.meters = [
            Meter.from_api(m, account_id=self.account_id, premise_id=self.premise_id)
            for m in detail.get("Meters") or []
        ]


@dataclass(slots=True)
class UsageReading:
    """Water consumption over a single interval (from Get*WaterUsage ``[]``).

    ``timestamp`` is the ``Date`` field as returned by the API (naive/local).
    For hourly data this is the *end* of the hour; for daily+ it is the day/period.
    Consumption is in **litres**, cost in **GBP**, both already provided upstream.
    """

    timestamp: datetime
    consumption_litres: float
    cost: float | None = None
    reading_type: int | None = None

    @property
    def is_estimated(self) -> bool:
        """The supplier website marks ``ReadingType == 0`` as estimated.

        See docs/api.md TODO — not yet confirmed.
        """
        return self.reading_type == 0

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> UsageReading:
        ts = _parse_dt(data.get("Date"))
        if ts is None:
            raise ValueError("Usage reading missing/invalid Date.")
        consumption = _parse_float(data.get("LitreValue"))
        if consumption is None:
            raise ValueError("Usage reading missing/invalid LitreValue.")
        cost = _parse_float(data.get("MonetaryValue"))
        if data.get("MonetaryValue") is not None and cost is None:
            raise ValueError("Usage reading has invalid MonetaryValue.")
        return cls(
            timestamp=ts,
            consumption_litres=consumption,
            cost=cost,
            reading_type=data.get("ReadingType"),
        )


def _portal_field(data: dict[str, Any], name: str) -> Any:
    """Accept the portal's PascalCase and legacy lower-case Field forms."""
    for key in (name, name[0].lower() + name[1:] + "Field"):
        if key in data:
            return _specified(data, key)
    return None


@dataclass(slots=True)
class PaymentInstalment:
    due_date: datetime
    amount_due: float
    amount_remaining: float | None

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> PaymentInstalment:
        due = _parse_dt(_portal_field(data, "DueDate"))
        amount = _parse_float(_portal_field(data, "AmountDue"))
        if due is None or amount is None:
            raise ValueError("Invalid payment instalment.")
        return cls(due, amount, _parse_float(_portal_field(data, "AmountRemaining")))


@dataclass(slots=True)
class AccountTransaction:
    date: datetime
    amount: float
    transaction_type: int
    description: str | None

    @property
    def is_bill(self) -> bool:
        return self.transaction_type in (1, 4) or (
            self.transaction_type == 6 and self.amount > 0
        )

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> AccountTransaction:
        day = _parse_dt(_portal_field(data, "Date"))
        amount = _parse_float(_portal_field(data, "Amount"))
        kind = _portal_field(data, "TransactionType")
        if day is None or amount is None or isinstance(kind, bool) or kind is None:
            raise ValueError("Invalid transaction.")
        kind = int(kind)
        raw = _portal_field(data, "AdjustmentType" if kind == 6 else "TenderType")
        return cls(day, amount, kind, raw if isinstance(raw, str) else None)


@dataclass(slots=True)
class MeterAlerts:
    codes: tuple[int, ...]

    @property
    def leak(self) -> bool | None:
        return True if 0 in self.codes else False if set(self.codes) <= {0, 1} else None

    @property
    def high_consumption(self) -> bool | None:
        return True if 1 in self.codes else False if set(self.codes) <= {0, 1} else None
