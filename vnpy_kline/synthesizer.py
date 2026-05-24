from datetime import datetime
from typing import Any


def _get_key(dt: datetime, interval_type: str, window: int) -> tuple[Any, ...]:
    if interval_type == "minute":
        return (dt.year, dt.month, dt.day, dt.hour, dt.minute // window)
    elif interval_type == "hour":
        return (dt.year, dt.month, dt.day, dt.hour // window)
    elif interval_type == "day":
        return (dt.year, dt.month, dt.day)
    elif interval_type == "week":
        iso = dt.isocalendar()
        return (iso[0], iso[1])
    elif interval_type == "month":
        return (dt.year, dt.month)
    return (dt.year, dt.month, dt.day)


def aggregate_bars(bars: list, interval_type: str, window: int) -> list:
    """Aggregate 1m/daily bars to target interval.

    ``bars`` can be any objects with attributes:
        datetime, open_price, high_price, low_price, close_price, volume
    Returns list of the same object type.
    """
    if not bars:
        return []
    bars = sorted(bars, key=lambda b: b.datetime)

    if interval_type == "minute" and window <= 1:
        return bars

    result: list = []
    current = None
    BarType = type(bars[0])

    for bar in bars:
        key = _get_key(bar.datetime, interval_type, window)
        if current is None or _get_key(current.datetime, interval_type, window) != key:
            if current is not None:
                result.append(current)
            current = BarType(
                datetime=bar.datetime,
                open_price=bar.open_price,
                high_price=bar.high_price,
                low_price=bar.low_price,
                close_price=bar.close_price,
                volume=bar.volume,
                symbol=getattr(bar, "symbol", ""),
                exchange=getattr(bar, "exchange", ""),
                gateway_name=getattr(bar, "gateway_name", ""),
            )
            for attr in ("turnover", "open_interest", "symbol",
                         "exchange", "gateway_name", "interval"):
                if hasattr(bar, attr):
                    setattr(current, attr, getattr(bar, attr))
        else:
            current.high_price = max(current.high_price, bar.high_price)
            current.low_price = min(current.low_price, bar.low_price)
            current.close_price = bar.close_price
            current.volume += bar.volume
            if hasattr(bar, "turnover"):
                current.turnover += getattr(bar, "turnover", 0) or 0
            if hasattr(bar, "open_interest"):
                current.open_interest = getattr(bar, "open_interest", 0) or 0

    if current is not None:
        result.append(current)

    return result
