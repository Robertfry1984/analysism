"""
Lightweight Excel/CSV viewer widget for the editor overlay.

Portable design:
- CSV: Uses Python's csv module.
- XLSX: Uses openpyxl if available; otherwise shows a message and allows
  opening the file in the system Excel app.

This is a viewer (read-only) that aims to be dependency-light.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QAbstractTableModel, QModelIndex, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from novelwriter.common import openExternalPath


class _TableModel(QAbstractTableModel):
    """Simple table model backed by a list of rows (list[list[str]])."""

    def __init__(
        self,
        rows: list[list[str]] | None = None,
        header: list[str] | None = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._rows: list[list[str]] = rows or []
        self._header: list[str] = header or []
        self._editable: bool = False

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # type: ignore[override]
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # type: ignore[override]
        if parent.isValid():
            return 0
        if self._rows:
            return max(len(r) for r in self._rows)
        return len(self._header)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):  # type: ignore[override]
        if not index.isValid() or role not in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            return None
        r, c = index.row(), index.column()
        try:
            val = self._rows[r][c]
        except Exception:
            val = ""
        return "" if val is None else str(val)

    def headerData(
        self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole
    ):  # type: ignore[override]
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            if 0 <= section < len(self._header):
                return str(self._header[section])
            return str(section + 1)
        return str(section + 1)

    # Editing support
    def flags(self, index: QModelIndex):  # type: ignore[override]
        base = Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled
        if self._editable and index.isValid():
            return base | Qt.ItemFlag.ItemIsEditable
        return base

    def setData(self, index: QModelIndex, value, role: int = Qt.ItemDataRole.EditRole):  # type: ignore[override]
        if not (self._editable and index.isValid() and role == Qt.ItemDataRole.EditRole):
            return False
        r, c = index.row(), index.column()
        # Ensure row has enough columns
        while r >= len(self._rows):
            self._rows.append([""])
        while c >= len(self._rows[r]):
            self._rows[r].append("")
        self._rows[r][c] = "" if value is None else str(value)
        self.dataChanged.emit(index, index, [Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole])
        return True

    def setEditable(self, state: bool) -> None:
        self._editable = bool(state)

    def exportRows(self) -> tuple[list[str], list[list[str]]]:
        return self._header, self._rows


class ExcelViewerWidget(QWidget):
    """A minimal, portable table viewer for CSV/XLSX files."""

    closed = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._path: Optional[Path] = None

        # Top bar
        self.sheetCombo = QComboBox(self)
        self.sheetCombo.setVisible(False)
        self.lblSheet = QLabel(self.tr("Sheet:"), self)
        self.lblSheet.setVisible(False)
        self.btnOpen = QPushButton(self.tr("Open in Excel"), self)
        self.btnReload = QPushButton(self.tr("Reload"), self)
        self.btnClose = QPushButton(self.tr("Close"), self)
        self.btnSave = QPushButton(self.tr("Save"), self)
        self.editToggle = QCheckBox(self.tr("Edit Mode"), self)

        top = QHBoxLayout()
        top.addWidget(self.lblSheet)
        top.addWidget(self.sheetCombo, 1)
        top.addStretch(1)
        top.addWidget(self.editToggle)
        top.addWidget(self.btnOpen)
        top.addWidget(self.btnSave)
        top.addWidget(self.btnReload)
        top.addWidget(self.btnClose)

        # Table
        self.table = QTableView(self)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableView.SelectionBehavior.SelectItems)

        # Info label for missing dependencies or errors
        self.infoLabel = QLabel("", self)
        self.infoLabel.setVisible(False)

        box = QVBoxLayout(self)
        box.addLayout(top)
        box.addWidget(self.table, 1)
        box.addWidget(self.infoLabel)
        self.setLayout(box)

        self.sheetCombo.currentTextChanged.connect(self._showXlsxSheet)
        self.btnOpen.clicked.connect(self._openExternal)
        self.btnReload.clicked.connect(self.reload)
        self.btnClose.clicked.connect(self.closed.emit)
        self.btnSave.clicked.connect(self._save)
        self.editToggle.toggled.connect(self._toggleEditable)

        self._model: _TableModel | None = None
        self._currentSheet: str | None = None
        self._dirty = False

    # --- Public API -------------------------------------------------------
    def loadFile(self, path: Path) -> None:
        self._path = Path(path)
        suffix = self._path.suffix.lower()
        if suffix == ".csv":
            self._loadCsv(self._path)
        elif suffix == ".xlsx":
            self._loadXlsx(self._path)
        else:
            self._setInfo(self.tr("Unsupported file: {0}").format(self._path.name))

    def reload(self) -> None:
        if self._path and self._path.is_file():
            self.loadFile(self._path)

    # --- Internals --------------------------------------------------------
    def _loadCsv(self, path: Path) -> None:
        import csv

        self._clearInfo()
        self._setSheetControls(False)
        rows: list[list[str]] = []
        header: list[str] | None = None
        try:
            with open(path, newline="", encoding="utf-8") as f:
                reader = csv.reader(f)
                for i, row in enumerate(reader):
                    if i == 0:
                        header = [str(c) for c in row]
                    else:
                        rows.append([str(c) for c in row])
        except Exception as exc:
            self._setInfo(self.tr("Failed to read CSV: {0}").format(str(exc)))
            return
        self._installModel(rows, header or [])
        self.table.resizeColumnsToContents()

    def _loadXlsx(self, path: Path) -> None:
        try:
            from openpyxl import load_workbook  # type: ignore
        except Exception:
            self._setInfo(self.tr("openpyxl is not installed. Install it to preview .xlsx files."))
            self._setSheetControls(False)
            return

        try:
            wb = load_workbook(filename=str(path), data_only=True, read_only=True)
        except Exception as exc:
            self._setInfo(self.tr("Failed to read XLSX: {0}").format(str(exc)))
            self._setSheetControls(False)
            return

        names = wb.sheetnames
        self.sheetCombo.blockSignals(True)
        self.sheetCombo.clear()
        for n in names:
            self.sheetCombo.addItem(n)
        self.sheetCombo.blockSignals(False)
        self._setSheetControls(True)

        if names:
            self._showXlsxSheet(names[0], wb)
        else:
            self._setInfo(self.tr("Workbook has no sheets."))

    def _showXlsxSheet(self, name: str, wb=None) -> None:
        if not self._path:
            return
        try:
            from openpyxl import load_workbook  # type: ignore
        except Exception:
            return
        if wb is None:
            try:
                wb = load_workbook(filename=str(self._path), data_only=True, read_only=True)
            except Exception:
                return
        try:
            ws = wb[name]
        except Exception:
            return
        rows: list[list[str]] = []
        header: list[str] = []
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            vals = ["" if v is None else str(v) for v in row]
            if i == 0:
                header = vals
            else:
                rows.append(vals)
            if i > 5000:  # Safety cap
                break
        self._currentSheet = name
        self._installModel(rows, header)
        self.table.resizeColumnsToContents()

    def _openExternal(self) -> None:
        if self._path:
            openExternalPath(self._path)

    def _setSheetControls(self, visible: bool) -> None:
        self.sheetCombo.setVisible(visible)
        self.lblSheet.setVisible(visible)

    def _setInfo(self, text: str) -> None:
        self.infoLabel.setText(text)
        self.infoLabel.setVisible(True)
        self.table.setVisible(False)

    def _clearInfo(self) -> None:
        self.infoLabel.clear()
        self.infoLabel.setVisible(False)
        self.table.setVisible(True)

    # --- Editing/save helpers --------------------------------------------
    def _installModel(self, rows: list[list[str]], header: list[str]) -> None:
        # Disconnect old model signals
        if self._model is not None:
            try:
                self._model.dataChanged.disconnect()
            except Exception:
                pass
        self._model = _TableModel(rows, header, self)
        self._model.setEditable(self.editToggle.isChecked())
        self._model.dataChanged.connect(self._onEdited)
        self.table.setModel(self._model)
        self._dirty = False

    def _onEdited(self, *_):
        self._dirty = True

    def _toggleEditable(self, state: bool) -> None:
        if self._model:
            self._model.setEditable(state)
            # force view update of flags
            self.table.reset()

    def _save(self) -> None:
        if not (self._model and self._path):
            return
        header, rows = self._model.exportRows()
        ext = self._path.suffix.lower()
        try:
            if ext == ".csv":
                import csv
                with open(self._path, "w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    w.writerow(header)
                    for r in rows:
                        w.writerow(r)
            elif ext == ".xlsx":
                try:
                    from openpyxl import load_workbook  # type: ignore
                except Exception:
                    return
                wb = load_workbook(filename=str(self._path))
                name = self._currentSheet or (wb.active.title if wb.worksheets else None)
                if not name:
                    wb.save(str(self._path))
                    return
                ws = wb[name]
                # Clear existing cells within current used range
                max_rows = max(1, len(rows) + 1)
                max_cols = max(1, len(header) if header else (max(len(r) for r in rows) if rows else 1))
                for rr in range(1, max_rows + 2):
                    for cc in range(1, max_cols + 2):
                        ws.cell(row=rr, column=cc, value=None)
                # Write header + rows
                if header:
                    ws.append(header)
                for r in rows:
                    ws.append(r)
                wb.save(str(self._path))
            else:
                return
            self._dirty = False
        except Exception:
            # Silently ignore; saving issues should not crash the app
            pass
