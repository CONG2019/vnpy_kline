from datetime import datetime
from typing import Callable

from vnpy.trader.constant import Interval
from vnpy.trader.database import get_database
from vnpy.trader.engine import BaseEngine, MainEngine, EventEngine
from vnpy.trader.object import BarData

from .base import APP_NAME, NATIVE_INTERVALS
from .synthesizer import aggregate_bars


class KLineEngine(BaseEngine):
    def __init__(self, main_engine: MainEngine, event_engine: EventEngine):
        super().__init__(main_engine, event_engine, APP_NAME)
        self.database = get_database()

    def query_history(
        self,
        symbol: str,
        exchange: str,
        interval_type: str,
        window: int,
        start: datetime,
        end: datetime,
    ) -> list[BarData]:
        from vnpy.trader.constant import Exchange
        exchange = Exchange(exchange)

        native = NATIVE_INTERVALS.get((interval_type, window))
        if native:
            bars = self.database.load_bar_data(
                symbol, exchange, native, start, end
            )
            if bars:
                return bars

        bars = self.database.load_bar_data(
            symbol, exchange, Interval.MINUTE, start, end
        )
        if bars:
            return aggregate_bars(bars, interval_type, window)

        return []

    def query_history_sync(
        self,
        symbol: str,
        exchange: str,
        interval_type: str,
        window: int,
        start: datetime,
        end: datetime,
        callback: Callable[[list[BarData]], None],
    ):
        bars = self.query_history(symbol, exchange, interval_type, window, start, end)
        callback(bars)
