"""Entry point: `python -m app.main` from the `screen-python-explainer` directory."""

from __future__ import annotations

import sys

from PySide6 import QtWidgets

from app.gui.main_window import MainWindow


def main() -> None:
    app = QtWidgets.QApplication(sys.argv)
    app.setApplicationName("Screen Python")
    w = MainWindow()
    w.show()
    raise SystemExit(app.exec())


if __name__ == "__main__":
    main()
