from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QDoubleSpinBox, QSpinBox,
    QPushButton, QTextEdit, QVBoxLayout, QWidget
)

from novelwriter import CONFIG, SHARED
from novelwriter.ai.llm_client import LLMClient


class GuiAIAssistant(QDialog):
    """Popup assistant dialog. If selection is provided, it is loaded as context.
    The user can write an instruction and generate output using the configured LLM.
    """

    def __init__(self, parent: QWidget, docEditor, selected_text: str | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("AI Assistant"))
        self.setModal(True)

        # Keep a direct reference to the editor for insert/replace
        self._ed = docEditor

        self._context = QTextEdit()
        self._context.setPlaceholderText(self.tr("Optional: Selected text / context"))
        if selected_text:
            self._context.setPlainText(self._normalize_qt_text(selected_text))

        self._prompt = QTextEdit()
        self._prompt.setPlaceholderText(self.tr("What would you like to write or change?"))

        self._output = QTextEdit()
        self._output.setPlaceholderText(self.tr("LLM output will appear here"))

        self._status = QLabel("")

        # Buttons
        self._btnGenerate = QPushButton(self.tr("Generate"))
        self._btnInsert = QPushButton(self.tr("Insert"))
        self._btnReplace = QPushButton(self.tr("Replace Selection"))
        self._btnClose = QPushButton(self.tr("Close"))

        self._btnGenerate.clicked.connect(self._on_generate)
        self._btnInsert.clicked.connect(self._on_insert)
        self._btnReplace.clicked.connect(self._on_replace)
        self._btnClose.clicked.connect(self.reject)

        # Left side (prompt/context/output)
        grid = QGridLayout()
        grid.addWidget(QLabel(self.tr("Instruction")), 0, 0)
        grid.addWidget(self._prompt, 1, 0)
        grid.addWidget(QLabel(self.tr("Context")), 0, 1)
        grid.addWidget(self._context, 1, 1)
        grid.addWidget(QLabel(self.tr("Output")), 2, 0, 1, 2)
        grid.addWidget(self._output, 3, 0, 1, 2)
        grid.addWidget(self._status, 4, 0, 1, 2)

        # Right side settings panel (embedded AI settings)
        self._s_base = QLineEdit(CONFIG.ai_base_url)
        self._s_key = QLineEdit(CONFIG.ai_api_key)
        self._s_key.setEchoMode(QLineEdit.EchoMode.Password)
        self._s_model = QLineEdit(CONFIG.ai_model)

        self._s_temp = QDoubleSpinBox(); self._s_temp.setRange(0.0, 2.0); self._s_temp.setSingleStep(0.05); self._s_temp.setValue(CONFIG.ai_temperature)
        self._s_top_p = QDoubleSpinBox(); self._s_top_p.setRange(0.0, 1.0); self._s_top_p.setSingleStep(0.05); self._s_top_p.setValue(CONFIG.ai_top_p)
        self._s_max = QSpinBox(); self._s_max.setRange(0, 409600); self._s_max.setValue(CONFIG.ai_max_tokens)
        self._s_ctx = QSpinBox(); self._s_ctx.setRange(0, 1048576); self._s_ctx.setValue(CONFIG.ai_context_window)
        self._s_timeout = QDoubleSpinBox(); self._s_timeout.setRange(1.0, 300.0); self._s_timeout.setSingleStep(1.0); self._s_timeout.setValue(CONFIG.ai_timeout)

        sform = QFormLayout()
        sform.addRow(self.tr("Base URL"), self._s_base)
        sform.addRow(self.tr("API Key"), self._s_key)
        sform.addRow(self.tr("Model"), self._s_model)
        sform.addRow(self.tr("Temperature"), self._s_temp)
        sform.addRow(self.tr("Top P"), self._s_top_p)
        sform.addRow(self.tr("Max Tokens"), self._s_max)
        sform.addRow(self.tr("Context"), self._s_ctx)
        sform.addRow(self.tr("Timeout (s)"), self._s_timeout)

        self._settingsBox = QGroupBox(self.tr("Settings"))
        self._settingsBox.setLayout(sform)

        # Novel Style panel (loaded from the 'Novel style' note)
        self._styleEdit = QTextEdit(self)
        self._styleEdit.setPlaceholderText(self.tr("Describe your novel's style here..."))
        self._styleHandle = None
        try:
            self._load_novel_style()
        except Exception:
            pass
        s2 = QVBoxLayout()
        s2.addWidget(self._styleEdit)
        self._styleBox = QGroupBox(self.tr("Novel Style"))
        self._styleBox.setLayout(s2)

        btns = QHBoxLayout()
        btns.addWidget(self._btnGenerate)
        btns.addStretch(1)
        btns.addWidget(self._btnInsert)
        btns.addWidget(self._btnReplace)
        btns.addWidget(self._btnClose)

        left = QVBoxLayout(); left.addLayout(grid); left.addLayout(btns)
        right = QVBoxLayout(); right.addWidget(self._settingsBox); right.addWidget(self._styleBox)
        rightPane = QWidget(); rightPane.setLayout(right)
        split = QHBoxLayout(); split.addLayout(left, 3); split.addWidget(rightPane, 1)
        self.setLayout(split)

    # Actions
    def _on_generate(self) -> None:
        prompt = self._prompt.toPlainText().strip()
        context = self._context.toPlainText().strip()
        if not prompt and not context:
            self._status.setText(self.tr("Please enter an instruction or select text."))
            return

        # Apply embedded settings immediately and persist novel style changes
        self._apply_settings_to_config()
        try:
            self._save_novel_style()
        except Exception:
            pass
        client = LLLM = LLMClient(CONFIG.ai_base_url, CONFIG.ai_api_key or None, CONFIG.ai_timeout)
        style = self._styleEdit.toPlainText().strip()
        style_suffix = f", Using the following writing style: '{style}'" if style else ""
        # Link instruction and context explicitly per request
        if prompt and context:
            user_text = f"{prompt}: '{context}'{style_suffix}."
        elif context and not prompt:
            user_text = f"{context}{style_suffix}."
        else:
            user_text = f"{prompt}{style_suffix}."

        messages = [
            {"role": "system", "content": "You are a helpful writing assistant."},
            {"role": "user", "content": user_text},
        ]

        self._status.setText(self.tr("Generating ..."))
        try:
            text = LLLM.chat(
                model=CONFIG.ai_model,
                messages=messages,
                temperature=CONFIG.ai_temperature,
                top_p=CONFIG.ai_top_p,
                max_tokens=CONFIG.ai_max_tokens or None,
            )
        except Exception as exc:  # pragma: no cover
            self._status.setText(self.tr(f"Error: {exc}"))
            return
        self._output.setPlainText(self._clean_output(text))
        self._status.setText(self.tr("Done."))

    def _on_insert(self) -> None:
        out = self._output.toPlainText()
        if not out:
            self._status.setText(self.tr("Nothing to insert."))
            return
        # Insert at cursor in the main editor
        try:
            txt = self._normalize_qt_text(out)
            if hasattr(self._ed, "insertText"):
                self._ed.insertText(txt)
                self._status.setText(self.tr("Inserted into document."))
            else:
                raise RuntimeError("Editor not available")
        except Exception as exc:
            self._status.setText(self.tr(f"Unable to insert text: {exc}"))

    def _on_replace(self) -> None:
        out = self._output.toPlainText()
        if not out:
            self._status.setText(self.tr("Nothing to replace with."))
            return
        try:
            if not hasattr(self._ed, "textCursor"):
                raise RuntimeError("Editor not available")
            ed = self._ed
            cursor = ed.textCursor()
            txt = self._normalize_qt_text(out)
            if not cursor.hasSelection():
                # No selection: insert at cursor
                ed.insertText(txt)
                self._status.setText(self.tr("Inserted at cursor (no selection)."))
            else:
                cursor.beginEditBlock()
                cursor.removeSelectedText()
                cursor.insertText(txt)
                cursor.endEditBlock()
                self._status.setText(self.tr("Replaced selection."))
        except Exception as exc:
            self._status.setText(self.tr(f"Unable to replace selection: {exc}"))

    # Helpers
    @staticmethod
    def _normalize_qt_text(s: str) -> str:
        # QTextCursor.selectedText uses U+2029 line separators; normalize them
        return s.replace("\u2029", "\n").replace("\u2028", "\n").strip()

    @staticmethod
    def _clean_output(s: str) -> str:
        try:
            return LLMClient.clean_text(s)
        except Exception:
            return (s or "").strip()

    def _apply_settings_to_config(self) -> None:
        # Read UI fields into CONFIG and save
        try:
            CONFIG.ai_base_url = self._s_base.text().strip() or CONFIG.ai_base_url
            CONFIG.ai_api_key = self._s_key.text().strip()
            CONFIG.ai_model = self._s_model.text().strip() or CONFIG.ai_model
            CONFIG.ai_temperature = float(self._s_temp.value())
            CONFIG.ai_top_p = float(self._s_top_p.value())
            CONFIG.ai_max_tokens = int(self._s_max.value())
            CONFIG.ai_context_window = int(self._s_ctx.value())
            CONFIG.ai_timeout = float(self._s_timeout.value())
            CONFIG.saveConfig()
        except Exception:
            pass

    def _load_novel_style(self) -> None:
        """Load the first note under 'Novel style' root into the panel."""
        self._styleHandle = None
        root = None
        for it in SHARED.project.tree:
            if it.isRootType() and it.itemName.strip().lower() == "novel style":
                root = it.itemHandle
                break
        if not root:
            return
        for it in SHARED.project.tree:
            if it.isFileType() and it.itemParent == root:
                self._styleHandle = it.itemHandle
                break
        if not self._styleHandle:
            return
        text = SHARED.project.storage.getDocumentText(self._styleHandle)
        if text:
            self._styleEdit.setPlainText(text)

    def _save_novel_style(self) -> None:
        if self._styleHandle:
            doc = SHARED.project.storage.getDocument(self._styleHandle)
            txt = self._styleEdit.toPlainText()
            doc.writeDocument(txt)
            SHARED.project.index.reIndexHandle(self._styleHandle)

