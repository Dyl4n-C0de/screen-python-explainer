"""Main UI: region pick, live loop, raw / cleaned / explanation panels."""

from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets

from app.core import capture, classify, cleanup, code_extract, explain, ocr, realtime
from app.gui.region_selector import RegionSelector


class LiveCaptureWorker(QtCore.QThread):
    """Capture every `interval_ms`, OCR, extract code; re-explain only when text meaningfully changes."""

    raw_received = QtCore.Signal(str)
    full_update = QtCore.Signal(str, str, str)
    failed = QtCore.Signal(str)

    def __init__(self, rect: QtCore.QRect, interval_ms: int = 1000, parent: QtCore.QObject | None = None):
        super().__init__(parent)
        self._rect = rect
        self._interval_ms = interval_ms
        self._stop = False
        self._prev_compare = ""

    def stop(self) -> None:
        self._stop = True

    def run(self) -> None:
        x, y, w, h = capture.region_tuple(self._rect)
        while not self._stop:
            try:
                img = capture.capture_region(x, y, w, h)
                img = cleanup.preprocess_for_ocr(img)
                raw = ocr.image_to_text(img)
                cleaned = code_extract.extract_python_block(raw)
                basis = cleaned if cleaned.strip() else raw
                if realtime.should_skip_reexplain(self._prev_compare, basis, threshold=0.95):
                    self.raw_received.emit(raw)
                else:
                    self._prev_compare = basis
                    result = explain.explain_visible_python(basis)
                    body = explain.format_explain_markdown(result)
                    self.full_update.emit(raw, cleaned if cleaned.strip() else basis, body)
            except Exception as e:  # noqa: BLE001
                self.failed.emit(str(e))
            self.msleep(self._interval_ms)


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Screen Python — Live")
        self.resize(1100, 720)

        self._region: QtCore.QRect | None = None
        self._worker: LiveCaptureWorker | None = None
        self._region_selector: RegionSelector | None = None

        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        layout = QtWidgets.QVBoxLayout(central)

        bar = QtWidgets.QHBoxLayout()
        self._btn_region = QtWidgets.QPushButton("Select region…")
        self._btn_start = QtWidgets.QPushButton("Start live")
        self._btn_stop = QtWidgets.QPushButton("Stop")
        self._btn_stop.setEnabled(False)
        self._lbl_region = QtWidgets.QLabel("Region: (none)")
        bar.addWidget(self._btn_region)
        bar.addWidget(self._btn_start)
        bar.addWidget(self._btn_stop)
        bar.addStretch()
        bar.addWidget(self._lbl_region)
        layout.addLayout(bar)

        splitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
        self._raw = QtWidgets.QPlainTextEdit()
        self._raw.setPlaceholderText("Raw OCR…")
        self._raw.setReadOnly(True)
        self._clean = QtWidgets.QPlainTextEdit()
        self._clean.setPlaceholderText("Extracted Python-like block…")
        self._clean.setReadOnly(True)
        self._explain = QtWidgets.QPlainTextEdit()
        self._explain.setPlaceholderText("Line-by-line notes and issues…")
        self._explain.setReadOnly(True)
        splitter.addWidget(self._wrap("Raw OCR", self._raw))
        splitter.addWidget(self._wrap("Cleaned code", self._clean))
        splitter.addWidget(self._wrap("Explanation", self._explain))
        splitter.setSizes([340, 340, 380])
        layout.addWidget(splitter)

        status = QtWidgets.QLabel("Idle — select a region, then Start live.")
        status.setWordWrap(True)
        layout.addWidget(status)
        self._status = status

        self._btn_region.clicked.connect(self._pick_region)
        self._btn_start.clicked.connect(self._start_live)
        self._btn_stop.clicked.connect(self._stop_live)

    def _wrap(self, title: str, w: QtWidgets.QWidget) -> QtWidgets.QWidget:
        box = QtWidgets.QGroupBox(title)
        l = QtWidgets.QVBoxLayout(box)
        l.addWidget(w)
        return box

    def _pick_region(self) -> None:
        if self._worker and self._worker.isRunning():
            QtWidgets.QMessageBox.information(self, "Live", "Stop live capture before changing the region.")
            return
        if self._region_selector is not None:
            self._region_selector.close()
        sel = RegionSelector()
        self._region_selector = sel
        sel.destroyed.connect(lambda: self._clear_region_selector_ref(sel))
        sel.regionSelected.connect(self._on_region)
        sel.cancelled.connect(self._on_region_cancelled)
        sel.show()
        sel.raise_()
        sel.activateWindow()

    def _clear_region_selector_ref(self, sel: RegionSelector) -> None:
        if self._region_selector is sel:
            self._region_selector = None

    def _on_region_cancelled(self) -> None:
        self._status.setText("Region selection cancelled.")

    def _on_region(self, rect: QtCore.QRect) -> None:
        self._region = rect
        self._lbl_region.setText(f"Region: {rect.x()}, {rect.y()}  {rect.width()}×{rect.height()}")
        self._status.setText("Region set. Click Start live.")

    def _start_live(self) -> None:
        if self._region is None or self._region.width() < 2 or self._region.height() < 2:
            QtWidgets.QMessageBox.warning(self, "Region", "Select a screen region first.")
            return
        if self._worker and self._worker.isRunning():
            return
        self._worker = LiveCaptureWorker(self._region, interval_ms=1000, parent=self)
        self._worker.raw_received.connect(self._on_raw_only)
        self._worker.full_update.connect(self._on_full)
        self._worker.failed.connect(self._on_fail)
        self._worker.start()
        self._btn_start.setEnabled(False)
        self._btn_stop.setEnabled(True)
        self._btn_region.setEnabled(False)
        self._status.setText("Live — updating every 1s (explanation only when text changes ~5%).")

    def _stop_live(self) -> None:
        if self._worker:
            self._worker.stop()
            self._worker.wait(3000)
            self._worker = None
        self._btn_start.setEnabled(True)
        self._btn_stop.setEnabled(False)
        self._btn_region.setEnabled(True)
        self._status.setText("Stopped.")

    def _on_raw_only(self, raw: str) -> None:
        self._raw.setPlainText(raw)
        self._status.setText("Live — OCR updated; explanation unchanged (≥95% similar).")

    def _on_full(self, raw: str, cleaned: str, explanation: str) -> None:
        self._raw.setPlainText(raw)
        self._clean.setPlainText(cleaned)
        self._explain.setPlainText(explanation)
        meta = classify.classify(cleaned if cleaned.strip() else raw)
        ct = meta.get("content_type", "?")
        conf = meta.get("confidence", 0)
        self._status.setText(f"Live — re-explained. Classifier: {ct} ({conf:.0%}).")

    def _on_fail(self, msg: str) -> None:
        self._status.setText(f"Error: {msg}")

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        self._stop_live()
        if self._region_selector is not None:
            self._region_selector.close()
        super().closeEvent(event)
