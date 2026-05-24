from vnpy.trader.constant import Interval

APP_NAME = "KLine"

IntervalItem = tuple[str, str, int]

INTERVALS: list[IntervalItem] = [
    ("1分钟", "minute", 1),
    ("5分钟", "minute", 5),
    ("15分钟", "minute", 15),
    ("30分钟", "minute", 30),
    ("60分钟", "hour", 1),
    ("2小时", "hour", 2),
    ("4小时", "hour", 4),
    ("1日", "day", 1),
    ("1周", "week", 1),
    ("1月", "month", 1),
]

NATIVE_INTERVALS: dict[tuple[str, int], Interval] = {
    ("minute", 1): Interval.MINUTE,
    ("hour", 1): Interval.HOUR,
    ("day", 1): Interval.DAILY,
    ("week", 1): Interval.WEEKLY,
}
