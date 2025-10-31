from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import QStackedLayout, QWidget

from novelwriter.gui.doceditor import GuiDocEditor
from novelwriter.gui.excelviewer import ExcelViewerWidget
from novelwriter.gui.webviewer import WebViewerWidget


class GuiEditorStack(QWidget):
    """Wraps the text editor in a stacked layout with an Excel viewer overlay."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent=parent)

        self.docEditor = GuiDocEditor(self)
        self.excel = ExcelViewerWidget(self)
        self.excel.closed.connect(self.hide_excel_overlay)
        self.web = WebViewerWidget(self)

        self._stack = QStackedLayout(self)
        self._stack.addWidget(self.docEditor)  # Page 0
        self._stack.addWidget(self.excel)      # Page 1
        self._stack.addWidget(self.web)        # Page 2
        self._stack.setCurrentWidget(self.docEditor)

    def show_excel_overlay(self, path: Path) -> None:
        self.excel.loadFile(Path(path))
        self._stack.setCurrentWidget(self.excel)

    def hide_excel_overlay(self) -> None:
        self._stack.setCurrentWidget(self.docEditor)

    def show_web_overlay(self, url: str) -> None:
        self.web.loadUrl(url)
        self._stack.setCurrentWidget(self.web)

    def hide_web_overlay(self) -> None:
        self._stack.setCurrentWidget(self.docEditor)
