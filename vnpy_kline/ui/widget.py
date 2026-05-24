import os
import tempfile
from datetime import datetime, timedelta

from vnpy.trader.ui import QtWidgets, QtCore, QtGui

from ..base import APP_NAME, INTERVALS
from ..engine import KLineEngine

try:
    from PySide6.QtWebEngineWidgets import QWebEngineView
    try:
        from PySide6.QtWebEngineCore import QWebEngineSettings
    except ImportError:
        from PySide6.QtWebEngineWidgets import QWebEngineSettings
    HAS_WEBENGINE = True
except ImportError:
    HAS_WEBENGINE = False


class KLineWidget(QtWidgets.QWidget):
    def __init__(self, main_engine, event_engine):
        super().__init__()
        self.main_engine = main_engine
        self.event_engine = event_engine
        self.engine: KLineEngine = main_engine.get_engine(APP_NAME)

        self._html_path: str = ""
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("K线图表")
        layout = QtWidgets.QVBoxLayout(self)

        ctrl = QtWidgets.QHBoxLayout()

        ctrl.addWidget(QtWidgets.QLabel("合约:"))
        self.symbol_edit = QtWidgets.QLineEdit("IF888.CFFEX")
        self.symbol_edit.setPlaceholderText("如 IF888.CFFEX")
        ctrl.addWidget(self.symbol_edit)

        ctrl.addWidget(QtWidgets.QLabel("周期:"))
        self.interval_combo = QtWidgets.QComboBox()
        for name, _, _ in INTERVALS:
            self.interval_combo.addItem(name)
        ctrl.addWidget(self.interval_combo)

        now = datetime.now()
        self.start_edit = QtWidgets.QDateEdit(
            (now - timedelta(days=30)).date()
        )
        self.start_edit.setCalendarPopup(True)
        ctrl.addWidget(QtWidgets.QLabel("开始:"))
        ctrl.addWidget(self.start_edit)

        self.end_edit = QtWidgets.QDateEdit(now.date())
        self.end_edit.setCalendarPopup(True)
        ctrl.addWidget(QtWidgets.QLabel("结束:"))
        ctrl.addWidget(self.end_edit)

        self.draw_btn = QtWidgets.QPushButton("绘制")
        self.draw_btn.clicked.connect(self.draw_chart)
        ctrl.addWidget(self.draw_btn)

        layout.addLayout(ctrl)

        if HAS_WEBENGINE:
            self.browser = QWebEngineView()
            settings = self.browser.settings()
            settings.setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls, True)
            settings.setAttribute(QWebEngineSettings.JavascriptEnabled, True)
            layout.addWidget(self.browser, 1)
        else:
            self.browser = QtWidgets.QLabel(
                "QWebEngineView 不可用，点击\"绘制\"后在浏览器中打开"
            )
            self.browser.setAlignment(QtCore.Qt.AlignCenter)
            layout.addWidget(self.browser, 1)

    def draw_chart(self):
        vt_symbol = self.symbol_edit.text().strip()
        if "." not in vt_symbol:
            QtWidgets.QMessageBox.warning(self, "错误", "请输入有效合约代码，如 IF888.CFFEX")
            return

        symbol, exchange_str = vt_symbol.split(".", 1)
        idx = self.interval_combo.currentIndex()
        display_name, interval_type, window = INTERVALS[idx]

        start = self.start_edit.date().toPython()
        end = self.end_edit.date().toPython()
        end = datetime(end.year, end.month, end.day, 23, 59, 59)

        self.draw_btn.setEnabled(False)
        self.draw_btn.setText("加载中...")
        QtWidgets.QApplication.processEvents()

        try:
            self.engine.query_history_sync(
                symbol, exchange_str, interval_type, window, start, end,
                self.on_history_loaded,
            )
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "错误", str(e))
            self.draw_btn.setEnabled(True)
            self.draw_btn.setText("绘制")

    def on_history_loaded(self, bars):
        self.draw_btn.setEnabled(True)
        self.draw_btn.setText("绘制")

        if not bars:
            QtWidgets.QMessageBox.information(self, "提示", "未查询到数据")
            return

        idx = self.interval_combo.currentIndex()
        display_name, interval_type, window = INTERVALS[idx]

        from vnpy_kline import KLineChart

        chart = KLineChart(title=f"{self.symbol_edit.text()} {display_name}")
        chart.from_bars(bars)
        chart.add_volume()
        chart.add_ma(5, 10, 20, 30, 60)
        chart.add_boll()
        chart.add_macd()
        chart.add_rsi()
        chart.add_kdj()

        html_file = os.path.join(tempfile.gettempdir(), f"vnpy_kline_{os.getpid()}.html")
        chart.render(html_file)
        self._html_path = html_file

        if HAS_WEBENGINE:
            self.browser.load(QtCore.QUrl.fromLocalFile(html_file))
        else:
            import webbrowser
            webbrowser.open(html_file)

    def closeEvent(self, event):
        if self._html_path and os.path.exists(self._html_path):
            try:
                os.remove(self._html_path)
            except OSError:
                pass
        super().closeEvent(event)
