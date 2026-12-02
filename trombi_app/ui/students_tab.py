"""Onglet « Étudiants » : import Excel, tableau éditable."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..excel_import import detect_columns, extract_students, read_table
from ..model import Student, TrombiProject
from ..text import normalize

COL_LAST, COL_FIRST = 0, 1


class ColumnChoiceDialog(QDialog):
    """Demande à l'utilisateur les colonnes nom / prénom si la détection a échoué."""

    def __init__(self, headers: list[str], first: str | None, last: str | None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Choix des colonnes")
        self.first_box = QComboBox()
        self.last_box = QComboBox()
        for box, current in ((self.first_box, first), (self.last_box, last)):
            box.addItems(headers)
            if current in headers:
                box.setCurrentText(current)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form = QFormLayout(self)
        form.addRow(QLabel("Colonnes non reconnues automatiquement :"))
        form.addRow("Nom :", self.last_box)
        form.addRow("Prénom :", self.first_box)
        form.addRow(buttons)

    def choice(self) -> tuple[str, str]:
        return self.first_box.currentText(), self.last_box.currentText()


class StudentsTab(QWidget):
    changed = pyqtSignal()  # la liste des étudiants a été modifiée

    def __init__(self, project: TrombiProject, parent=None):
        super().__init__(parent)
        self.project = project
        self._filling = False  # évite de traiter itemChanged pendant refresh()

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Nom", "Prénom"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSortingEnabled(False)
        self.table.itemChanged.connect(self._on_item_changed)

        import_btn = QPushButton("Importer un fichier Excel…")
        import_btn.clicked.connect(self.import_excel)
        add_btn = QPushButton("Ajouter")
        add_btn.clicked.connect(self.add_student)
        del_btn = QPushButton("Supprimer")
        del_btn.clicked.connect(self.delete_selected)
        self.count_label = QLabel()

        buttons = QHBoxLayout()
        for w in (import_btn, add_btn, del_btn):
            buttons.addWidget(w)
        buttons.addStretch()
        buttons.addWidget(self.count_label)

        layout = QVBoxLayout(self)
        layout.addLayout(buttons)
        layout.addWidget(self.table)
        self.refresh()

    # ---------------------------------------------------------- affichage
    def refresh(self) -> None:
        self._filling = True
        students = self.project.sorted_students()
        self.table.setRowCount(len(students))
        for row, student in enumerate(students):
            for col, value in ((COL_LAST, student.last_name), (COL_FIRST, student.first_name)):
                item = QTableWidgetItem(value)
                item.setData(Qt.ItemDataRole.UserRole, student.id)
                self.table.setItem(row, col, item)
        self._filling = False
        self.count_label.setText(f"{len(students)} étudiant(s)")

    def _student_at(self, row: int) -> Student | None:
        item = self.table.item(row, 0)
        if item is None:
            return None
        sid = item.data(Qt.ItemDataRole.UserRole)
        return next((s for s in self.project.students if s.id == sid), None)

    # ---------------------------------------------------------- édition
    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._filling:
            return
        student = self._student_at(item.row())
        if student is None:
            return
        value = item.text().strip()
        if item.column() == COL_LAST:
            student.last_name = value
        else:
            student.first_name = value
        self.changed.emit()

    def add_student(self) -> None:
        student = self.project.add_student("Prénom", "Nom")
        self.refresh()
        self.changed.emit()
        row = next(r for r in range(self.table.rowCount()) if self._student_at(r) is student)
        self.table.setCurrentCell(row, COL_LAST)
        self.table.editItem(self.table.item(row, COL_LAST))

    def delete_selected(self) -> None:
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        students = [s for s in (self._student_at(r) for r in rows) if s]
        if not students:
            return
        names = ", ".join(s.display_name for s in students[:5])
        if len(students) > 5:
            names += "…"
        answer = QMessageBox.question(
            self, "Supprimer", f"Supprimer {len(students)} étudiant(s) ?\n{names}"
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        for s in students:
            self.project.remove_student(s)
        self.refresh()
        self.changed.emit()

    # ---------------------------------------------------------- import
    def import_excel(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Importer la liste des étudiants", "", "Excel (*.xlsx *.xlsm *.xls)"
        )
        if not path:
            return
        try:
            df = read_table(path)
        except Exception as exc:
            QMessageBox.critical(self, "Erreur", f"Lecture impossible :\n{exc}")
            return
        headers = [str(c) for c in df.columns]
        first_col, last_col = detect_columns(headers)
        if first_col is None or last_col is None:
            dialog = ColumnChoiceDialog(headers, first_col, last_col, self)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            first_col, last_col = dialog.choice()
            if first_col == last_col:
                QMessageBox.warning(self, "Colonnes", "Choisissez deux colonnes différentes.")
                return

        existing = {(normalize(s.first_name), normalize(s.last_name)) for s in self.project.students}
        added = duplicates = 0
        for first, last in extract_students(df, first_col, last_col):
            key = (normalize(first), normalize(last))
            if key in existing:
                duplicates += 1
                continue
            existing.add(key)
            self.project.add_student(first, last)
            added += 1
        self.refresh()
        self.changed.emit()
        msg = f"{added} étudiant(s) importé(s)."
        if duplicates:
            msg += f"\n{duplicates} doublon(s) ignoré(s)."
        QMessageBox.information(self, "Import terminé", msg)
