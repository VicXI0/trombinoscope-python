from pathlib import Path

from PyQt6.QtCore import QStandardPaths, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSpinBox,
)

from ..export_docx import export_docx, photo_size
from ..export_pdf import export_pdf


class ExportDialog(QDialog):
    def __init__(self, project, parent=None):
        super().__init__(parent)
        self.project = project
        self.setWindowTitle("Exporter le trombinoscope")

        self.title = QLineEdit(f"Trombinoscope - {project.name}")
        self.columns = QSpinBox()
        self.columns.setRange(1, 10)
        self.columns.setValue(project.columns)
        self.columns.valueChanged.connect(self._update_info)
        self.with_date = QCheckBox("Afficher le nombre d'étudiants et la date")
        self.with_date.setChecked(True)
        self.info = QLabel()
        self.info.setStyleSheet("color: gray")

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Exporter...")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        form = QFormLayout(self)
        form.addRow("Titre :", self.title)
        form.addRow("Colonnes :", self.columns)
        form.addRow("", self.with_date)
        form.addRow("", self.info)
        form.addRow(buttons)
        self._update_info()

    def _update_info(self):
        w, h = photo_size(self.columns.value(), self.project.ratio)
        self.info.setText(f"Photos de {w:.1f} x {h:.1f} cm (A4 portrait)")


def run_export(project, parent=None):
    if not project.students:
        QMessageBox.information(parent, "Exporter", "Le trombinoscope ne contient aucun étudiant.")
        return None
    dialog = ExportDialog(project, parent)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    project.columns = dialog.columns.value()

    documents = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    default = str(Path(documents) / f"{project.name}.docx")
    path, chosen = QFileDialog.getSaveFileName(
        parent, "Enregistrer le document", default, "Word (*.docx);;PDF (*.pdf)"
    )
    if not path:
        return None
    # le format dépend de l'extension (ou du filtre choisi s'il n'y en a pas)
    if not path.lower().endswith((".docx", ".pdf")):
        path += ".pdf" if chosen.startswith("PDF") else ".docx"
    export = export_pdf if path.lower().endswith(".pdf") else export_docx
    try:
        out = export(
            project, path, dialog.title.text().strip() or project.name,
            columns=dialog.columns.value(), include_date=dialog.with_date.isChecked(),
        )
    except PermissionError:
        QMessageBox.critical(
            parent, "Erreur",
            "Impossible d'écrire le fichier. Est-il déjà ouvert dans un autre programme ?",
        )
        return None
    except Exception as exc:
        QMessageBox.critical(parent, "Erreur", f"Échec de l'export :\n{exc}")
        return None
    answer = QMessageBox.question(parent, "Export terminé", f"Document créé :\n{out}\n\nL'ouvrir ?")
    if answer == QMessageBox.StandardButton.Yes:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(out)))
    return out
