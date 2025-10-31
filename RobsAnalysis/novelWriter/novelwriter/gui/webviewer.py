from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QUrl
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QTextBrowser,
)

from novelwriter import SHARED
from novelwriter.gui.cefbrowser import CefBrowserWidget, _init_cef
import logging
logger = logging.getLogger(__name__)


class WebViewerWidget(QWidget):
    """Simple web page viewer overlay.

    If Qt WebEngine is available, embeds a QWebEngineView. Otherwise,
    shows a small info panel with an option to open the URL in the
    default browser.
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._url: Optional[str] = None
        self._hasEngine = False

        # Try to set up WebEngine
        self._web = None
        try:
            from PyQt6.QtWebEngineWidgets import QWebEngineView  # type: ignore
            self._web = QWebEngineView(self)
            self._hasEngine = True
            logger.info("Using Qt WebEngine for web overlay")
        except Exception as exc:
            logger.warning("Qt WebEngine import failed: %s", exc)
            # Try CEF as a fallback (embedded Chromium)
            if _init_cef():
                self._web = CefBrowserWidget(self)
                self._hasEngine = True
                logger.info("Using cefpython3 for web overlay")
            else:
                # Final fallback: QTextBrowser + urllib (static HTML rendering)
                self._web = QTextBrowser(self)
                self._hasEngine = True
                logger.info("Using QTextBrowser fallback for web overlay")

        self.urlEdit = QLineEdit(self)
        self.urlEdit.setReadOnly(True)
        self.btnOpen = QPushButton(self.tr("Open in Browser"), self)
        self.btnReload = QPushButton(self.tr("Reload"), self)
        self.btnClose = QPushButton(self.tr("Close"), self)

        top = QHBoxLayout()
        top.addWidget(QLabel(self.tr("URL:"), self))
        top.addWidget(self.urlEdit, 1)
        top.addStretch(1)
        top.addWidget(self.btnOpen)
        top.addWidget(self.btnReload)
        top.addWidget(self.btnClose)

        box = QVBoxLayout(self)
        box.addLayout(top)
        box.addWidget(self._web, 1)
        self.setLayout(box)

        self.btnOpen.clicked.connect(self._openExternal)
        self.btnReload.clicked.connect(self.reload)

    # API
    def loadUrl(self, url: str) -> None:
        self._url = url
        self.urlEdit.setText(url)
        if self._hasEngine and hasattr(self._web, 'load'):
            self._web.load(QUrl(url))  # type: ignore[attr-defined]
        elif self._hasEngine and hasattr(self._web, 'loadUrl'):
            self._web.loadUrl(url)  # type: ignore[attr-defined]
        else:
            # QTextBrowser fallback: fetch HTML via urllib
            self._load_static(url)

    def reload(self) -> None:
        if self._hasEngine and hasattr(self._web, 'reload'):
            self._web.reload()  # type: ignore[attr-defined]
        else:
            if self._url:
                self._load_static(self._url)

    # Static loader for QTextBrowser fallback
    def _load_static(self, url: str) -> None:
        try:
            from urllib.request import urlopen
            from urllib.parse import urlparse
            from urllib.error import URLError
            pr = urlparse(url)
            if pr.scheme in ("http", "https"):
                with urlopen(url) as resp:  # nosec - user provided URL intended
                    data = resp.read().decode("utf-8", errors="replace")
                self._web.setHtml(data)  # type: ignore[assignment]
            elif pr.scheme == "file" or (pr.scheme == "" and url):
                # Local file path
                import pathlib
                p = pathlib.Path(pr.path if pr.scheme == "file" else url)
                if p.is_file():
                    text = p.read_text(encoding="utf-8", errors="replace")
                    self._web.setHtml(text)  # type: ignore[assignment]
                else:
                    self._web.setHtml(self.tr("File not found."))  # type: ignore[assignment]
            else:
                self._web.setHtml(self.tr("Unsupported URL"))  # type: ignore[assignment]
        except Exception as exc:  # pragma: no cover
            logger.warning("Static web load failed: %s", exc)
            try:
                self._web.setHtml(self.tr("Could not load page."))  # type: ignore[assignment]
            except Exception:
                pass

    def _openExternal(self) -> None:
        if self._url:
            SHARED.openWebsite(self._url)
