"""Конструктор пользовательских шаблонов документов."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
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

from models.db_models import DocumentTemplate, User, Patient, Document, Encounter, db
from datetime import datetime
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

    def update_theme(self):
        self.setStyleSheet(get_main_stylesheet())


class TemplateFieldsDialog(QDialog):
    def __init__(self, template, parent=None):
        super().__init__(parent)
        self.template = template
        self.setWindowTitle(f"Поля шаблона: {template.name}")
        self.setMinimumWidth(900)
        self.setStyleSheet(get_main_stylesheet())
        layout = QVBoxLayout(self)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Источник данных", "Подпись в документе"])
        self.table.setAlternatingRowColors(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(1, 280)
        self.table.verticalHeader().setDefaultSectionSize(44)
        self.table.setMinimumHeight(220)
        layout.addWidget(self.table)
        buttons = QHBoxLayout()
        add_button = QPushButton("Добавить поле")
        add_button.setObjectName("secondaryBtn")
        add_button.clicked.connect(self._add_field)
        remove_button = QPushButton("Удалить поле")
        remove_button.setObjectName("dangerBtn")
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

    def update_theme(self):
        self.setStyleSheet(get_main_stylesheet())
        colors = get_colors()
        for combo in self.findChildren(QComboBox, "templateFieldCombo"):
            combo.setStyleSheet(self._combo_style(colors))

    @staticmethod
    def _combo_style(colors):
        return f"""
            QComboBox#templateFieldCombo {{
                color: {colors['text']}; background-color: transparent;
                selection-background-color: transparent; border: none;
                border-radius: 0; padding: 0 8px; margin: 0; min-height: 0;
            }}
            QComboBox#templateFieldCombo:hover,
            QComboBox#templateFieldCombo:focus,
            QComboBox#templateFieldCombo:on {{ background-color: transparent; }}
            QComboBox#templateFieldCombo::drop-down {{ width: 24px; border: none; }}
            QComboBox#templateFieldCombo::item,
            QComboBox#templateFieldCombo QAbstractItemView::item {{ background-color: transparent; }}
            QComboBox#templateFieldCombo QAbstractItemView {{
                color: {colors['text']}; background-color: {colors['surface']};
                selection-background-color: {colors['accent']};
            }}
        """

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
        for item_index in range(combo.count()):
            combo.setItemData(
                item_index,
                Qt.GlobalColor.transparent,
                Qt.ItemDataRole.BackgroundRole,
            )
        combo.setMinimumWidth(280)
        combo.setFixedHeight(44)
        combo.setObjectName("templateFieldCombo")
        combo.setFrame(False)
        combo.setAutoFillBackground(False)
        index = combo.findData(source_key)
        combo.setCurrentIndex(index if index >= 0 else 0)
        colors = get_colors()
        combo.setStyleSheet(
            f"""
            QComboBox#templateFieldCombo {{
                color: {colors['text']};
                background-color: transparent;
                selection-background-color: transparent;
                border: none;
                border-radius: 0;
                padding: 0 8px 0 8px;
                margin: 0;
                min-height: 0;
            }}
            QComboBox#templateFieldCombo:hover,
            QComboBox#templateFieldCombo:focus,
            QComboBox#templateFieldCombo:on {{
                background-color: transparent;
            }}
            QComboBox#templateFieldCombo::item,
            QComboBox#templateFieldCombo QAbstractItemView::item {{
                background-color: transparent;
            }}
            QComboBox#templateFieldCombo::drop-down {{
                width: 24px;
                border: none;
            }}
            QComboBox#templateFieldCombo QAbstractItemView {{
                color: {colors['text']};
                background-color: {colors['surface']};
                selection-background-color: {colors['accent']};
            }}
            """
        )
        label_item = QTableWidgetItem(label or combo.currentText().split(" → ")[-1])
        label_item.setTextAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.table.setItem(row, 1, label_item)
        combo.setMinimumWidth(280)
        combo.setCursor(Qt.CursorShape.PointingHandCursor)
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
            cell = self.table.cellWidget(row, 0)
            combo = cell.findChild(QComboBox) if cell else None
            if isinstance(cell, QComboBox):
                combo = cell
            if combo is None:
                continue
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


class TemplateGenerateDialog(QDialog):
    """Выбор исходных записей и формирование документа по шаблону."""
    def __init__(self, template, user, parent=None):
        super().__init__(parent)
        self.template, self.user = template, user
        self.setWindowTitle(f"Формирование документа: {template.name}")
        self.setMinimumWidth(560)
        self.setStyleSheet(get_main_stylesheet())
        self.patient_combo = QComboBox(); self.doctor_combo = QComboBox()
        self.document_combo = QComboBox(); self.encounter_combo = QComboBox()
        self.patients = Patient.get_all(user)
        for p in self.patients:
            self.patient_combo.addItem(f"{p.callsign}  ({p.personal_number})", p)
        self.doctors = User.get_by_role(User.ROLE_DOCTOR)
        for u in self.doctors:
            self.doctor_combo.addItem(u.display_name if hasattr(u, "display_name") else f"{u.last_name} {u.first_name}", u)
        self._refresh_related()
        form = QFormLayout(self)
        form.addRow("Пациент / категория АА", self.patient_combo)
        form.addRow("Работник", self.doctor_combo)
        form.addRow("Документ", self.document_combo)
        form.addRow("Встреча", self.encounter_combo)
        self.patient_combo.currentIndexChanged.connect(self._refresh_related)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Сформировать")
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _refresh_related(self):
        patient = self.patient_combo.currentData()
        self.doctor_combo.clear()
        self.document_combo.clear(); self.encounter_combo.clear()
        if not patient: return
        # Работники выбираются только из отделения пациента — категории не пересекаются.
        doctors = User.get_doctors_by_department(patient.department)
        for u in doctors:
            name = getattr(u, "display_name", "") or f"{u.last_name} {u.first_name}"
            self.doctor_combo.addItem(name, u)
        for d in Document.get_by_patient(patient.id):
            self.document_combo.addItem(f"{d.doc_date or ''} — {d.summary or d.doc_type}", d)
        for e in Encounter.get_by_patient(patient.id):
            self.encounter_combo.addItem(f"{e.started_at:%d.%m.%Y %H:%M} — {e.reason or e.status_display}", e)

    def values(self):
        return (self.patient_combo.currentData(), self.doctor_combo.currentData(),
                self.document_combo.currentData(), self.encounter_combo.currentData())


def _template_value(key, patient, doctor, document, encounter):
    obj, attr = key.split(".", 1)
    source = {"patient": patient, "document": document, "encounter": encounter}.get(obj)
    if obj == "group" or obj == "plan" or obj == "plan_item" or obj == "km":
        return ""
    if attr == "doctor":
        return (doctor.last_name + " " + doctor.first_name) if doctor else ""
    if not source: return ""
    value = getattr(source, attr, "")
    if attr == "department" and hasattr(source, "department_display"): value = source.department_display
    if isinstance(value, (datetime,)):
        value = value.strftime("%d.%m.%Y %H:%M")
    return "" if value is None else str(value)


def generate_template_file(template, fields, values, path):
    patient, doctor, document, encounter = values
    rows = [(label or key, _template_value(key, patient, doctor, document, encounter)) for key, label in fields]
    if path.lower().endswith(".xlsx"):
        from openpyxl import Workbook
        wb = Workbook(); ws = wb.active; ws.title = template.name[:31]
        ws.append(["Поле", "Значение"])
        for row in rows: ws.append(list(row))
        ws.column_dimensions["A"].width = 38; ws.column_dimensions["B"].width = 70
        wb.save(path)
    else:
        from docx import Document as WordDocument
        doc = WordDocument(); doc.add_heading(template.name, 0)
        for label, value in rows: doc.add_paragraph(f"{label}: {value}")
        doc.save(path)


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
        generate_button = QPushButton("Сформировать документ")
        generate_button.setObjectName("primaryBtn")
        generate_button.clicked.connect(self._generate_document)
        toolbar_layout.addWidget(generate_button)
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

    def update_theme(self):
        """Обновляет палитру страницы после переключения темы."""
        self.setStyleSheet(get_main_stylesheet())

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

    def _generate_document(self):
        template = self._selected_template()
        if not template:
            QMessageBox.information(self, "Конструктор документов", "Выберите шаблон.")
            return
        rows = db.fetchall(
            "SELECT name, source_key FROM document_template_fields WHERE template_id = ? ORDER BY order_num, id",
            (template.id,),
        )
        if not rows:
            QMessageBox.information(self, "Конструктор документов", "Сначала добавьте поля в шаблон.")
            return
        dialog = TemplateGenerateDialog(template, self.user, self)
        if not dialog.exec():
            return
        values = dialog.values()
        if not values[0]:
            QMessageBox.warning(self, "Конструктор документов", "Выберите пациента или категорию АА.")
            return
        formats = (template.formats or "WORD").upper()
        ext = ".xlsx" if formats == "EXCEL" else ".docx"
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить сформированный документ", template.name + ext,
            "Документы Word (*.docx);;Таблицы Excel (*.xlsx)"
        )
        if not path:
            return
        try:
            fields = [(r["source_key"], r["name"]) for r in rows]
            generate_template_file(template, fields, values, path)
            patient, doctor, document, encounter = values
            rendered = [(label or key, _template_value(key, patient, doctor, document, encounter)) for key, label in fields]
            summary = "\n".join(f"{label}: {value}" for label, value in rendered)
            # Шаблонный документ становится обычной записью общей таблицы документов.
            # Автором всегда является текущий пользователь (в том числе Lead),
            # а выбранный работник хранится в содержимом/поле встречи.
            saved = Document(
                patient_id=patient.id,
                classification="NS",
                doc_date=datetime.now().date(),
                author_id=self.user.id,
                doc_type=template.name,
                summary=summary,
                location=path,
                patient_personal_number=patient.personal_number,
                encounter_id=encounter.id if encounter else None,
            )
            saved.save()
            QMessageBox.information(self, "Конструктор документов", f"Документ сохранён в общей таблице документов и в файле:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка формирования документа", str(exc))

