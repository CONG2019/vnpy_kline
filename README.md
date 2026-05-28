# vnpy_kline

K线图表插件 for VeighNa (vnpy)，基于 pyecharts/ECharts 渲染。

## 特性

- 基于 pyecharts 的交互式 K 线图表，支持缩放、平移、十字光标
- 成交量、MA、BOLL、MACD、RSI、KDJ 等常用技术指标
- **自定义技术指标叠加**：策略可输出自定义指标（如自定义均线、信号线等）到图表副图
- **交易标记**：成交记录以 markLine/markPoint 标注在 K 线上，盈利/亏损用红/绿虚线区分，开平仓用三角标记
- **图例显隐控制**：各指标默认显隐状态可配置，用户点击图例切换

### 默认图例状态

| 系列 | 默认显示 |
|------|---------|
| K 线 | ✅ |
| 成交量 | ✅ |
| MA10 / MA30 | ✅ |
| MA5 / MA20 / MA60 | ❌ |
| BOLL 上下轨 | ❌ |
| MACD / DIF / DEA | ❌ |
| RSI | ❌ |
| KDJ | ❌ |
| 自定义指标 | ✅ |

## 安装

```bash
pip install -e .
```

依赖：`vnpy>=4.0.0`, `pyecharts>=2.0.0`
