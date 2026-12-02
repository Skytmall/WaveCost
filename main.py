import sys
import math
import pandas as pd

from PyQt6.QtCore import (
    QDate,
    QThread,
    pyqtSignal,
)

from PyQt6.QtGui import QColor

from PyQt6.QtWidgets import (
    QColorDialog,
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QComboBox,
    QDateEdit,
    QMessageBox,
    QCheckBox,
)

from lightweight_charts.widgets import QtChart

from market_data import load_market_data
from wave_cost import calculate_wave_cost


class MarketDataWorker(QThread):

    loaded = pyqtSignal(str, object)
    failed = pyqtSignal(str)

    def __init__(self, symbol, years):

        super().__init__()

        self.symbol = symbol
        self.years = years

    def run(self):

        try:

            ticker, data = load_market_data(
                self.symbol,
                self.years,
            )

            self.loaded.emit(ticker, data)

        except Exception as exc:

            self.failed.emit(str(exc))


class MainWindow(QMainWindow):

    def __init__(self):

        super().__init__()

        self.setWindowTitle("WaveCost 波段成本分析")

        self.resize(1450, 850)

        self.data = pd.DataFrame()
        self.symbol = ""
        self.anchor_type = "high"
        self.anchors = {}

        self.anchor_config = {
            "high": {
                "label": "高點",
                "name": "AVWAP_HIGH",
                "color": "#F59E0B",
                "position": "above",
                "shape": "arrow_down",
            },
            "low": {
                "label": "低點",
                "name": "AVWAP_LOW",
                "color": "#38BDF8",
                "position": "below",
                "shape": "arrow_up",
            },
        }

        self.worker = None

        self.build_ui()
        self.build_chart()
        self.clear_anchor()
        self.clear_anchor()
        self.clear_anchor()

    # ======================================
    # GUI
    # ======================================

    def build_ui(self):

        self.container = QWidget(self)
        self.setCentralWidget(self.container)

        self.layout = QVBoxLayout(self.container)

        market_bar = QHBoxLayout()

        self.symbol_input = QLineEdit("2330")
        self.symbol_input.setFixedWidth(130)
        self.symbol_input.setPlaceholderText("股票代碼")

        self.period_input = QComboBox()

        for years in [1, 3, 5, 10]:

            self.period_input.addItem(
                f"{years} 年",
                years,
            )

        self.period_input.setCurrentIndex(2)

        self.load_button = QPushButton("載入行情")

        self.load_button.clicked.connect(
            self.load_data
        )

        self.symbol_input.returnPressed.connect(
            self.load_data
        )

        self.market_label = QLabel("尚未載入行情")

        market_bar.addWidget(QLabel("股票代碼"))
        market_bar.addWidget(self.symbol_input)
        market_bar.addWidget(QLabel("歷史期間"))
        market_bar.addWidget(self.period_input)
        market_bar.addWidget(self.load_button)
        market_bar.addWidget(self.market_label)
        market_bar.addStretch()

        self.layout.addLayout(market_bar)

        anchor_bar = QHBoxLayout()

        self.high_button = QPushButton("選取高點")
        self.high_button.setCheckable(True)
        self.high_button.setChecked(True)

        self.low_button = QPushButton("選取低點")
        self.low_button.setCheckable(True)

        self.high_button.clicked.connect(
            lambda checked: self.select_anchor_mode("high")
        )

        self.low_button.clicked.connect(
            lambda checked: self.select_anchor_mode("low")
        )

        self.high_button.setStyleSheet(
            "QPushButton:checked {"
            "background-color: #D97706;"
            "color: white;"
            "font-weight: bold;"
            "}"
        )

        self.low_button.setStyleSheet(
            "QPushButton:checked {"
            "background-color: #0284C7;"
            "color: white;"
            "font-weight: bold;"
            "}"
        )

        self.click_enabled = QCheckBox(
            "圖上點選起點"
        )

        self.click_enabled.setChecked(True)

        self.date_input = QDateEdit(
            QDate.currentDate()
        )

        self.date_input.setDisplayFormat(
            "yyyy-MM-dd"
        )

        self.date_input.setCalendarPopup(True)

        self.apply_button = QPushButton("套用日期")

        self.apply_button.clicked.connect(
            self.apply_date
        )

        self.clear_button = QPushButton(
            "清除成本線"
        )

        self.clear_button.clicked.connect(
            self.clear_anchor
        )

        anchor_bar.addWidget(QLabel("選取模式"))
        anchor_bar.addWidget(self.high_button)
        anchor_bar.addWidget(self.low_button)
        anchor_bar.addWidget(self.click_enabled)
        anchor_bar.addWidget(QLabel("起始日期"))
        anchor_bar.addWidget(self.date_input)
        anchor_bar.addWidget(self.apply_button)
        anchor_bar.addWidget(self.clear_button)
        anchor_bar.addStretch()

        self.layout.addLayout(anchor_bar)

        basis_bar = QHBoxLayout()

        self.price_basis_inputs = {}

        basis_options = [
            ("開盤價（O）", "open"),
            ("最高價（H）", "high"),
            ("最低價（L）", "low"),
            ("收盤價（C）", "close"),
            ("HLC3", "typical"),
            ("OHLC4", "ohlc4"),
        ]

        for key, label in [
            ("high", "高點成本計價"),
            ("low", "低點成本計價"),
        ]:

            combo = QComboBox()

            for text, value in basis_options:

                combo.addItem(text, value)

            # 保留原本 HLC3 計價方式
            combo.setCurrentIndex(
                combo.findData("typical")
            )

            combo.setMinimumWidth(140)

            self.price_basis_inputs[key] = combo

            basis_bar.addWidget(QLabel(label))
            basis_bar.addWidget(combo)

            combo.currentIndexChanged.connect(
                lambda index, k=key:
                    self.on_price_basis_changed(k)
            )

        basis_bar.addStretch()

        self.layout.addLayout(basis_bar)

        color_bar = QHBoxLayout()

        self.color_buttons = {}

        for key, label in [
            ("high", "高點成本線"),
            ("low", "低點成本線"),
        ]:

            button = QPushButton()

            button.setMinimumWidth(110)

            self.color_buttons[key] = button

            self.refresh_color_button(key)

            button.clicked.connect(
                lambda checked=False, k=key:
                    self.choose_line_color(k)
            )

            color_bar.addWidget(QLabel(label))
            color_bar.addWidget(button)

        color_bar.addStretch()

        self.layout.addLayout(color_bar)

        self.result_label = QLabel(
            "請先載入行情，再選取波段起點。"
        )

        self.result_label.setStyleSheet(
            "font-size: 14px;"
            "font-weight: bold;"
            "padding: 8px;"
        )

        self.result_label.setWordWrap(True)
        self.layout.addWidget(self.result_label)

    # ======================================
    # Lightweight Charts
    # ======================================

    def build_chart(self):

        self.chart = QtChart(self.container)

        self.chart.layout(
            background_color="#111827",
            text_color="#D1D5DB",
            font_size=12,
        )

        self.chart.candle_style(
            up_color="#EF5350",
            down_color="#26A69A",
            border_up_color="#EF5350",
            border_down_color="#26A69A",
            wick_up_color="#EF5350",
            wick_down_color="#26A69A",
        )

        self.chart.volume_config(
            scale_margin_top=0.80,
            scale_margin_bottom=0.01,
            up_color="rgba(239,83,80,0.55)",
            down_color="rgba(38,166,154,0.55)",
        )

        self.chart.legend(visible=True)

        self.chart.events.click += self.on_chart_click

        self.cost_lines = {}

        for key, config in self.anchor_config.items():

            self.cost_lines[key] = self.chart.create_line(
                name=config["name"],
                color=config["color"],
                width=2,
                price_line=False,
                price_label=True,
            )

        self.layout.addWidget(
            self.chart.get_webview(),
            1,
        )

    # ======================================
    # 行情載入
    # ======================================

    def load_data(self):

        if self.worker and self.worker.isRunning():
            return

        symbol = self.symbol_input.text().strip()

        years = self.period_input.currentData()

        if not symbol:

            self.show_error("請輸入股票代碼")

            return

        self.load_button.setEnabled(False)
        self.apply_button.setEnabled(False)
        self.clear_button.setEnabled(False)

        self.market_label.setText(
            "正在下載行情..."
        )

        self.worker = MarketDataWorker(
            symbol,
            years,
        )

        self.worker.loaded.connect(
            self.on_data_loaded
        )

        self.worker.failed.connect(
            self.on_data_failed
        )

        self.worker.finished.connect(
            self.on_load_finished
        )

        self.worker.start()

    def on_load_finished(self):

        self.load_button.setEnabled(True)
        self.apply_button.setEnabled(True)
        self.clear_button.setEnabled(True)

    def on_data_failed(self, message):

        if self.symbol:

            self.market_label.setText(
                f"下載失敗，保留 {self.symbol} 原行情"
            )

        else:

            self.market_label.setText("下載失敗")

        self.show_error(message)

    def on_data_loaded(self, symbol, data):

        self.clear_anchor()

        self.symbol = symbol
        self.data = data

        self.chart.set(data.copy())

        first = data.iloc[0]["time"]
        last = data.iloc[-1]["time"]

        self.date_input.setDateRange(
            self.to_qdate(first),
            self.to_qdate(last),
        )

        self.date_input.setDate(
            self.to_qdate(last)
        )

        self.market_label.setText(
            f"{symbol} | "
            f"{first:%Y-%m-%d} 至 {last:%Y-%m-%d} | "
            f"{len(data):,} 根日 K"
        )

        self.result_label.setText(
            "請點選 K 線高點、低點，"
            "或手動輸入起始日期。"
        )

        self.chart.fit()

    @staticmethod
    def to_qdate(timestamp):

        timestamp = pd.Timestamp(timestamp)

        return QDate(
            timestamp.year,
            timestamp.month,
            timestamp.day,
        )

    # ======================================
    # 圖表點選
    # ======================================

    def select_anchor_mode(self, anchor_type):

        self.anchor_type = anchor_type

        self.high_button.setChecked(
            anchor_type == "high"
        )

        self.low_button.setChecked(
            anchor_type == "low"
        )

        self.click_enabled.setChecked(True)

        if anchor_type in self.anchors:

            date = self.anchors[anchor_type]["date"]

            self.date_input.setDate(
                self.to_qdate(date)
            )


    def on_chart_click(self, chart, time, price):

        if not self.click_enabled.isChecked():
            return

        if self.worker and self.worker.isRunning():
            return

        if self.data.empty or time is None:
            return

        try:

            date = pd.to_datetime(
                float(time),
                unit="s",
                utc=True,
            ).tz_localize(None).normalize()

        except (ValueError, TypeError, OverflowError):

            try:

                date = pd.Timestamp(time)

                if date.tzinfo is not None:
                    date = date.tz_localize(None)

                date = date.normalize()

            except Exception:
                return

        if not self.data["time"].eq(date).any():
            return

        self.set_anchor(
            date,
            self.anchor_type,
        )

    def apply_date(self):

        if self.data.empty:

            self.show_error("請先載入行情")

            return

        date = pd.Timestamp(
            self.date_input.date().toString(
                "yyyy-MM-dd"
            )
        )

        if not self.data["time"].eq(date).any():

            self.show_error(
                f"{date:%Y-%m-%d} 沒有交易資料"
            )

            return

        self.set_anchor(
            date,
            self.anchor_type,
        )

    def on_price_basis_changed(self, anchor_type):

        if self.data.empty:
            return

        if anchor_type not in self.anchors:
            return

        original_date = self.date_input.date()

        anchor_date = self.anchors[anchor_type]["date"]

        self.set_anchor(
            anchor_date,
            anchor_type,
        )

        # 避免修改另一條線時改變目前日期欄位
        if anchor_type != self.anchor_type:

            self.date_input.setDate(original_date)


    def refresh_color_button(self, anchor_type):

        color = self.anchor_config[
            anchor_type
        ]["color"]

        button = self.color_buttons[anchor_type]

        qcolor = QColor(color)

        foreground = (
            "#000000"
            if qcolor.lightness() > 150
            else "#FFFFFF"
        )

        button.setText(color.upper())

        button.setStyleSheet(
            f"background-color: {color};"
            f"color: {foreground};"
            "font-weight: bold;"
            "border: 1px solid #888888;"
            "border-radius: 4px;"
            "padding: 5px;"
        )


    def choose_line_color(self, anchor_type):

        config = self.anchor_config[anchor_type]

        color = QColorDialog.getColor(
            QColor(config["color"]),
            self,
            f"選擇{config['label']}成本線顏色",
        )

        if not color.isValid():
            return

        new_color = color.name().upper()

        if new_color == config["color"].upper():
            return

        line = self.cost_lines[anchor_type]

        # 直接修改原本的線條，不建立新物件
        line.run_script(f"""
            ;(() => {{
                const series = {line.id}.series;
                const color = '{new_color}';

                series.applyOptions({{
                    color: color
                }});

                // 同步更新圖例顏色
                const legend = {self.chart.id}.legend;

                const item = legend._lines.find(
                    entry => entry.series === series
                );

                if (item) {{
                    item.solid = color;

                    const swatch =
                        item.div.querySelector('span');

                    if (swatch) {{
                        swatch.style.color = color;
                    }}
                }}
            }})();
        """)

        # 同步 Python 端的顏色設定
        line.color = new_color

        config["color"] = new_color

        self.refresh_color_button(anchor_type)
        self.refresh_anchor_markers()
        self.refresh_anchor_summary()

    def set_anchor(self, date, anchor_type):

        try:

            config = self.anchor_config[anchor_type]

            basis_input = self.price_basis_inputs[
                anchor_type
            ]

            price_basis = basis_input.currentData()

            result = calculate_wave_cost(
                self.data,
                date,
                price_basis=price_basis,
            )

            valid = result.dropna(
                subset=["AVWAP"]
            )

            if valid.empty:

                raise ValueError(
                    "選定期間沒有有效成交量"
                )

            row = result.iloc[0]
            latest = valid.iloc[-1]

            anchor_price = float(
                row[anchor_type]
            )

            cost = float(latest["AVWAP"])

            close = float(
                self.data.iloc[-1]["close"]
            )

            deviation = (
                close / cost - 1
            ) * 100

            line_data = valid[
                ["time", "AVWAP"]
            ].copy()

            line_data = line_data.rename(
                columns={
                    "AVWAP": config["name"]
                }
            )

            # 只更新目前選定的成本線
            self.cost_lines[anchor_type].set(
                line_data
            )

            # 分別儲存高低點資料
            self.anchors[anchor_type] = {
                "date": pd.Timestamp(date),
                "price": anchor_price,
                "cost": cost,
                "close": close,
                "deviation": deviation,
                "days": len(result),
                "price_basis": price_basis,
                "basis_label": basis_input.currentText(),
            }

            self.date_input.setDate(
                self.to_qdate(date)
            )

            self.refresh_anchor_markers()
            self.refresh_anchor_summary()

        except Exception as exc:

            self.show_error(str(exc))


    def refresh_anchor_markers(self):

        self.chart.clear_markers()

        ordered = sorted(
            self.anchors.items(),
            key=lambda item: item[1]["date"],
        )

        for key, anchor in ordered:

            config = self.anchor_config[key]

            self.chart.marker(
                time=anchor["date"].tz_localize("UTC"),
                position=config["position"],
                shape=config["shape"],
                color=config["color"],
                text=f"波段{config['label']}",
            )


    def refresh_anchor_summary(self):

        lines = []

        for key in ["high", "low"]:

            config = self.anchor_config[key]

            if key not in self.anchors:

                lines.append(
                    f"<span style='color:{config['color']}'>"
                    f"{config['label']}成本</span>：尚未指定"
                )

                continue

            anchor = self.anchors[key]

            lines.append(
                f"<span style='color:{config['color']}'>"
                f"{config['label']}成本</span>"
                f"　|　計價：{anchor['basis_label']}"
                f"　|　日期：{anchor['date']:%Y-%m-%d}"
                f"　|　起點價格：{anchor['price']:,.2f}"
                f"　|　波段成本：{anchor['cost']:,.2f}"
                f"　|　最新收盤：{anchor['close']:,.2f}"
                f"　|　成本乖離：{anchor['deviation']:+.2f}%"
                f"　|　交易日：{anchor['days']:,}"
            )

        self.result_label.setText(
            "<br>".join(lines)
        )

    def clear_anchor(self):

        for key, line in self.cost_lines.items():

            # 清空既有線條的資料
            # 不刪除線條物件
            line.run_script(
                f"{line.id}.series.setData([]);"
            )

            line.data = pd.DataFrame()
            line._last_bar = None

            config = self.anchor_config[key]

            color = config["color"]

            line.run_script(f"""
                ;(() => {{
                    const series = {line.id}.series;

                    const legend =
                        {self.chart.id}.legend;

                    const item = legend._lines.find(
                        entry => entry.series === series
                    );

                    if (item) {{
                        item.solid = '{color}';

                        const swatch =
                            document.createElement('span');

                        swatch.style.color = '{color}';
                        swatch.textContent = '▨';

                        item.div.replaceChildren(
                            swatch,
                            document.createTextNode(
                                '    ' + item.name + ' : —'
                            )
                        );
                    }}
                }})();
            """)

        self.chart.clear_markers()

        self.anchors.clear()

        self.refresh_anchor_summary()

    def show_error(self, message):

        QMessageBox.warning(
            self,
            "提示",
            message,
        )

    def closeEvent(self, event):

        if self.worker and self.worker.isRunning():

            self.show_error(
                "行情仍在下載中，請在下載完成後關閉。"
            )

            event.ignore()

            return

        event.accept()


if __name__ == "__main__":

    app = QApplication(sys.argv)

    window = MainWindow()

    window.show()

    sys.exit(app.exec())
