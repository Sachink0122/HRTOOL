# acs_app/charts/bar_chart.py
from typing import List, Tuple
from PyQt5.QtWidgets import QWidget, QVBoxLayout
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure


class BarChartWidget(QWidget):
    """
    Simple reusable bar chart.
    Usage:
        chart = BarChartWidget(parent)
        chart.plot([("Ahmedabad", 12), ("Vadodara", 6)], title="Top Locations")
    """
    def __init__(self, parent=None, figsize=(6, 3.2), dpi=120):
        super().__init__(parent)
        self.figure = Figure(figsize=figsize, dpi=dpi, tight_layout=True)
        self.canvas = FigureCanvas(self.figure)
        self.ax = self.figure.add_subplot(111)

        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.canvas)

        # default empty state
        self.plot([])

    def plot(self, data: List[Tuple[str, float]], title: str = ""):
        """
        data: list of (label, value)
        """
        self.ax.clear()
        labels = [str(k) for k, _ in data]
        values = [float(v or 0) for _, v in data]

        if not labels:
            labels = ["No data"]
            values = [0]

        bars = self.ax.bar(range(len(values)), values)
        self.ax.set_xticks(range(len(labels)))
        self.ax.set_xticklabels(labels, rotation=30, ha="right")
        self.ax.set_ylabel("Count")
        if title:
            self.ax.set_title(title)

        # value labels on top
        for rect, val in zip(bars, values):
            h = rect.get_height()
            self.ax.text(rect.get_x() + rect.get_width() / 2.0, h,
                         f"{val:.0f}", ha="center", va="bottom", fontsize=8)

        self.figure.tight_layout()
        self.canvas.draw()

    def save_png(self, path: str, dpi: int = 200):
        """Export current chart to PNG (used by Print/Export features)."""
        self.figure.savefig(path, dpi=dpi, bbox_inches="tight")
