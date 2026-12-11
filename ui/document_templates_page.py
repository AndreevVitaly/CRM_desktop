"""Конструктор пользовательских шаблонов документов."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from models.db_models import DocumentTemplate, User, db
from ui.styles import get_colors, get_main_stylesheet


SOURCE_FIELDS = [
    ("Категория АА → Позывной", "patient.callsign"),
    ("Категория АА → Личный номер", "patient.personal_number"),
    ("Категория АА → Отделение", "patient.department"),
    ("Категория АА → Тип", "patient.patient_type"),
    ("Документ → Дата создания", "document.created_at"),
    ("Документ → Дата документа", "document.doc_date"),
    ("Документ → Номер", "document.doc_number"),
    ("Документ → Вид документа", "document.doc_type"),
    ("Документ → Краткое содержание", "document.summary"),
    ("Встреча → Дата и время", "encounter.started_at"),
    ("Встреча → Работник", "encounter.doctor"),
    ("Встреча → Статус", "encounter.status"),
    ("Встреча → Причина", "encounter.reason"),
    ("Встреча → Результат", "encounter.meeting_result"),
    ("Встреча → Информация", "encounter.patient_info"),
    ("Встреча → Принятые меры", "encounter.patient_measures"),
    ("Признак → Название", "group.name"),
    ("План → Описание", "plan.summary"),
    ("Пункт плана → Мероприятие", "plan_item.event"),
    ("Пункт плана → Срок выполнения", "plan_item.due_date"),
    ("КМ → Суть информации", "km.information"),
    ("КМ → Принятые меры", "km.measures"),
]


class TemplateDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Новый шаблон документа")
        self.setMinimumWidth(480)

        layout = QFormLayout(self)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Например: Справка о встрече")
        self.format_combo = QComboBox()
        self.format_combo.addItem("WORD и EXCEL", "WORD, EXCEL")
        self.format_combo.addItem("Только WORD", "WORD")
        self.format_combo.addItem("Только EXCEL", "EXCEL")
        layout.addRow("Название шаблона", self.name_input)
        layout.addRow("Форматы", self.format_combo)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def values(self):
        return self.name_input.text().strip(), self.format_combo.currentData()


class TemplateFieldsDialog(QDialog):
    def __init__(self, template, parent=None):
        super().__init__(parent)
        self.template = template
        self.setWindowTitle(f"Поля шаблона: {template.name}")
        self.setMinimumWidth(760)
        layout = QVBoxLayout(self)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Источник данных", "Подпись в документе"])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.setMinimumHeight(220)
        layout.addWidget(self.table)
        buttons = QHBoxLayout()
        add_button = QPushButton("Добавить поле")
        add_button.clicked.connect(self._add_field)
        remove_button = QPushButton("Удалить поле")
        remove_button.clicked.connect(self._remove_field)
        buttons.addWidget(add_button)
        buttons.addWidget(remove_button)
        buttons.addStretch()
        layout.addLayout(buttons)
        dialog_buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        dialog_buttons.button(QDialogButtonBox.StandardButton.Save).setText("Сохранить")
        dialog_buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        dialog_buttons.accepted.connect(self._save)
        dialog_buttons.rejected.connect(self.reject)
        layout.addWidget(dialog_buttons)
        self._load_fields()

    def _load_fields(self):
        rows = db.fetchall(
            "SELECT name, source_key FROM document_template_fields WHERE template_id = ? ORDER BY order_num, id",
            (self.template.id,),
        )
        for row in rows:
            self._append_row(row["source_key"] or row["name"], row["name"])

    def _append_row(self, source_key="patient.callsign", label=""):
        row = self.table.rowCount()
        self.table.insertRow(row)
        combo = QComboBox()
        for source_label, key in SOURCE_FIELDS:
            combo.addItem(source_label, key)
        combo.setMinimumWidth(280)
        combo.setMinimumHeight(30)
        index = combo.findData(source_key)
        combo.setCurrentIndex(index if index >= 0 else 0)
        colors = get_colors()
        combo.setStyleSheet(
            f"""
            QComboBox {{
                color: {colors['text']};
                background-color: {colors['surface']};
                border: 1px solid {colors['line']};
                padding: 4px 8px;
            }}
            QComboBox QAbstractItemView {{
                color: {colors['text']};
                background-color: {colors['surface']};
                selection-background-color: {colors['accent']};
            }}
            """
        )
        self.table.setCellWidget(row, 1, combo)
        self.table.setItem(row, 1, QTableWidgetItem(label or combo.currentText().split(" → ")[-1]))
        self.table.setCellWidget(row, 0, combo)

    def _add_field(self):
        self._append_row()

    def _remove_field(self):
        row = self.table.currentRow()
        if row >= 0:
            self.table.removeRow(row)

    def _save(self):
        fields = []
        for row in range(self.table.rowCount()):
            combo = self.table.cellWidget(row, 0)
            label_item = self.table.item(row, 1)
            label = label_item.text().strip() if label_item else ""
            fields.append((combo.currentData(), label or combo.currentText().split(" → ")[-1], row + 1))
        db.execute("DELETE FROM document_template_fields WHERE template_id = ?", (self.template.id,))
        for source_key, label, order_num in fields:
            db.execute(
                "INSERT INTO document_template_fields (template_id, name, source_key, field_type, order_num, required) VALUES (?, ?, ?, ?, ?, ?)",
                (self.template.id, label, source_key, "source", order_num, 0),
            )
        db.commit()
        self.accept()


class DocumentTemplatesPage(QWidget):
    def __init__(self, user: User):
        super().__init__()
        self.user = user
        self.templates = []
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("Конструктор документов")
        title.setObjectName("pageTitle")
        layout.addWidget(title)

        subtitle = QLabel(
            "Создавайте собственные шаблоны для документов конкретной категории АА."
        )
        subtitle.setObjectName("muted")
        layout.addWidget(subtitle)

        toolbar = QFrame()
        toolbar.setObjectName("card")
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(12, 12, 12, 12)

        add_button = QPushButton("Создать шаблон")
        add_button.clicked.connect(self._add_template)
        toolbar_layout.addWidget(add_button)
        fields_button = QPushButton("Настроить поля")
        fields_button.clicked.connect(self._edit_fields)
        toolbar_layout.addWidget(fields_button)
        delete_button = QPushButton("Удалить шаблон")
        delete_button.clicked.connect(self._delete_template)
        toolbar_layout.addWidget(delete_button)
        toolbar_layout.addStretch()
        layout.addWidget(toolbar)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Название шаблона", "Форматы", "Поля"])
        template_header = self.table.horizontalHeader()
        template_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        template_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        template_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(1, 150)
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table, 1)

        self.setStyleSheet(get_main_stylesheet())
        self._load_templates()

    def _load_templates(self):
        self.templates = DocumentTemplate.get_all(self.user)
        self.table.setRowCount(0)
        for template in self.templates:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(template.name))
            self.table.setItem(row, 1, QTableWidgetItem(template.formats))
            fields = db.fetchall(
                "SELECT name FROM document_template_fields WHERE template_id = ? ORDER BY order_num, id",
                (template.id,),
            )
            self.table.setItem(row, 2, QTableWidgetItem(", ".join(field["name"] for field in fields) or "Поля не добавлены"))

    def _add_template(self):
        dialog = TemplateDialog(self)
        if not dialog.exec():
            return
        name, formats = dialog.values()
        if not name:
            QMessageBox.warning(self, "Конструктор документов", "Укажите название шаблона.")
            return
        DocumentTemplate(name=name, formats=formats, created_by_id=self.user.id).save()
        self._load_templates()

    def _selected_template(self):
        row = self.table.currentRow()
        return self.templates[row] if 0 <= row < len(self.templates) else None

    def _edit_fields(self):
        template = self._selected_template()
        if not template:
            QMessageBox.information(self, "Конструктор документов", "Выберите шаблон.")
            return
        if TemplateFieldsDialog(template, self).exec():
            self._load_templates()

    def _delete_template(self):
        template = self._selected_template()
        if not template:
            QMessageBox.information(self, "Конструктор документов", "Выберите шаблон.")
            return
        answer = QMessageBox.question(self, "Удаление шаблона", f"Удалить шаблон «{template.name}»?")
        if answer == QMessageBox.StandardButton.Yes:
            db.execute("DELETE FROM document_template_fields WHERE template_id = ?", (template.id,))
            db.execute("DELETE FROM document_templates WHERE id = ?", (template.id,))
            db.commit()
            self._load_templates()

