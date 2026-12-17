"""eswater: async client for Essex & Suffolk Water smart meter data."""

from __future__ import annotations

from .client import ESWaterClient
from .exceptions import (
    ApiError,
    ESWaterError,
    InvalidAuth,
    NotAuthenticated,
    ServiceUnavailable,
)
from .models import (
    Account,
    AccountTransaction,
    Granularity,
    Meter,
    MeterAlerts,
    PaymentInstalment,
    UsageReading,
)

__version__ = "0.1.5+irshadj.2"

__all__ = [
    "ESWaterClient",
    "Account",
    "AccountTransaction",
    "MeterAlerts",
    "PaymentInstalment",
    "Meter",
    "UsageReading",
    "Granularity",
    "ESWaterError",
    "InvalidAuth",
    "NotAuthenticated",
    "ServiceUnavailable",
    "ApiError",
]
