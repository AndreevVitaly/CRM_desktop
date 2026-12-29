from ui.persistent_table import QTableWidget
"""Минимальная начальная страница конструктора документов."""

from datetime import datetime
import uuid

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from models.db_models import User, db
from ui.styles import get_main_stylesheet

DOCUMENT_TYPES = (
    ("Справка", "certificate"),
    ("Отчёт", "report"),
    ("Форма", "form"),
)
DOCUMENT_TYPE_LABELS = {code: label for label, code in DOCUMENT_TYPES}
SUBJECT_TYPES = (("По работнику", "worker"), ("По категории АА", "patient"))
SUBJECT_TYPE_LABELS = {code: label for label, code in SUBJECT_TYPES}


class CreateTemplateDialog(QDialog):
    def __init__(self, parent=None, template=None):
        super().__init__(parent)
        self.setWindowTitle("Редактировать шаблон" if template else "Создать шаблон")
        self.setMinimumWidth(420)
        form = QFormLayout(self)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Например: Справка о работнике")
        form.addRow("Название шаблона", self.name_input)
        self.type_combo = QComboBox()
        for label, code in DOCUMENT_TYPES:
            self.type_combo.addItem(label, code)
        if template:
            self.name_input.setText(template["name"])
            index = self.type_combo.findData(template["document_type"])
            if index >= 0:
                self.type_combo.setCurrentIndex(index)
        form.addRow("Тип документа", self.type_combo)
        self.subject_combo = QComboBox()
        form.addRow("Вид справки", self.subject_combo)
        self.type_combo.currentIndexChanged.connect(self._update_subjects)
        self._update_subjects()
        if template:
            index = self.subject_combo.findData(template["subject_type"])
            if index >= 0:
                self.subject_combo.setCurrentIndex(index)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(
            "Сохранить" if template else "Создать"
        )
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def name(self):
        return self.name_input.text().strip()

    def document_type(self):
        return self.type_combo.currentData()

    def subject_type(self):
        return self.subject_combo.currentData() or ""

    def _update_subjects(self):
        self.subject_combo.clear()
        if self.document_type() == "certificate":
            self.subject_combo.addItem("Выберите вид справки", "")
            for label, code in SUBJECT_TYPES:
                self.subject_combo.addItem(label, code)
            self.subject_combo.setEnabled(True)
        else:
            self.subject_combo.setEnabled(False)

    def accept(self):
        if self.document_type() == "certificate" and not self.subject_type():
            QMessageBox.warning(self, "Вид справки", "Выберите: по работнику или по категории АА.")
            return
        super().accept()


class DocumentBuilderPage(QWidget):
    def __init__(self, user: User):
        super().__init__()
        self.user = user
        self.setStyleSheet(get_main_stylesheet())
        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()

        create_button = QPushButton("Создать шаблон")
        create_button.setObjectName("primaryBtn")
        create_button.clicked.connect(self._create_template)
        toolbar.addWidget(create_button)
        edit_button = QPushButton("Редактировать шаблон")
        edit_button.clicked.connect(self._edit_template)
        toolbar.addWidget(edit_button)
        toolbar.addStretch()
        layout.addLayout(toolbar)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["№", "Тип документа", "Вид справки", "Название шаблона", "Создан"])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 64)
        self.table.setColumnWidth(1, 160)
        self.table.setColumnWidth(2, 170)
        self.table.setColumnWidth(4, 180)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table, 1)
        self._load_templates()

    def update_theme(self):
        self.setStyleSheet(get_main_stylesheet())
        self.table._style_column_header()

    def _load_templates(self):
        rows = db.fetchall(
            "SELECT id, name, document_type, subject_type, created_at FROM document_builder_templates "
            "WHERE owner_id = ? AND is_active = 1 ORDER BY name COLLATE NOCASE",
            (self.user.id,),
        )
        self.table.setRowCount(0)
        for data in rows:
            row = self.table.rowCount()
            self.table.insertRow(row)
            number = QTableWidgetItem(str(data["id"]))
            number.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 0, number)
            kind = data["document_type"] or "certificate"
            self.table.setItem(row, 1, QTableWidgetItem(DOCUMENT_TYPE_LABELS.get(kind, kind)))
            self.table.setItem(row, 2, QTableWidgetItem(SUBJECT_TYPE_LABELS.get(data["subject_type"] or "", "—")))
            self.table.setItem(row, 3, QTableWidgetItem(data["name"]))
            self.table.setItem(row, 4, QTableWidgetItem(str(data["created_at"] or "")))

    def _create_template(self):
        dialog = CreateTemplateDialog(self)
        if not dialog.exec():
            return
        name = dialog.name()
        if not name:
            QMessageBox.warning(self, "Создать шаблон", "Введите название шаблона.")
            return
        document_type = dialog.document_type()
        now = datetime.now().isoformat()
        db.execute(
            """INSERT INTO document_builder_templates
            (uuid, name, document_type, subject_type, category, owner_id, fields_json, layout_json, version,
             is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'AA', ?, '[]', '{}', 1, 1, ?, ?)""",
            (str(uuid.uuid4()), name, document_type, dialog.subject_type(), self.user.id, now, now),
        )
        db.commit()
        self._load_templates()

    def _edit_template(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Редактировать шаблон", "Выберите шаблон в таблице.")
            return
        template_id = int(self.table.item(row, 0).text())
        template = db.fetchone(
            "SELECT id, name, document_type, subject_type FROM document_builder_templates "
            "WHERE id = ? AND owner_id = ? AND is_active = 1",
            (template_id, self.user.id),
        )
        if not template:
            QMessageBox.warning(self, "Редактировать шаблон", "Шаблон не найден.")
            self._load_templates()
            return
        dialog = CreateTemplateDialog(self, template)
        if not dialog.exec():
            return
        name = dialog.name()
        if not name:
            QMessageBox.warning(self, "Редактировать шаблон", "Введите название шаблона.")
            return
        db.execute(
            "UPDATE document_builder_templates "
            "SET name = ?, document_type = ?, subject_type = ?, updated_at = ?, version = version + 1 "
            "WHERE id = ? AND owner_id = ? AND is_active = 1",
            (name, dialog.document_type(), dialog.subject_type(), datetime.now().isoformat(), template_id, self.user.id),
        )
        db.commit()
        self._load_templates()

