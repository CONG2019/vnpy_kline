"""基于pyecharts的vnpy K线图表绘制模块

使用示例:
    from datetime import datetime
    from vnpy.trader.constant import Exchange, Interval
    from examples.chart_pyecharts import KLineChart

    chart = KLineChart(title="IF888 15分钟K线")
    chart.from_db(
        symbol="IF888", exchange=Exchange.CFFEX,
        interval=Interval.MINUTE,
        start=datetime(2024, 1, 1), end=datetime(2024, 6, 1),
    )
    chart.add_ma([5, 10, 20, 60])     # 均线
    chart.add_boll()                   # 布林带
    chart.add_macd()                   # MACD
    chart.add_rsi()                    # RSI
    chart.add_kdj()                    # KDJ
    chart.render("kline.html")         # 保存为HTML
    chart.show()                       # 浏览器打开
"""

from typing import Optional
import webbrowser
import numpy as np
import pandas as pd

from pyecharts.charts import Kline, Line, Bar, Grid
from pyecharts import options as opts
from pyecharts.commons.utils import JsCode
from pyecharts.globals import CurrentConfig

CurrentConfig.ONLINE_HOST = "https://cdn.jsdelivr.net/npm/echarts@5/dist/"

from vnpy.trader.constant import Exchange, Interval
from vnpy.trader.object import BarData


# ---------------------------------------------------------------------------
# 颜色常量
# ---------------------------------------------------------------------------
COLOR_UP = "#ef232a"        # 阳线（红）
COLOR_DOWN = "#14b143"      # 阴线（绿）
COLOR_MA = {5: "#faca51", 10: "#2f82e2", 20: "#9122dd", 30: "#e67e22", 60: "#878788"}
COLOR_BOLL_UPPER = "#ff6b81"
COLOR_BOLL_MID = "#2ed573"
COLOR_BOLL_LOWER = "#ff6b81"
COLOR_MACD_BAR_UP = "#ef232a"
COLOR_MACD_BAR_DOWN = "#14b143"
COLOR_DIF = "#faca51"
COLOR_DEA = "#f57c00"
COLOR_RSI_LINE = "#9122dd"
COLOR_K = "#faca51"
COLOR_D = "#2f82e2"
COLOR_J = "#14b143"

CUSTOM_COLORS = [
    "#FF6B6B", "#4ECDC4", "#45B7D1", "#96CEB4",
    "#FFEAA7", "#DDA0DD", "#98D8C8", "#F7DC6F",
    "#BB8FCE", "#85C1E9",
]

def _color_up_down(up: str, down: str) -> JsCode:
    """生成基于涨跌的颜色映射JS代码"""
    return JsCode(
        "function(params) {"
        f"  return params.value[1] >= params.value[0] ? '{up}' : '{down}';"
        "}"
    )


# ---------------------------------------------------------------------------
# 指标计算函数
# ---------------------------------------------------------------------------

def calc_ma(df: pd.DataFrame, windows: list[int]) -> None:
    for w in windows:
        df[f"ma{w}"] = df["close"].rolling(window=w).mean()


def calc_boll(df: pd.DataFrame, period: int = 20, dev: float = 2.0) -> None:
    df["boll_mid"] = df["close"].rolling(window=period).mean()
    std = df["close"].rolling(window=period).std()
    df["boll_upper"] = df["boll_mid"] + dev * std
    df["boll_lower"] = df["boll_mid"] - dev * std


def calc_macd(df: pd.DataFrame, fast: int = 12, slow: int = 26,
              signal: int = 9) -> None:
    ema_fast = df["close"].ewm(span=fast).mean()
    ema_slow = df["close"].ewm(span=slow).mean()
    df["dif"] = ema_fast - ema_slow
    df["dea"] = df["dif"].ewm(span=signal).mean()
    df["macd"] = 2 * (df["dif"] - df["dea"])


