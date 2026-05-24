from pathlib import Path

from vnpy.trader.app import BaseApp

from .engine import KLineEngine
from .base import APP_NAME
from .plotter import KLineChart


class KLineApp(BaseApp):
    app_name: str = APP_NAME
    app_module: str = __module__
    app_path: Path = Path(__file__).parent
    display_name: str = "K线图表"
    engine_class: type[KLineEngine] = KLineEngine
    widget_name: str = "KLineWidget"
    icon_name: str = str(app_path.joinpath("icon.jpg"))
