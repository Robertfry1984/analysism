from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QGridLayout, QHBoxLayout, QLineEdit,
    QLabel, QDoubleSpinBox, QSpinBox, QVBoxLayout, QWidget
)

from novelwriter import CONFIG


class GuiAISettings(QDialog):
    """AI Settings dialog. Stores settings to CONFIG and saves config on accept."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("AI Settings"))
        self.setModal(True)

        base = QLineEdit(CONFIG.ai_base_url)
        key = QLineEdit(CONFIG.ai_api_key)
        key.setEchoMode(QLineEdit.EchoMode.Password)
        model = QLineEdit(CONFIG.ai_model)

        temp = QDoubleSpinBox()
        temp.setRange(0.0, 2.0)
        temp.setSingleStep(0.05)
        temp.setValue(CONFIG.ai_temperature)

        top_p = QDoubleSpinBox()
        top_p.setRange(0.0, 1.0)
        top_p.setSingleStep(0.05)
        top_p.setValue(CONFIG.ai_top_p)

        max_toks = QSpinBox()
        max_toks.setRange(0, 409600)
        max_toks.setValue(CONFIG.ai_max_tokens)

        ctx = QSpinBox()
        ctx.setRange(0, 1048576)
        ctx.setValue(CONFIG.ai_context_window)

        timeout = QDoubleSpinBox()
        timeout.setRange(1.0, 300.0)
        timeout.setSingleStep(1.0)
        timeout.setValue(CONFIG.ai_timeout)

        self._w = {
            "base": base,
            "key": key,
            "model": model,
            "temp": temp,
            "top_p": top_p,
            "max_toks": max_toks,
            "ctx": ctx,
            "timeout": timeout,
        }

        form = QFormLayout()
        form.addRow(self.tr("Base URL"), base)
        form.addRow(self.tr("API Key"), key)
        form.addRow(self.tr("Model"), model)
        form.addRow(self.tr("Temperature"), temp)
        form.addRow(self.tr("Top P"), top_p)
        form.addRow(self.tr("Max Tokens"), max_toks)
        form.addRow(self.tr("Context Window"), ctx)
        form.addRow(self.tr("Timeout (s)"), timeout)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        root = QVBoxLayout()
        root.addLayout(form)
        root.addWidget(buttons)
        self.setLayout(root)

    def accept(self) -> None:  # type: ignore[override]
        CONFIG.ai_base_url = self._w["base"].text().strip() or CONFIG.ai_base_url
        CONFIG.ai_api_key = self._w["key"].text().strip()
        CONFIG.ai_model = self._w["model"].text().strip() or CONFIG.ai_model
        CONFIG.ai_temperature = float(self._w["temp"].value())
        CONFIG.ai_top_p = float(self._w["top_p"].value())
        CONFIG.ai_max_tokens = int(self._w["max_toks"].value())
        CONFIG.ai_context_window = int(self._w["ctx"].value())
        CONFIG.ai_timeout = float(self._w["timeout"].value())
        CONFIG.saveConfig()
        super().accept()

