from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QWidget, QVBoxLayout

_cef = None
_cef_init = False


def _init_cef() -> bool:
    global _cef, _cef_init
    if _cef_init:
        return _cef is not None
    try:
        import cefpython3 as cef  # type: ignore
        _cef = cef
        settings = {
            "external_message_pump": True,
            "context_menu": {"enabled": True},
        }
        _cef.Initialize(settings=settings)
        _cef_init = True
        return True
    except Exception:
        _cef = None
        _cef_init = True
        return False


class CefBrowserWidget(QWidget):
    """Embed a CEF (Chromium) browser inside a QWidget using cefpython3.

    Falls back to a bare QWidget if cef is not available (no content).
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._has_cef = _init_cef()
        self._browser = None
        self._timer: Optional[QTimer] = None

        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.setLayout(box)

        if self._has_cef and _cef is not None:
            # Delay creation until the widget has a window handle
            self._timer = QTimer(self)
            self._timer.timeout.connect(self._message_loop)
            self._timer.start(10)

    def _message_loop(self) -> None:
        try:
            if _cef is not None:
                _cef.MessageLoopWork()
        except Exception:
            pass

    def loadUrl(self, url: str) -> None:
        if self._has_cef and _cef is not None:
            if self._browser is None and int(self.winId()) != 0:
                try:
                    window_info = _cef.WindowInfo()
                    window_info.SetAsChild(int(self.winId()))
                    self._browser = _cef.CreateBrowserSync(window_info=window_info, url=url)
                except Exception:
                    self._has_cef = False
                    self._browser = None
            elif self._browser is not None:
                try:
                    self._browser.LoadUrl(url)
                except Exception:
                    pass

    def closeEvent(self, event) -> None:  # noqa: N802
        try:
            if self._browser is not None:
                self._browser.CloseBrowser(True)
                self._browser = None
        except Exception:
            pass
        super().closeEvent(event)