def calc_rsi(df: pd.DataFrame, period: int = 14) -> None:
    delta = df["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(window=period, min_periods=period).mean()
    avg_loss = loss.rolling(window=period, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["rsi"] = 100 - (100 / (1 + rs))


def calc_kdj(df: pd.DataFrame, period: int = 9,
             k_period: int = 3, d_period: int = 3) -> None:
    low_min = df["low"].rolling(window=period).min()
    high_max = df["high"].rolling(window=period).max()
    rsv = (df["close"] - low_min) / (high_max - low_min) * 100
    rsv = rsv.fillna(50)

    df["k"] = rsv.ewm(com=k_period - 1, adjust=False).mean()
    df["d"] = df["k"].ewm(com=d_period - 1, adjust=False).mean()
    df["j"] = 3 * df["k"] - 2 * df["d"]


# ---------------------------------------------------------------------------
# 主类
# ---------------------------------------------------------------------------

class KLineChart:
    """基于pyecharts的K线图表绘制器

    支持:
    - K线 + 成交量
    - 均线(MA) + 布林带(Bollinger)
    - MACD / RSI / KDJ 子图
    - 从vnpy数据库加载数据
    - 保存为HTML或在浏览器中打开
    """

    def __init__(self, title: str = "K线图",
                 width: str = "1400px", height: str = "720px"):
        self.title = title
        self.width = width
        self.height = height
        self.df: Optional[pd.DataFrame] = None
        self._interval: Optional[Interval] = None
        self._mark_line_data: Optional[list] = None
        self._mark_point_data: Optional[list] = None

        self._has_volume = False
        self._ma_windows: list[int] = []
        self._boll_period: Optional[int] = None
        self._macd_params: Optional[tuple] = None
        self._rsi_period: Optional[int] = None
        self._kdj_params: Optional[tuple] = None
        self._custom_line_data: dict = {}

    # ------------------------------------------------------------------
    # 数据加载
    # ------------------------------------------------------------------

    def from_bars(self, bars: list[BarData]):
        """从BarData列表加载数据"""
        records = [
            {
                "datetime": b.datetime,
                "open": b.open_price,
                "high": b.high_price,
                "low": b.low_price,
                "close": b.close_price,
                "volume": b.volume,
            }
            for b in bars
        ]
        self.df = pd.DataFrame(records)
        self.df = self.df.sort_values("datetime").reset_index(drop=True)

        if bars:
            self._interval = bars[0].interval

        return self

    def from_db(self, symbol: str, exchange: Exchange,
                interval: Interval, start, end):
        """从vnpy数据库加载历史K线"""
        from vnpy.trader.database import get_database
        db = get_database()
        bars = db.load_bar_data(symbol, exchange, interval, start, end)
        return self.from_bars(bars)

    # ------------------------------------------------------------------
    # 指标注册
    # ------------------------------------------------------------------

    def add_volume(self):
        """显示成交量"""
        self._has_volume = True
        return self

    def add_ma(self, *windows: int):
        """添加均线，如 .add_ma(5, 10, 20, 60) 或 .add_ma([5, 10, 20, 60])"""
        if len(windows) == 1 and isinstance(windows[0], (list, tuple)):
            windows = tuple(windows[0])
        self._ma_windows = sorted(windows)
        return self

    def add_boll(self, period: int = 20, dev: float = 2.0):
        """添加布林带"""
        self._boll_period = (period, dev)
        return self

    def add_macd(self, fast: int = 12, slow: int = 26, signal: int = 9):
        """添加MACD子图"""
        self._macd_params = (fast, slow, signal)
        return self

    def add_rsi(self, period: int = 14):
        """添加RSI子图"""
        self._rsi_period = period
        return self

    def add_kdj(self, period: int = 9, k_period: int = 3, d_period: int = 3):
        """添加KDJ子图"""
        self._kdj_params = (period, k_period, d_period)
        return self

    def add_custom_lines(self, data: dict):
        """添加自定义策略指标线"""
        self._custom_line_data = data
        return self

    # ------------------------------------------------------------------
    # 计算指标
    # ------------------------------------------------------------------

    def _compute(self):
        """统一计算所有已注册的指标"""
        if self.df is None or self.df.empty:
            raise ValueError("请先通过 from_bars/from_db 加载数据")

        if self._ma_windows:
            calc_ma(self.df, self._ma_windows)

        if self._boll_period:
            calc_boll(self.df, *self._boll_period)

        if self._macd_params:
            calc_macd(self.df, *self._macd_params)

        if self._rsi_period:
            calc_rsi(self.df, self._rsi_period)

        if self._kdj_params:
            calc_kdj(self.df, *self._kdj_params)

        if self._custom_line_data:
            for name, values in self._custom_line_data.items():
                self.df[f"_custom_{name}"] = values

    # ------------------------------------------------------------------
    # 交易标记
    # ------------------------------------------------------------------

    def add_trade_markers(self, line_data: list,
                          point_data: list):
        """添加交易标记（markLine/markPoint 原始数据）"""
        self._mark_line_data = line_data
        self._mark_point_data = point_data
        return self

    # ------------------------------------------------------------------
    # 图表构建
    # ------------------------------------------------------------------

    def _xaxis(self) -> list:
        """返回x轴标签（时间字符串）"""
        if self._interval in {Interval.DAILY, Interval.WEEKLY}:
            return self.df["datetime"].dt.strftime("%Y-%m-%d").tolist()
        return self.df["datetime"].dt.strftime("%Y-%m-%d %H:%M").tolist()

    def _main_chart(self, x_data: list[str], legend_top: str = "2%") -> "Kline":
        df = self.df

        # K线数据: [open, close, low, high]
        kline_data = df[["open", "close", "low", "high"]].values.tolist()

        selected = {}
        if self._boll_period:
            selected["Boll上轨"] = False
            selected["Boll中轨"] = False
            selected["Boll下轨"] = False

        for w in self._ma_windows:
            if w not in (10, 30):
                selected[f"MA{w}"] = False

        kline = (
            Kline()
            .add_xaxis(x_data)
            .add_yaxis(
                "K线",
                kline_data,
                itemstyle_opts=opts.ItemStyleOpts(
                    color=COLOR_UP,
                    color0=COLOR_DOWN,
                    border_color=COLOR_UP,
                    border_color0=COLOR_DOWN,
                ),
            )
            .set_global_opts(
                legend_opts=opts.LegendOpts(
                    is_show=True,
                    pos_top=legend_top,
                    item_width=20,
                    item_height=12,
                    selected_map=selected if selected else None,
                ),
                tooltip_opts=opts.TooltipOpts(
                    trigger="axis",
                    axis_pointer_type="cross",
                    background_color="#333",
                    border_color="#555",
                    textstyle_opts=opts.TextStyleOpts(
                        color="#FFF", font_size=12
                    ),
                ),
                yaxis_opts=opts.AxisOpts(
                    is_scale=True,
                    splitline_opts=opts.SplitLineOpts(is_show=True),
                    splitarea_opts=opts.SplitAreaOpts(
                        is_show=True,
                        areastyle_opts=opts.AreaStyleOpts(opacity=0.05),
                    ),
                ),
                xaxis_opts=opts.AxisOpts(is_scale=True),
            )
        )

        for w in self._ma_windows:
            color = COLOR_MA.get(w, "#878788")
            line = (
                Line()
                .add_xaxis(x_data)
                .add_yaxis(
                    f"MA{w}",
                    df[f"ma{w}"].round(2).tolist(),
                    is_smooth=True,
                    is_symbol_show=False,
                    linestyle_opts=opts.LineStyleOpts(width=1, color=color),
                    label_opts=opts.LabelOpts(is_show=False),
                )
            )
            kline = kline.overlap(line)

        # 布林带（默认隐藏，点击图例显示）
        if self._boll_period:
            for name, col, color, dash in [
                ("Boll上轨", "boll_upper", COLOR_BOLL_UPPER, "dashed"),
                ("Boll中轨", "boll_mid", COLOR_BOLL_MID, "solid"),
                ("Boll下轨", "boll_lower", COLOR_BOLL_LOWER, "dashed"),
            ]:
                line = (
                    Line()
                    .add_xaxis(x_data)
                    .add_yaxis(
                        name,
                        df[col].round(2).tolist(),
                        is_symbol_show=False,
                        linestyle_opts=opts.LineStyleOpts(
                            width=1, color=color, type_=dash,
                        ),
                        label_opts=opts.LabelOpts(is_show=False),
                    )
                )
                kline = kline.overlap(line)

        # 交易标记（仅注入 candlestick series[0]）
        if self._mark_line_data:
            kline.options["series"][0]["markLine"] = {
                "silent": True,
                "symbol": ["none", "none"],
                "label": {"show": False},
                "lineStyle": {
                    "type": "dashed",
                    "width": 1.5,
                },
                "data": self._mark_line_data,
            }
        if self._mark_point_data:
            kline.options["series"][0]["markPoint"] = {
                "data": self._mark_point_data,
                "label": {"show": False},
                "emphasis": {
                    "label": {
                        "show": True,
                        "position": "top",
                        "color": "#FFF",
                        "backgroundColor": "rgba(50,50,50,0.9)",
                        "padding": [4, 8],
                        "borderRadius": 4,
                        "fontSize": 11,
                        "formatter": JsCode("function(params){return params.name;}"),
                    }
                },
            }

        return kline

    def _volume_chart(self, x_data: list[str], xaxis_index: int = 0,
                      legend_top: str = "0%") -> Bar:
        """构建成交量子图"""
        df = self.df
        bar = (
            Bar()
            .add_xaxis(x_data)
            .add_yaxis(
                "成交量",
                df["volume"].tolist(),
                itemstyle_opts=opts.ItemStyleOpts(
                    color=_color_up_down(COLOR_UP, COLOR_DOWN),
                ),
                label_opts=opts.LabelOpts(is_show=False),
            )
            .set_global_opts(
                xaxis_opts=opts.AxisOpts(
                    is_scale=True,
                    grid_index=xaxis_index,
                ),
                yaxis_opts=opts.AxisOpts(
                    is_scale=True,
                    splitline_opts=opts.SplitLineOpts(is_show=True),
                ),
                legend_opts=opts.LegendOpts(is_show=True, pos_top=legend_top),
            )
        )
        return bar

    def _indicators_chart(self, x_data: list[str], xaxis_index: int = 0,
                          legend_top: str = "0%"):
        """构建指标组合子图：MACD + RSI + KDJ

        MACD（柱状图 + DIF/DEA线）为默认内容，RSI/KDJ叠加在同一图上。
        """
        df = self.df
        show_macd = self._macd_params is not None
        show_rsi = self._rsi_period is not None
        show_kdj = self._kdj_params is not None
        show_custom = bool(self._custom_line_data)
        has_right = show_rsi or show_kdj

        selected = {}
        if show_macd:
            selected["MACD"] = False
            selected["DIF"] = False
            selected["DEA"] = False
        if show_rsi:
            selected[f"RSI({self._rsi_period})"] = False
        if show_kdj:
            selected["K"] = False
            selected["D"] = False
            selected["J"] = False
        if show_custom:
            for name in self._custom_line_data:
                selected[name] = True

        # MACD柱状图（左轴）
        if show_macd:
            combined = (
                Bar()
                .add_xaxis(x_data)
                .add_yaxis(
                    "MACD", df["macd"].round(2).tolist(),
                    itemstyle_opts=opts.ItemStyleOpts(
                        color=JsCode(
                            f"function(p){{return p.value >= 0 ? '{COLOR_MACD_BAR_UP}' : '{COLOR_MACD_BAR_DOWN}';}}"
                        ),
                    ),
                    label_opts=opts.LabelOpts(is_show=False),
                )
            )
            # DIF/DEA线
            for name, col, color in [
                ("DIF", "dif", COLOR_DIF),
                ("DEA", "dea", COLOR_DEA),
            ]:
                line = (
                    Line()
                    .add_xaxis(x_data)
                    .add_yaxis(
                        name, df[col].round(2).tolist(),
                        is_symbol_show=False,
                        linestyle_opts=opts.LineStyleOpts(width=1, color=color),
                        label_opts=opts.LabelOpts(is_show=False),
                    )
                )
                combined = combined.overlap(line)
        else:
            combined = Line()
            combined.add_xaxis(x_data)

        # 右轴：RSI / KDJ（0-100 范围）
        if has_right:
            combined.extend_axis(
                yaxis=opts.AxisOpts(
                    type_="value",
                    is_scale=True,
                    position="right",
                    min_=0,
                    max_=100,
                    splitline_opts=opts.SplitLineOpts(is_show=True),
                )
            )

            if show_rsi:
                line_rsi = (
                    Line()
                    .add_xaxis(x_data)
                    .add_yaxis(
                        f"RSI({self._rsi_period})", df["rsi"].round(2).tolist(),
                        yaxis_index=1, is_symbol_show=False,
                        linestyle_opts=opts.LineStyleOpts(
                            width=1.5, color=COLOR_RSI_LINE,
                        ),
                        label_opts=opts.LabelOpts(is_show=False),
                        markline_opts=opts.MarkLineOpts(
                            data=[opts.MarkLineItem(y=70), opts.MarkLineItem(y=30)],
                            linestyle_opts=opts.LineStyleOpts(type_="dashed", color="#666"),
                            symbol="",
                        ),
                    )
                )
                combined = combined.overlap(line_rsi)

            if show_kdj:
                for name, col, color in [
                    ("K", "k", COLOR_K),
                    ("D", "d", COLOR_D),
                    ("J", "j", COLOR_J),
                ]:
                    line = (
                        Line()
                        .add_xaxis(x_data)
                        .add_yaxis(
                            name, df[col].round(2).tolist(),
                            yaxis_index=1, is_symbol_show=False,
                            linestyle_opts=opts.LineStyleOpts(width=1, color=color),
                            label_opts=opts.LabelOpts(is_show=False),
                        )
                    )
                    combined = combined.overlap(line)

        # 自定义策略指标（左轴）
        if show_custom:
            for i, name in enumerate(self._custom_line_data):
                col = f"_custom_{name}"
                if col not in df.columns:
                    continue
                color = CUSTOM_COLORS[i % len(CUSTOM_COLORS)]
                line = (
                    Line()
                    .add_xaxis(x_data)
                    .add_yaxis(
                        name, df[col].round(2).tolist(),
                        is_symbol_show=False,
                        linestyle_opts=opts.LineStyleOpts(width=1, color=color),
                        label_opts=opts.LabelOpts(is_show=False),
                    )
                )
                combined = combined.overlap(line)

        combined.set_global_opts(
            legend_opts=opts.LegendOpts(
                is_show=True, pos_top=legend_top,
                selected_map=selected if selected else None,
            ),
            yaxis_opts=opts.AxisOpts(
                is_scale=True,
                splitline_opts=opts.SplitLineOpts(is_show=True),
            ),
            xaxis_opts=opts.AxisOpts(is_scale=True, grid_index=xaxis_index),
        )
        return combined

    # ------------------------------------------------------------------
    # 渲染与展示
    # ------------------------------------------------------------------

    def _build_grid(self) -> Grid:
        """组装Grid布局

        Legend集中放在页面顶部，每张子图占一行，不重叠。
        """
        self._compute()
        x_data = self._xaxis()
        n = self.df.shape[0]

        show_vol = self._has_volume
        show_macd = self._macd_params is not None
        show_rsi = self._rsi_period is not None
        show_kdj = self._kdj_params is not None
        show_any_indicator = show_macd or show_rsi or show_kdj or bool(self._custom_line_data)

        # 计算图例行数: 每行 3.5%
        legend_rows = 1 + int(show_vol) + int(show_any_indicator)
        legend_area = 2 + legend_rows * 3.5  # 最上方留空 + 每行图例

        # 子图数量
        sub_count = 1 + int(show_vol) + int(show_any_indicator)
        remain_h = 100 - legend_area
        main_h = remain_h * 0.55               # 主图占剩余面积 55%
        sub_h = remain_h * 0.45 / max(sub_count - 1, 1)  # 子图均分剩余 45%

        grid = Grid(
            init_opts=opts.InitOpts(
                width=self.width,
                height=self.height,
                animation_opts=opts.AnimationOpts(animation=False),
            )
        )

        # 数据缩放分组：所有子图共用一个x轴索引
        xaxis_indices = list(range(sub_count))
        sub_idx = 0
        legend_idx = 1  # 第0行是K线图例，从legend_idx=1开始

        # 主图图例行号 = 0
        main_chart = self._main_chart(x_data, legend_top="2%")
        grid.add(
            main_chart,
            grid_opts=opts.GridOpts(
                pos_left="3%", pos_right="3%",
                pos_top=f"{legend_area}%",
                pos_bottom=f"{100 - legend_area - main_h}%",
            ),
        )

        bottom = legend_area + main_h
        idx = 1

        # Volume
        if show_vol:
            sub_bottom = bottom + sub_h
            cell_top = bottom
            vol_chart = self._volume_chart(
                x_data, xaxis_index=idx,
                legend_top=f"{2 + legend_idx * 3.5}%",
            )
            vol_chart.set_global_opts(
                datazoom_opts=self._datazoom_opts(xaxis_indices, n),
                xaxis_opts=opts.AxisOpts(
                    is_scale=True,
                    grid_index=idx,
                    axislabel_opts=opts.LabelOpts(is_show=(sub_count <= 2)),
                ),
            )
            grid.add(
                vol_chart,
                grid_opts=opts.GridOpts(
                    pos_left="3%", pos_right="3%",
                    pos_top=f"{cell_top}%",
                    pos_bottom=f"{100 - sub_bottom}%",
                ),
            )
            bottom = sub_bottom
            idx += 1
            legend_idx += 1

        # 指标组合子图（布林带 + MACD + RSI + KDJ 合一）
        if show_any_indicator:
            sub_bottom = bottom + sub_h
            cell_top = bottom
            ind_chart = self._indicators_chart(
                x_data, xaxis_index=idx,
                legend_top=f"{2 + legend_idx * 3.5}%",
            )
            ind_chart.set_global_opts(
                datazoom_opts=self._datazoom_opts(xaxis_indices, n),
                xaxis_opts=opts.AxisOpts(
                    is_scale=True,
                    grid_index=idx,
                    axislabel_opts=opts.LabelOpts(is_show=(idx == sub_count - 1)),
                ),
            )
            grid.add(
                ind_chart,
                grid_opts=opts.GridOpts(
                    pos_left="3%", pos_right="3%",
                    pos_top=f"{cell_top}%",
                    pos_bottom=f"{100 - sub_bottom}%",
                ),
            )
            bottom = sub_bottom
            idx += 1
            legend_idx += 1

        return grid

    def _datazoom_opts(self, xaxis_indices: list[int], data_length: int):
        """生成同步的DataZoom配置"""
        range_end = 100 if data_length <= 200 else min(100, 200 / data_length * 100)
        return [
            opts.DataZoomOpts(
                is_show=True,
                type_="slider",
                xaxis_index=xaxis_indices,
                pos_bottom="-2%",
                range_start=0,
                range_end=range_end,
            ),
            opts.DataZoomOpts(
                is_show=False,
                type_="inside",
                xaxis_index=xaxis_indices,
            ),
        ]

    def render(self, path: str = "kline.html"):
        """渲染并保存为HTML文件"""
        grid = self._build_grid()
        grid.render(path)
        return self

    def render_html(self) -> str:
        """返回HTML字符串"""
        grid = self._build_grid()
        return grid.render_embed()

    def show(self, path: str = "kline.html"):
        """渲染并在浏览器中打开"""
        self.render(path)
        webbrowser.open(path)
        return self
