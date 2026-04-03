"""Fullscreen overlay to drag a capture rectangle in global screen coordinates."""

from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets


class RegionSelector(QtWidgets.QWidget):
    regionSelected = QtCore.Signal(QtCore.QRect)
    cancelled = QtCore.Signal()

    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowFlags(
            QtCore.Qt.WindowType.Window
            | QtCore.Qt.WindowType.FramelessWindowHint
            | QtCore.Qt.WindowType.WindowStaysOnTopHint
            | QtCore.Qt.WindowType.Tool
        )
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setCursor(QtCore.Qt.CursorShape.CrossCursor)
        self._origin = QtCore.QPoint()
        self._rubber = QtCore.QRect()
        self._dragging = False

        geom = QtCore.QRect()
        for screen in QtGui.QGuiApplication.screens():
            geom = geom.united(screen.geometry())
        self.setGeometry(geom)

    def showEvent(self, event: QtGui.QShowEvent) -> None:
        super().showEvent(event)
        # Full virtual-desktop span is set in setGeometry; avoid WindowFullScreen here (it tends to use one display only).
        self.raise_()
        self.activateWindow()
        QtCore.QTimer.singleShot(0, self.raise_)
        QtCore.QTimer.singleShot(0, self.activateWindow)

    def keyPressEvent(self, event: QtGui.QKeyEvent) -> None:
        if event.key() == QtCore.Qt.Key.Key_Escape:
            self.cancelled.emit()
            self.close()
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self._dragging = True
            self._origin = event.position().toPoint()
            self._rubber = QtCore.QRect(self._origin, QtCore.QSize())
            self.update()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QtGui.QMouseEvent) -> None:
        if self._dragging:
            self._rubber = QtCore.QRect(self._origin, event.position().toPoint()).normalized()
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QtGui.QMouseEvent) -> None:
        if event.button() == QtCore.Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            r = self._rubber.normalized()
            if r.width() >= 4 and r.height() >= 4:
                top_left = self.mapToGlobal(r.topLeft())
                self.regionSelected.emit(QtCore.QRect(top_left, r.size()))
            else:
                self.cancelled.emit()
            self.close()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event: QtGui.QPaintEvent) -> None:
        p = QtGui.QPainter(self)
        p.fillRect(self.rect(), QtGui.QColor(0, 0, 0, 100))
        if not self._rubber.isNull() and self._rubber.isValid():
            p.fillRect(self._rubber, QtGui.QColor(255, 255, 255, 35))
            pen = QtGui.QPen(QtGui.QColor(80, 200, 255))
            pen.setWidth(2)
            p.setPen(pen)
            p.drawRect(self._rubber)
        p.end()
        super().paintEvent(event)
