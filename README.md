# vnpy_kline

基于 pyecharts 的 vnpy K线图表插件，支持自定义周期合成、浏览器内嵌显示。

## 安装

```bash
cd vnpy_kline/
pip install .
```

## 使用

在 `run.py` 中添加：

```python
from vnpy_kline import KLineApp
main_engine.add_app(KLineApp)
```

启动 vnpy 后在菜单栏中点击 **K线图表** 打开。

### 独立使用 KLineChart

```python
from vnpy_kline import KLineChart

chart = KLineChart(title="IF888 15分钟")
chart.from_db(symbol="IF888", exchange=Exchange.CFFEX,
              interval=Interval.MINUTE,
              start=datetime(2024, 1, 1), end=datetime(2024, 6, 1))
chart.add_ma(5, 10, 20, 60)
chart.add_boll()
chart.add_macd()
chart.add_rsi()
chart.add_kdj()
chart.show()
```

## 支持周期

| 周期 | 数据来源 |
|------|----------|
| 1分钟 | 数据库原生 `Interval.MINUTE` |
| 5/15/30分钟 | 从1分钟K线合成 |
| 60分钟 | 优先 `Interval.HOUR`，无数据则从1分钟合成 |
| 2/4小时 | 从1分钟K线合成 |
| 1日 | 优先 `Interval.DAILY`，无数据则从1分钟合成 |
| 1周 | 优先 `Interval.WEEKLY`，无数据则从1分钟合成 |
| 1月 | 从1分钟K线合成 |

## 功能

- 品种/周期/日期范围选择
- 自动合成非原生K线周期（5分、15分、30分、2小时、4小时、月线）
- 支持布林带、MACD、RSI、KDJ 等指标（点击图例切换显示）
- QWebEngineView 内嵌显示，回退到浏览器打开

## 依赖

- `vnpy>=4.0.0`
- `pyecharts>=2.0.0`
- `PySide6`（可选，内嵌图表需要 `QtWebEngineWidgets`）
