from ui.persistent_table import QTableWidget
"""Конструктор пользовательских шаблонов документов."""

import json
from html import escape as html_escape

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
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidgetItem,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QTextBrowser,
    QTextEdit,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
)

from models.db_models import (
    DocumentTemplate, User, Patient, Document, Encounter, EncounterGroup,
    Plan, TreatmentPlanItem, KmRecord,
)
from datetime import date, datetime
from ui.styles import get_colors, get_main_stylesheet


class _ActiveDatabaseProxy:
    def __getattr__(self, name):
        from models import db_models
        return getattr(db_models.db, name)


db = _ActiveDatabaseProxy()


SOURCE_FIELDS = [
    ("\u0420\u0443\u0447\u043d\u043e\u0435 \u043f\u043e\u043b\u0435 \u2192 \u0422\u0435\u043a\u0441\u0442", "custom.text"),
    ("\u0420\u0443\u0447\u043d\u043e\u0435 \u043f\u043e\u043b\u0435 \u2192 \u041c\u043d\u043e\u0433\u043e\u0441\u0442\u0440\u043e\u0447\u043d\u044b\u0439 \u0442\u0435\u043a\u0441\u0442", "custom.multiline"),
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
    ("\u0412\u0441\u0442\u0440\u0435\u0447\u0430 \u2192 \u0418\u043d\u0444\u043e\u0440\u043c\u0430\u0446\u0438\u044f", "encounter.patient_info"),
    ("Встреча → Принятые меры", "encounter.patient_measures"),
    ("Признак → Название", "group.name"),
    ("План → Описание", "plan.summary"),
    ("Пункт плана → Мероприятие", "plan_item.event"),
    ("Пункт плана → Срок выполнения", "plan_item.due_date"),
    ("КМ → Суть информации", "km.information"),
    ("КМ → Принятые меры", "km.measures"),
    ("\u041f\u0443\u043d\u043a\u0442 \u043f\u043b\u0430\u043d\u0430 \u2192 \u041f\u043e\u0440\u044f\u0434\u043e\u043a", "plan_item.order_num"),
    ("\u041f\u0443\u043d\u043a\u0442 \u043f\u043b\u0430\u043d\u0430 \u2192 \u0412\u044b\u043f\u043e\u043b\u043d\u0435\u043d", "plan_item.is_completed"),

    ("\u041a\u0430\u0442\u0435\u0433\u043e\u0440\u0438\u044f \u0410\u0410 \u2192 \u0414\u0430\u0442\u0430 \u0440\u043e\u0436\u0434\u0435\u043d\u0438\u044f", "patient.birth_date"),
    ("\u041a\u0430\u0442\u0435\u0433\u043e\u0440\u0438\u044f \u0410\u0410 \u2192 \u041f\u043e\u043b", "patient.gender"),
    ("\u041a\u0430\u0442\u0435\u0433\u043e\u0440\u0438\u044f \u0410\u0410 \u2192 \u0422\u0435\u043b\u0435\u0444\u043e\u043d", "patient.phone"),
    ("\u041a\u0430\u0442\u0435\u0433\u043e\u0440\u0438\u044f \u0410\u0410 \u2192 \u041f\u043e\u043b\u0438\u0441 \u041e\u041c\u0421", "patient.insurance_number"),
    ("\u041a\u0430\u0442\u0435\u0433\u043e\u0440\u0438\u044f \u0410\u0410 \u2192 \u041c\u0435\u0441\u0442\u043e \u0440\u0430\u0431\u043e\u0442\u044b", "patient.employer"),
    ("\u041a\u0430\u0442\u0435\u0433\u043e\u0440\u0438\u044f \u0410\u0410 \u2192 \u0410\u0434\u0440\u0435\u0441", "patient.address"),
    ("\u0414\u043e\u043a\u0443\u043c\u0435\u043d\u0442 \u2192 \u0413\u0440\u0438\u0444 \u0441\u0435\u043a\u0440\u0435\u0442\u043d\u043e\u0441\u0442\u0438", "document.classification_display"),
    ("\u0414\u043e\u043a\u0443\u043c\u0435\u043d\u0442 \u2192 \u041c\u0435\u0441\u0442\u043e \u0445\u0440\u0430\u043d\u0435\u043d\u0438\u044f", "document.location"),
    ("\u0412\u0441\u0442\u0440\u0435\u0447\u0430 \u2192 \u0414\u0430\u0442\u0430 \u0437\u0430\u0432\u0435\u0440\u0448\u0435\u043d\u0438\u044f", "encounter.finished_at"),
    ("\u0412\u0441\u0442\u0440\u0435\u0447\u0430 \u2192 \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435", "encounter.meeting_description"),
    ("\u0412\u0441\u0442\u0440\u0435\u0447\u0430 \u2192 \u0417\u0430\u0434\u0430\u0447\u0438 \u043a\u0430\u0442\u0435\u0433\u043e\u0440\u0438\u0438 \u0410\u0410", "encounter.patient_tasks"),
    ("\u0412\u0441\u0442\u0440\u0435\u0447\u0430 \u2192 \u041e\u0431\u0449\u0438\u0435 \u043c\u0435\u0440\u043e\u043f\u0440\u0438\u044f\u0442\u0438\u044f", "encounter.general_measures"),
    ("\u041f\u0440\u0438\u0437\u043d\u0430\u043a \u2192 \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435", "group.description"),
    ("\u041f\u043b\u0430\u043d \u2192 \u041d\u0430\u0437\u0432\u0430\u043d\u0438\u0435", "plan.title"),
    ("\u041f\u043b\u0430\u043d \u2192 \u0422\u0438\u043f", "plan.plan_type"),
    ("\u041f\u043b\u0430\u043d \u2192 \u0421\u0442\u0430\u0442\u0443\u0441", "plan.status"),
    ("\u041f\u043b\u0430\u043d \u2192 \u0413\u043e\u0434 \u043f\u0435\u0440\u0438\u043e\u0434\u0430", "plan.period_year"),
    ("\u041f\u043b\u0430\u043d \u2192 \u041d\u0430\u0447\u0430\u043b\u043e \u043f\u0435\u0440\u0438\u043e\u0434\u0430", "plan.period_start"),
    ("\u041f\u043b\u0430\u043d \u2192 \u041e\u043a\u043e\u043d\u0447\u0430\u043d\u0438\u0435 \u043f\u0435\u0440\u0438\u043e\u0434\u0430", "plan.period_end"),
    ("\u041f\u0443\u043d\u043a\u0442 \u043f\u043b\u0430\u043d\u0430 \u2192 \u041f\u043e\u0440\u044f\u0434\u043e\u043a", "plan_item.order_num"),
    ("\u041f\u0443\u043d\u043a\u0442 \u043f\u043b\u0430\u043d\u0430 \u2192 \u0412\u044b\u043f\u043e\u043b\u043d\u0435\u043d", "plan_item.is_completed"),
    ("\u041a\u041c \u2192 \u041f\u043e\u0437\u044b\u0432\u043d\u043e\u0439", "km.callsign"),
    ("\u041a\u041c \u2192 \u041b\u0438\u0447\u043d\u044b\u0439 \u043d\u043e\u043c\u0435\u0440", "km.personal_number"),
    ("\u041a\u041c \u2192 \u041d\u043e\u043c\u0435\u0440 \u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442\u0430", "km.document_number"),
    ("\u041a\u041c \u2192 \u0414\u043e\u043b\u0436\u043d\u043e\u0441\u0442\u044c", "km.position"),
    ("\u041a\u041c \u2192 \u0424\u0418\u041e", "km.full_name"),
    ("\u041a\u041c \u2192 \u0414\u0430\u0442\u0430 \u0440\u043e\u0436\u0434\u0435\u043d\u0438\u044f", "km.birth_date"),
    ("\u041a\u041c \u2192 \u041c\u0435\u0441\u0442\u043e \u0440\u0430\u0431\u043e\u0442\u044b", "km.workplace"),
    ("\u041a\u041c \u2192 \u0414\u0430\u0442\u0430 \u0441\u043e\u0437\u0434\u0430\u043d\u0438\u044f", "km.created_at"),

    ("\u0414\u0440\u0443\u0433\u043e\u0439 \u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442 \u2192 \u041d\u043e\u043c\u0435\u0440", "document_ref.doc_number"),
    ("\u0414\u0440\u0443\u0433\u043e\u0439 \u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442 \u2192 \u0414\u0430\u0442\u0430", "document_ref.doc_date"),
    ("\u0414\u0440\u0443\u0433\u043e\u0439 \u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442 \u2192 \u0412\u0438\u0434", "document_ref.doc_type"),
    ("\u0414\u0440\u0443\u0433\u043e\u0439 \u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442 \u2192 \u041a\u0440\u0430\u0442\u043a\u043e\u0435 \u0441\u043e\u0434\u0435\u0440\u0436\u0430\u043d\u0438\u0435", "document_ref.summary"),
]

SOURCE_TABLES = {
    "patient": "patients", "document": "documents", "document_ref": "documents",
    "encounter": "encounters", "group": "encounter_groups", "plan": "plans",
    "plan_item": "treatment_plan_items", "km": "km_records", "doctor": "users",
    "custom": "",
}
SOURCE_COLUMN_ALIASES = {
    ("plan", "summary"): "description",
    ("km", "information"): "info_essence",
    ("km", "measures"): "measures_taken",
    ("document", "classification_display"): "classification",
    ("encounter", "doctor"): "doctor_id",
}
SOURCE_RELATIONS = [
    ("patient_doctor", "patient", "doctor", "department", "department", "Категория АА → работник отделения"),
    ("patient_encounter", "patient", "encounter", "id", "patient_id", "Категория АА → встречи"),
    ("patient_document", "patient", "document", "id", "patient_id", "Категория АА → документы"),
    ("patient_document_ref", "patient", "document_ref", "id", "patient_id", "Категория АА → связанный документ"),
    ("patient_plan", "patient", "plan", "id", "patient_id", "Категория АА → планы"),
    ("patient_plan_item", "patient", "plan_item", "id", "patient_id", "Категория АА → пункты плана"),
    ("plan_item", "plan", "plan_item", "id", "plan_id", "План → пункты плана"),
    ("encounter_document", "encounter", "document", "id", "encounter_id", "Встреча → связанный документ"),
    ("encounter_km", "encounter", "km", "id", "encounter_id", "Встреча → запись КМ"),
    ("document_km", "document", "km", "id", "document_id", "Документ → запись КМ"),
    ("encounter_doctor", "encounter", "doctor", "doctor_id", "id", "Встреча → работник"),
]


def ensure_document_source_catalog():
    """Seed the DB registry from the code-reviewed allowlist; keep user enabled flags."""
    for order_num, (label, source_key) in enumerate(SOURCE_FIELDS, 1):
        entity, attribute = source_key.split(".", 1) if "." in source_key else ("", source_key)
        table_name = SOURCE_TABLES.get(entity, "")
        column_name = SOURCE_COLUMN_ALIASES.get((entity, attribute), attribute) if table_name else ""
        manual = entity == "custom"
        value_type = "date" if attribute.endswith("date") or attribute.endswith("_at") else "text"
        if attribute in {"order_num", "period_year"}:
            value_type = "number"
        elif attribute == "is_completed":
            value_type = "boolean"
        db.execute(
            """INSERT OR IGNORE INTO document_source_fields
               (source_key, entity_key, table_name, column_name, display_name, value_type, is_manual, sort_order)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (source_key, entity, table_name, column_name, label, value_type, int(manual), order_num),
        )
    for relation in SOURCE_RELATIONS:
        db.execute(
            """INSERT OR IGNORE INTO document_source_relations
               (relation_key, parent_entity, child_entity, parent_attribute, child_attribute, display_name)
               VALUES (?, ?, ?, ?, ?, ?)""",
            relation,
        )
    db.execute(
        """UPDATE document_template_fields SET source_field_id = (
               SELECT id FROM document_source_fields WHERE source_key = document_template_fields.source_key
           ) WHERE source_field_id IS NULL AND source_key <> ''"""
    )
    db.commit()


def filter_related_records(entity, records, selected_sources, relations):
    """Apply enabled, catalogued entity links to a prepared record list."""
    filtered = list(records)
    for relation in relations:
        if relation["child_entity"] != entity:
            continue
        parent = selected_sources.get(relation["parent_entity"])
        if parent is None:
            continue
        parent_value = getattr(parent, relation["parent_attribute"], None)
        filtered = [
            record for record in filtered
            if getattr(record, relation["child_attribute"], None) == parent_value
        ]
    return filtered


def configured_template_relations(template, all_relations):
    """Return the template's explicit tree, or legacy catalog relations if unset."""
    try:
        tree = json.loads(getattr(template, "data_tree_json", "") or "{}")
    except (TypeError, ValueError):
        tree = {}
    if not isinstance(tree, dict) or not tree.get("configured"):
        return list(all_relations), False
    keys = set(tree.get("relations", []))
    return [row for row in all_relations if row["relation_key"] in keys], True


def save_document_template_values(document_id, fields, values):
    """Keep a normalized, immutable field-value/source snapshot alongside JSON compatibility data."""
    source_records = values.get("__source_records__", {})
    with db.transaction():
        db.execute("DELETE FROM document_template_values WHERE document_id = ?", (document_id,))
        for field_id, label, source_key, _field_type in fields:
            entity = source_key.split(".", 1)[0] if "." in (source_key or "") else "custom"
            record_id = source_records.get(entity)
            current_field = db.fetchone("SELECT id FROM document_template_fields WHERE id = ?", (field_id,))
            db.execute(
                """INSERT INTO document_template_values
                   (document_id, template_field_id, field_key, field_label, value, source_entity, source_record_id, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    document_id, current_field["id"] if current_field else None,
                    source_key or "", label or "", str(values.get(str(field_id), "") or ""),
                    entity, record_id, datetime.now().isoformat(),
                ),
            )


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


class DocumentSourceCatalogDialog(QDialog):
    """View and enable the approved fields and relations exposed to templates."""

    def __init__(self, parent=None):
        super().__init__(parent)
        ensure_document_source_catalog()
        self.setWindowTitle("Источники и связи конструктора")
        self.resize(1040, 620)
        self.setStyleSheet(get_main_stylesheet())
        root = QVBoxLayout(self)
        root.addWidget(QLabel("В шаблоны доступны только зарегистрированные источники. Таблицы и колонки задаются проверенным каталогом."))
        tabs = QTabWidget()
        root.addWidget(tabs, 1)
        self.sources_table = QTableWidget(0, 6)
        self.sources_table.setHorizontalHeaderLabels(["Доступно", "Поле", "Сущность", "Таблица", "Колонка", "Тип"])
        self.sources_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for column in (0, 2, 3, 4, 5):
            self.sources_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        self.sources_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tabs.addTab(self.sources_table, "Поля и источники")

        self.relations_table = QTableWidget(0, 5)
        self.relations_table.setHorizontalHeaderLabels(["Доступно", "Связь", "Откуда", "Куда", "Ключ связи"])
        self.relations_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for column in (0, 2, 3, 4):
            self.relations_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        self.relations_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tabs.addTab(self.relations_table, "Связи записей")

        for row in db.fetchall("SELECT * FROM document_source_fields ORDER BY sort_order, display_name"):
            index = self.sources_table.rowCount()
            self.sources_table.insertRow(index)
            enabled = QTableWidgetItem()
            enabled.setFlags(enabled.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            enabled.setCheckState(Qt.CheckState.Checked if row["enabled"] else Qt.CheckState.Unchecked)
            enabled.setData(Qt.ItemDataRole.UserRole, row["id"])
            self.sources_table.setItem(index, 0, enabled)
            values = [row["display_name"], row["entity_key"] or "Ручной ввод", row["table_name"] or "—", row["column_name"] or "—", row["value_type"]]
            for column, value in enumerate(values, 1):
                self.sources_table.setItem(index, column, QTableWidgetItem(str(value)))
        for row in db.fetchall("SELECT * FROM document_source_relations ORDER BY parent_entity, child_entity"):
            index = self.relations_table.rowCount()
            self.relations_table.insertRow(index)
            enabled = QTableWidgetItem()
            enabled.setFlags(enabled.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            enabled.setCheckState(Qt.CheckState.Checked if row["enabled"] else Qt.CheckState.Unchecked)
            enabled.setData(Qt.ItemDataRole.UserRole, row["id"])
            self.relations_table.setItem(index, 0, enabled)
            values = [row["display_name"], row["parent_entity"], row["child_entity"], f"{row['parent_attribute']} → {row['child_attribute']}"]
            for column, value in enumerate(values, 1):
                self.relations_table.setItem(index, column, QTableWidgetItem(str(value)))

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Сохранить доступность")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Закрыть")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _save(self):
        for table, table_name in ((self.sources_table, "document_source_fields"), (self.relations_table, "document_source_relations")):
            for row in range(table.rowCount()):
                item = table.item(row, 0)
                db.execute(
                    f"UPDATE {table_name} SET enabled = ?, updated_at = ? WHERE id = ?",
                    (int(item.checkState() == Qt.CheckState.Checked), datetime.now().isoformat(), item.data(Qt.ItemDataRole.UserRole)),
                )
        db.commit()
        self.accept()


class _TemplateLabelDelegate(QStyledItemDelegate):
    def createEditor(self, parent, option, index):
        editor = QLineEdit(parent)
        editor.setFixedHeight(30)
        editor.setStyleSheet("QLineEdit { padding: 2px 8px; margin: 0; border: 1px solid #2563eb; border-radius: 4px; background: palette(base); }")
        return editor

    def updateEditorGeometry(self, editor, option, index):
        # QTableWidget's global item padding is large; the default delegate
        # applies it again to the editor rect, which makes the field jump down.
        rect = option.rect
        editor.setGeometry(
            rect.x() + 4,
            rect.y() + (rect.height() - editor.height()) // 2,
            max(1, rect.width() - 8),
            editor.height(),
        )


class TemplateFieldsDialog(QDialog):
    def __init__(self, template, parent=None):
        super().__init__(parent)
        self.template = template
        ensure_document_source_catalog()
        self.source_catalog = db.fetchall("SELECT source_key, display_name, enabled FROM document_source_fields ORDER BY sort_order, id")
        self.setWindowTitle(f"Поля шаблона: {template.name}")
        self.setMinimumWidth(900)
        self.setStyleSheet(get_main_stylesheet())
        layout = QVBoxLayout(self)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Источник данных", "Подпись в документе", "Обязательное"])
        self.table.setAlternatingRowColors(False)
        self.table.setWordWrap(False)
        # The global table stylesheet adds large cell padding. Qt reuses that
        # padding when creating the inline editor, leaving only a narrow strip
        # for the text. Keep a dedicated, comfortably sized editor for labels.
        self.table.setItemDelegateForColumn(1, _TemplateLabelDelegate(self.table))
        self.table.setEditTriggers(
            QTableWidget.EditTrigger.DoubleClicked
            | QTableWidget.EditTrigger.EditKeyPressed
        )
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setColumnWidth(1, 320)
        self.table.verticalHeader().setDefaultSectionSize(44)
        self.table.verticalHeader().setFixedWidth(42)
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
            "SELECT id, name, source_key, field_type, order_num, required FROM document_template_fields WHERE template_id = ? ORDER BY order_num, id",
            (self.template.id,),
        )
        for row in rows:
            self._append_row(
                row["source_key"] or row["name"], row["name"], row["id"], row["field_type"], bool(row["required"])
            )

    def _append_row(self, source_key="patient.callsign", label="", field_id=None, field_type="source", required=False):
        row = self.table.rowCount()
        self.table.insertRow(row)
        combo = QComboBox()
        sources = self.source_catalog
        if field_id:
            sources = [item for item in sources if item["enabled"] or item["source_key"] == source_key]
        else:
            sources = [item for item in sources if item["enabled"]]
        for source in sources:
            combo.addItem(source["display_name"], source["source_key"])
        for item_index in range(combo.count()):
            combo.setItemData(
                item_index,
                Qt.GlobalColor.transparent,
                Qt.ItemDataRole.BackgroundRole,
            )
        combo.setMinimumWidth(280)
        combo.setFixedHeight(44)
        combo.setObjectName("templateFieldCombo")
        combo.setProperty("templateFieldId", field_id)
        combo.setProperty("templateFieldType", field_type or "source")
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
        label_item = QTableWidgetItem(label or self._source_label(combo))
        label_item.setFlags(label_item.flags() | Qt.ItemFlag.ItemIsEditable)
        label_item.setToolTip("Двойной клик позволяет изменить подпись")
        self.table.setItem(row, 1, label_item)
        required_item = QTableWidgetItem()
        required_item.setFlags(required_item.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        required_item.setCheckState(Qt.CheckState.Checked if required else Qt.CheckState.Unchecked)
        self.table.setItem(row, 2, required_item)
        combo.setMinimumWidth(280)
        combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.table.setCellWidget(row, 0, combo)

    @staticmethod
    def _source_label(combo):
        source = next(
            (title for title, key in SOURCE_FIELDS if key == combo.currentData()), ""
        )
        return source.rsplit(chr(0x2192), 1)[-1].strip() or source

    def _sync_source_label(self, combo, label_input):
        previous_default = label_input.property("sourceDefaultLabel") or ""
        if not label_input.text().strip() or label_input.text().strip() == previous_default:
            label_input.setText(self._source_label(combo))
        label_input.setProperty("sourceDefaultLabel", self._source_label(combo))

    def _add_field(self):
        self._append_row()

    def _remove_field(self):
        row = self.table.currentRow()
        if row >= 0:
            self.table.removeRow(row)

    def _save(self):
        fields = []
        retained_ids = []
        for row in range(self.table.rowCount()):
            combo = self.table.cellWidget(row, 0)
            if not isinstance(combo, QComboBox):
                continue
            label_item = self.table.item(row, 1)
            label = label_item.text().strip() if label_item else ""
            source_key = combo.currentData()
            field_type = "multiline" if source_key == "custom.multiline" else "source"
            required_item = self.table.item(row, 2)
            required = int(required_item is not None and required_item.checkState() == Qt.CheckState.Checked)
            field_id = combo.property("templateFieldId")
            source_row = db.fetchone("SELECT id, display_name FROM document_source_fields WHERE source_key = ?", (source_key,))
            if not source_row:
                QMessageBox.warning(self, "Поле шаблона", "Выбранный источник больше не зарегистрирован.")
                return
            fields.append((field_id, source_row["id"], source_key, label or source_row["display_name"], field_type, row + 1, required))
            if field_id:
                retained_ids.append(int(field_id))

        existing = db.fetchall(
            "SELECT id FROM document_template_fields WHERE template_id = ?",
            (self.template.id,),
        )
        removed_ids = {record["id"] for record in existing if record["id"] not in retained_ids}
        if removed_ids:
            try:
                layout = json.loads(self.template.layout_json or "[]")
            except (TypeError, ValueError):
                layout = []
            layout = [
                item for item in layout
                if item.get("kind") != "field" or item.get("field_id") not in removed_ids
            ]
            db.execute(
                "UPDATE document_templates SET layout_json = ? WHERE id = ?",
                (json.dumps(layout, ensure_ascii=False), self.template.id),
            )
        for record in existing:
            if record["id"] in removed_ids:
                db.execute(
                    "DELETE FROM document_template_fields WHERE id = ? AND template_id = ?",
                    (record["id"], self.template.id),
                )
        for field_id, source_field_id, source_key, label, field_type, order_num, required in fields:
            if field_id:
                db.execute(
                    "UPDATE document_template_fields SET name = ?, source_key = ?, source_field_id = ?, field_type = ?, order_num = ?, required = ? "
                    "WHERE id = ? AND template_id = ?",
                    (label, source_key, source_field_id, field_type, order_num, required, field_id, self.template.id),
                )
            else:
                db.execute(
                    "INSERT INTO document_template_fields "
                    "(template_id, name, source_key, source_field_id, field_type, order_num, required) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (self.template.id, label, source_key, source_field_id, field_type, order_num, required),
                )
        db.execute("UPDATE document_templates SET version = version + 1, updated_at = ? WHERE id = ?", (datetime.now().isoformat(), self.template.id))
        db.commit()
        self.accept()


class TemplateDataTreeDialog(QDialog):
    """Edit explicit, multi-branch data paths used during document generation."""

    ROOT_ENTITY = "patient"

    def __init__(self, template, parent=None):
        super().__init__(parent)
        self.template = template
        self.setWindowTitle(f"Дерево данных: {template.name}")
        self.resize(760, 500)
        self.setStyleSheet(get_main_stylesheet())
        root = QVBoxLayout(self)
        root.addWidget(QLabel(
            "Выберите узел и добавьте связь. От одного узла можно провести несколько ветвей; "
            "при формировании записи будут отбираться по выбранному пути."
        ))
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Путь данных", "Источник", "Следующий уровень"])
        self.tree.setColumnWidth(0, 360)
        self.tree.setColumnWidth(1, 150)
        root_item = QTreeWidgetItem(["Категория АА", "patient", "Корень"])
        root_item.setData(0, Qt.ItemDataRole.UserRole, ("root", "patient"))
        self.tree.addTopLevelItem(root_item)
        self.tree.setCurrentItem(root_item)
        self._load_tree()
        root.addWidget(self.tree, 1)

        controls = QHBoxLayout()
        add = QPushButton("Добавить ветвь")
        add.clicked.connect(self._add_branch)
        remove = QPushButton("Удалить ветвь")
        remove.setObjectName("dangerBtn")
        remove.clicked.connect(self._remove_branch)
        controls.addWidget(add)
        controls.addWidget(remove)
        controls.addStretch()
        root.addLayout(controls)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Сохранить дерево")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _relations(self):
        return db.fetchall(
            "SELECT relation_key, parent_entity, child_entity, display_name "
            "FROM document_source_relations WHERE enabled = 1 ORDER BY display_name"
        )

    def _load_tree(self):
        try:
            saved = json.loads(self.template.data_tree_json or "{}")
        except (TypeError, ValueError):
            saved = {}
        keys = saved.get("relations", []) if isinstance(saved, dict) else []
        if not keys:
            return
        relation_map = {row["relation_key"]: row for row in self._relations()}
        placed = {self.ROOT_ENTITY: self.tree.topLevelItem(0)}
        pending = list(keys)
        while pending:
            progressed = False
            for key in pending[:]:
                relation = relation_map.get(key)
                if not relation or relation["parent_entity"] not in placed:
                    continue
                parent = placed[relation["parent_entity"]]
                item = QTreeWidgetItem([
                    relation["display_name"],
                    relation["parent_entity"],
                    relation["child_entity"],
                ])
                item.setData(0, Qt.ItemDataRole.UserRole, (key, relation["child_entity"]))
                parent.addChild(item)
                placed[relation["child_entity"]] = item
                pending.remove(key)
                progressed = True
            if not progressed:
                break
        self.tree.expandAll()

    def _add_branch(self):
        parent = self.tree.currentItem() or self.tree.topLevelItem(0)
        data = parent.data(0, Qt.ItemDataRole.UserRole) or ("root", self.ROOT_ENTITY)
        parent_entity = data[1]
        existing_keys = self._selected_relation_keys()
        choices = [row for row in self._relations()
                   if row["parent_entity"] == parent_entity
                   and row["relation_key"] not in existing_keys]
        if not choices:
            QMessageBox.information(self, "Дерево данных", "Для этого узла нет доступных новых ветвей.")
            return
        labels = [row["display_name"] for row in choices]
        label, accepted = QInputDialog.getItem(self, "Новая ветвь", "Связь:", labels, 0, False)
        if not accepted:
            return
        relation = choices[labels.index(label)]
        child = QTreeWidgetItem([relation["display_name"], parent_entity, relation["child_entity"]])
        child.setData(0, Qt.ItemDataRole.UserRole, (relation["relation_key"], relation["child_entity"]))
        parent.addChild(child)
        parent.setExpanded(True)
        self.tree.setCurrentItem(child)

    def _selected_relation_keys(self):
        keys = []
        def walk(item):
            for index in range(item.childCount()):
                child = item.child(index)
                key, _entity = child.data(0, Qt.ItemDataRole.UserRole)
                keys.append(key)
                walk(child)
        walk(self.tree.topLevelItem(0))
        return keys

    def _remove_branch(self):
        item = self.tree.currentItem()
        if not item or item.parent() is None:
            QMessageBox.information(self, "Дерево данных", "Корневую категорию АА удалить нельзя.")
            return
        item.parent().removeChild(item)

    def _save(self):
        relation_keys = self._selected_relation_keys()
        db.execute(
            "UPDATE document_templates SET data_tree_json = ?, version = version + 1, updated_at = ? WHERE id = ?",
            (json.dumps({"configured": True, "root": self.ROOT_ENTITY, "relations": relation_keys}, ensure_ascii=False),
             datetime.now().isoformat(), self.template.id),
        )
        db.commit()
        self.template.data_tree_json = json.dumps(
            {"configured": True, "root": self.ROOT_ENTITY, "relations": relation_keys},
            ensure_ascii=False,
        )
        self.template.version += 1
        self.accept()


class TemplateLayoutDialog(QDialog):
    """Simple page composer: arrange fields, headings, and free text."""

    def __init__(self, template, parent=None):
        super().__init__(parent)
        self.template = template
        self.setWindowTitle(f"Макет документа: {template.name}")
        self.resize(850, 560)
        self.setStyleSheet(get_main_stylesheet())
        root = QVBoxLayout(self)
        root.addWidget(QLabel("Соберите документ из заголовков, текста и полей шаблона."))
        self.fields = db.fetchall(
            "SELECT id, name FROM document_template_fields WHERE template_id = ? ORDER BY order_num, id",
            (template.id,),
        )
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Элемент макета", "Содержимое"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 190)
        self.table.verticalHeader().setDefaultSectionSize(42)
        self.table.setStyleSheet("QTableWidget::item { padding: 3px 6px; }")
        root.addWidget(self.table, 1)
        root.addWidget(QLabel("Предпросмотр макета"))
        self.preview = QTextBrowser()
        self.preview.setMinimumHeight(110)
        self.preview.setMaximumHeight(170)
        self.preview.setStyleSheet("QTextBrowser { font-size: 9pt; padding: 8px; }")
        root.addWidget(self.preview)

        controls = QHBoxLayout()
        for caption, kind in (("Добавить поле", "field"), ("Добавить заголовок", "heading"), ("Добавить текст", "text")):
            button = QPushButton(caption)
            button.clicked.connect(lambda _checked=False, row_kind=kind: self._add_row(row_kind))
            controls.addWidget(button)
        for caption, offset in (("Выше", -1), ("Ниже", 1)):
            button = QPushButton(caption)
            button.clicked.connect(lambda _checked=False, delta=offset: self._move_row(delta))
            controls.addWidget(button)
        remove = QPushButton("Удалить элемент")
        remove.setObjectName("dangerBtn")
        remove.clicked.connect(lambda: self.table.removeRow(self.table.currentRow()) if self.table.currentRow() >= 0 else None)
        controls.addWidget(remove)
        controls.addStretch()
        root.addLayout(controls)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Сохранить макет")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        try:
            layout = json.loads(template.layout_json or "[]")
        except (TypeError, ValueError):
            layout = []
        if not layout:
            layout = [{"kind": "field", "field_id": field["id"]} for field in self.fields]
        for item in layout:
            self._add_row(item.get("kind", "field"), item.get("field_id"), item.get("text", ""))
        self._refresh_preview()

    def _add_row(self, kind, field_id=None, text=""):
        if kind == "field" and not self.fields:
            QMessageBox.information(self, "Макет документа", "Сначала добавьте поля на этапе «Настроить поля».")
            return
        row = self.table.rowCount()
        self.table.insertRow(row)
        kind_combo = QComboBox()
        kind_combo.setStyleSheet("QComboBox { font-size: 9pt; padding: 2px 6px; min-width: 0; min-height: 28px; border: none; border-radius: 0; background: transparent; } QComboBox:focus, QComboBox:on { border: none; border-radius: 0; background: transparent; } QComboBox QAbstractItemView { font-size: 9pt; }")
        for label, value in (("Поле шаблона", "field"), ("Заголовок", "heading"), ("Текст", "text")):
            kind_combo.addItem(label, value)
        kind_combo.setCurrentIndex(max(0, kind_combo.findData(kind)))
        self.table.setCellWidget(row, 0, kind_combo)
        self._set_content_widget(row, kind, field_id, text)
        kind_combo.currentIndexChanged.connect(lambda _index, target=row: self._kind_changed(target))

    def _set_content_widget(self, row, kind, field_id=None, text=""):
        self.table.setRowHeight(row, 42)
        if kind == "field":
            content = QComboBox()
            content.setStyleSheet("QComboBox { font-size: 9pt; padding: 2px 6px; min-width: 0; min-height: 28px; border: none; border-radius: 0; background: transparent; } QComboBox:focus, QComboBox:on { border: none; border-radius: 0; background: transparent; } QComboBox QAbstractItemView { font-size: 9pt; }")
            for field in self.fields:
                content.addItem(field["name"], field["id"])
            index = content.findData(field_id)
            if index >= 0:
                content.setCurrentIndex(index)
        elif kind == "heading":
            content = QLineEdit(text)
            content.setStyleSheet("QLineEdit { font-size: 9pt; padding: 2px 6px; min-height: 28px; border-radius: 0; } QLineEdit:focus { border-radius: 0; }")
            content.setPlaceholderText("Введите заголовок")
        else:
            content = QTextEdit(text)
            content.setStyleSheet("QTextEdit { font-size: 9pt; padding: 4px 6px; border-radius: 0; } QTextEdit:focus { border-radius: 0; }")
            content.setPlaceholderText("Введите текст абзаца")
            content.setMinimumHeight(78)
            self.table.setRowHeight(row, 88)
        self.table.setCellWidget(row, 1, content)
        if isinstance(content, QComboBox):
            content.currentIndexChanged.connect(self._refresh_preview)
        elif isinstance(content, QTextEdit):
            content.textChanged.connect(self._refresh_preview)
        else:
            content.textChanged.connect(self._refresh_preview)

    def _kind_changed(self, row):
        kind_combo = self.table.cellWidget(row, 0)
        self._set_content_widget(row, kind_combo.currentData())
        self._refresh_preview()

    def _refresh_preview(self, *_args):
        blocks = []
        for row in range(self.table.rowCount()):
            kind = self.table.cellWidget(row, 0).currentData()
            content = self.table.cellWidget(row, 1)
            if kind == "field":
                text = html_escape(content.currentText())
                blocks.append(f"<p><b>{text}:</b> [значение]</p>")
            else:
                raw_text = content.toPlainText() if isinstance(content, QTextEdit) else content.text()
                text = html_escape(raw_text).replace("\n", "<br>")
                if text:
                    blocks.append(f"<h3>{text}</h3>" if kind == "heading" else f"<p>{text}</p>")
        self.preview.setHtml("".join(blocks) or "<p>Добавьте элемент, чтобы увидеть макет.</p>")

    def _move_row(self, offset):
        row = self.table.currentRow()
        target = row + offset
        if row < 0 or not 0 <= target < self.table.rowCount():
            return
        def capture(index):
            kind_combo = self.table.cellWidget(index, 0)
            content = self.table.cellWidget(index, 1)
            kind = kind_combo.currentData()
            if kind == "field":
                payload = content.currentData()
            else:
                payload = content.toPlainText() if isinstance(content, QTextEdit) else content.text()
            return kind, payload
        current, other = capture(row), capture(target)
        self._set_row(row, other)
        self._set_row(target, current)
        self.table.setCurrentCell(target, 0)
        self._refresh_preview()

    def _set_row(self, row, value):
        kind, payload = value
        combo = self.table.cellWidget(row, 0)
        combo.setCurrentIndex(combo.findData(kind))
        self._set_content_widget(row, kind, payload if kind == "field" else None, payload if kind != "field" else "")

    def _save(self):
        layout = []
        for row in range(self.table.rowCount()):
            kind = self.table.cellWidget(row, 0).currentData()
            content = self.table.cellWidget(row, 1)
            if kind == "field":
                field_id = content.currentData()
                if field_id is not None:
                    layout.append({"kind": kind, "field_id": int(field_id)})
            else:
                text = (content.toPlainText() if isinstance(content, QTextEdit) else content.text()).strip()
                if text:
                    layout.append({"kind": kind, "text": text})
        db.execute(
            "UPDATE document_templates SET layout_json = ?, version = version + 1, updated_at = ? WHERE id = ?",
            (json.dumps(layout, ensure_ascii=False), datetime.now().isoformat(), self.template.id),
        )
        db.commit()
        self.template.layout_json = json.dumps(layout, ensure_ascii=False)
        self.template.version += 1
        self.accept()


class TemplateGenerateDialog(QDialog):
    """Выбор источников данных и ввод ручных полей шаблона."""
    SOURCE_TITLES = {
        "doctor": "Работник",
        "document": "Документ",
        "document_ref": "Связанный документ",
        "encounter": "Встреча",
        "plan": "План",
        "plan_item": "Пункт плана",
        "km": "Запись КМ",
        "group": "Признак",
    }

    def __init__(self, template, user, fields, parent=None):
        super().__init__(parent)
        self.template, self.user, self.fields = template, user, fields
        self.setWindowTitle(f"Формирование документа: {template.name}")
        self.setMinimumWidth(620)
        self.setStyleSheet(get_main_stylesheet())
        self.form = QFormLayout(self)
        self.patient_combo = QComboBox()
        self.patient_combo.addItem("Без категории АА", None)
        for patient in Patient.get_all(user):
            suffix = f" ({patient.personal_number})" if patient.personal_number else ""
            self.patient_combo.addItem(f"{patient.callsign}{suffix}", patient)
        self.form.addRow("Категория АА (при наличии)", self.patient_combo)
        entities = {
            key.split(".", 1)[0]
            for _field_id, _name, key, _field_type in fields
            if "." in (key or "")
        }
        all_relations = db.fetchall("SELECT * FROM document_source_relations WHERE enabled = 1")
        self.relations, tree_configured = configured_template_relations(template, all_relations)
        for relation in self.relations:
            if relation["child_entity"] in entities and relation["parent_entity"] not in {"patient", "custom"}:
                entities.add(relation["parent_entity"])
            if tree_configured:
                entities.add(relation["parent_entity"])
                entities.add(relation["child_entity"])
        self.source_combos = {}
        self._refreshing_sources = False
        self.parent_entities = {}
        for relation in self.relations:
            self.parent_entities.setdefault(relation["child_entity"], set()).add(relation["parent_entity"])
        for entity in ("encounter", "plan", "document", "document_ref", "plan_item", "km", "group", "doctor"):
            if entity not in entities:
                continue
            combo = QComboBox()
            combo.addItem("Не выбрано", None)
            combo.setMinimumHeight(34)
            self.source_combos[entity] = combo
            self.form.addRow(self.SOURCE_TITLES[entity], combo)
            combo.currentIndexChanged.connect(self._refresh_related)
        self.manual_fields = {}
        for field_id, name, source_key, field_type in fields:
            if source_key == "custom.multiline" or (field_type or "").lower() in {"multiline", "textarea", "long_text"}:
                from PyQt6.QtWidgets import QTextEdit
                editor = QTextEdit()
                editor.setMinimumHeight(80)
            elif source_key == "custom.text":
                editor = QLineEdit()
                editor.setMinimumHeight(34)
            else:
                continue
            self.manual_fields[str(field_id)] = editor
            self.form.addRow(name, editor)
        self.patient_combo.currentIndexChanged.connect(self._refresh_related)
        self._refresh_related()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Сформировать")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.form.addRow(buttons)

    def _refresh_related(self):
        if self._refreshing_sources:
            return
        self._refreshing_sources = True
        patient = self.patient_combo.currentData()
        patient_id = patient.id if patient else None
        documents = Document.get_by_patient(patient_id) if patient_id else []
        encounters = Encounter.get_by_patient(patient_id) if patient_id else []
        plans = Plan.get_by_patient(patient_id) if patient_id else []
        plan_items = TreatmentPlanItem.get_by_patient(patient_id) if patient_id else []
        km_records = []
        if patient:
            encounter_ids = {item.id for item in encounters}
            km_records = [
                item for item in KmRecord.get_all(self.user)
                if (patient.personal_number and item.personal_number == patient.personal_number)
                or item.encounter_id in encounter_ids
            ]
        doctors = User.get_doctors_by_department(patient.department) if patient else User.get_by_role(User.ROLE_DOCTOR)
        options = {
            "doctor": [(getattr(u, "display_name", "") or f"{u.last_name} {u.first_name}", u) for u in doctors],
            "document": [(f"{d.doc_date or ''} · {d.summary or d.doc_type}", d) for d in documents],
            "document_ref": [(f"{d.doc_date or ''} · {d.doc_number or d.summary or d.doc_type}", d) for d in documents],
            "encounter": [(f"{e.started_at:%d.%m.%Y %H:%M} · {e.reason or e.status_display}", e) for e in encounters],
            "plan": [(p.title or f"План №{p.id}", p) for p in plans],
            "plan_item": [(item.event or f"Пункт №{item.id}", item) for item in plan_items],
            "km": [(f"{item.callsign} · {item.info_essence or 'КМ'}", item) for item in km_records],
            "group": [(group.name, group) for group in EncounterGroup.get_all()],
        }
        selected_sources = {"patient": patient}
        selected_sources.update({entity: combo.currentData() for entity, combo in self.source_combos.items()})
        for entity, combo in self.source_combos.items():
            current = combo.currentData()
            current_id = getattr(current, "id", None)
            parents = self.parent_entities.get(entity, set())
            available_parents = [parent for parent in parents if selected_sources.get(parent) is not None]
            if parents and not available_parents:
                combo.blockSignals(True)
                combo.clear()
                combo.addItem("Сначала выберите родительскую запись", None)
                combo.setEnabled(False)
                combo.blockSignals(False)
                selected_sources[entity] = None
                continue
            combo.setEnabled(True)
            records = [
                record for _label, record in options.get(entity, [])
            ]
            records = filter_related_records(entity, records, selected_sources, self.relations)
            labels_by_id = {record.id: label for label, record in options.get(entity, [])}
            combo.blockSignals(True)
            combo.clear()
            combo.addItem("Не выбрано", None)
            for record in records:
                label = labels_by_id.get(record.id, str(record.id))
                combo.addItem(label, record)
                if record.id == current_id and record in records:
                    combo.setCurrentIndex(combo.count() - 1)
            combo.blockSignals(False)
            selected_sources[entity] = combo.currentData()
        self._refreshing_sources = False

    def values(self):
        sources = {"patient": self.patient_combo.currentData()}
        sources.update({entity: combo.currentData() for entity, combo in self.source_combos.items()})
        sources["__field_values__"] = {
            field_id: (editor.toPlainText() if hasattr(editor, "toPlainText") else editor.text()).strip()
            for field_id, editor in self.manual_fields.items()
        }
        return sources


def _template_value(key, sources, field_id=None):
    if not key or "." not in key:
        return (sources.get("__field_values__", {}).get(str(field_id), "") if field_id is not None else "")
    entity, attribute = key.split(".", 1)
    if entity == "custom":
        return sources.get("__field_values__", {}).get(str(field_id), "")
    source = sources.get(entity)
    if entity == "encounter" and attribute == "doctor":
        doctor = source.doctor if source else None
        return f"{doctor.last_name} {doctor.first_name}".strip() if doctor else ""
    if entity == "doctor":
        source = sources.get("doctor") or getattr(sources.get("encounter"), "doctor", None)
        if source:
            return f"{source.last_name} {source.first_name}".strip()
        return ""
    aliases = {
        ("encounter", "status"): "status_display",
        ("plan", "summary"): "description",
        ("km", "information"): "info_essence",
        ("km", "measures"): "measures_taken",
    }
    attribute = aliases.get((entity, attribute), attribute)
    value = getattr(source, attribute, "") if source else ""
    if entity == "patient" and attribute == "department" and source:
        value = getattr(source, "department_display", value)
    if entity == "patient" and attribute == "gender":
        value = {"M": "Мужской", "F": "Женский"}.get(value, value)
    if entity == "patient" and attribute == "patient_type":
        value = {"adult": "Категория А", "child": "Категория Д", "undefined": "Категория К"}.get(value, value)
    if entity == "plan_item" and attribute == "is_completed" and source:
        value = "Выполнено" if value else "Не выполнено"
    if entity == "encounter" and attribute == "meeting_result" and source:
        value = source.meeting_result_display
    if isinstance(value, datetime):
        value = value.strftime("%d.%m.%Y %H:%M")
    elif isinstance(value, date):
        value = value.strftime("%d.%m.%Y")
    return "" if value is None else str(value)


def generate_template_file(template, fields, values, path):
    field_values = {
        int(field_id): (label or key, _template_value(key, values, field_id))
        for field_id, label, key, _field_type in fields
    }
    try:
        layout = json.loads(template.layout_json or "[]")
    except (TypeError, ValueError):
        layout = []
    if not layout:
        layout = [{"kind": "field", "field_id": field_id} for field_id, *_rest in fields]
    if path.lower().endswith(".xlsx"):
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font
        wb = Workbook()
        ws = wb.active
        ws.title = template.name[:31]
        for item in layout:
            kind = item.get("kind")
            if kind == "field":
                row = field_values.get(int(item.get("field_id", 0)))
                if row:
                    ws.append(list(row))
            elif kind in {"heading", "text"} and item.get("text", "").strip():
                ws.append([item["text"]])
                cell = ws.cell(ws.max_row, 1)
                cell.font = Font(bold=kind == "heading", size=14 if kind == "heading" else 11)
                cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions["A"].width = 38
        ws.column_dimensions["B"].width = 70
        for row in ws.iter_rows():
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
        wb.save(path)
    else:
        from docx import Document as WordDocument
        doc = WordDocument()
        doc.add_heading(template.name, 0)
        for item in layout:
            kind = item.get("kind")
            if kind == "heading" and item.get("text", "").strip():
                doc.add_heading(item["text"], level=1)
            elif kind == "text" and item.get("text", "").strip():
                doc.add_paragraph(item["text"])
            elif kind == "field":
                row = field_values.get(int(item.get("field_id", 0)))
                if row:
                    paragraph = doc.add_paragraph()
                    paragraph.add_run(f"{row[0]}: ").bold = True
                    paragraph.add_run(row[1])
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
            "Создавайте шаблоны документов из данных системы и собственных полей."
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
        catalog_button = QPushButton("Источники и связи")
        catalog_button.clicked.connect(self._edit_catalog)
        toolbar_layout.addWidget(catalog_button)
        fields_button = QPushButton("Настроить поля")
        fields_button.clicked.connect(self._edit_fields)
        toolbar_layout.addWidget(fields_button)
        tree_button = QPushButton("Дерево данных")
        tree_button.setToolTip("Настроить многошаговые связи и ветви источников")
        tree_button.clicked.connect(self._edit_data_tree)
        toolbar_layout.addWidget(tree_button)
        layout_button = QPushButton("Макет документа")
        layout_button.clicked.connect(self._edit_layout)
        toolbar_layout.addWidget(layout_button)
        delete_button = QPushButton("Удалить шаблон")
        delete_button.clicked.connect(self._delete_template)
        toolbar_layout.addWidget(delete_button)
        generate_button = QPushButton("Сформировать документ")
        generate_button.setObjectName("primaryBtn")
        generate_button.clicked.connect(self._generate_document)
        toolbar_layout.addWidget(generate_button)
        toolbar_layout.addStretch()
        layout.addWidget(toolbar)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Название шаблона", "Форматы", "Поля", "Ветви данных"])
        template_header = self.table.horizontalHeader()
        template_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        template_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        template_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        template_header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setColumnWidth(1, 150)
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.verticalHeader().setFixedWidth(52)
        self.table.verticalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table, 1)

        self.setStyleSheet(get_main_stylesheet())
        self._style_row_numbers()
        self._load_templates()

    def update_theme(self):
        """Обновляет палитру страницы после переключения темы."""
        self.setStyleSheet(get_main_stylesheet())
        self._style_row_numbers()

    def _style_row_numbers(self):
        """Делает номера строк вертикального заголовка читаемыми в обеих темах."""
        colors = get_colors()
        self.table.verticalHeader().setStyleSheet(
            f"QHeaderView {{ background-color: {colors['table_header_bg']}; }}"
            f"QHeaderView::section {{ color: {colors['text']}; "
            f"background-color: {colors['table_header_bg']}; border: none; "
            f"border-bottom: 1px solid {colors['line']}; padding: 0 4px; "
            f"font-size: 10pt; font-weight: 500; }}"
        )

    def _load_templates(self):
        ensure_document_source_catalog()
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
            try:
                tree = json.loads(template.data_tree_json or "{}")
            except (TypeError, ValueError):
                tree = {}
            configured = isinstance(tree, dict) and tree.get("configured")
            branch_count = len(tree.get("relations", [])) if isinstance(tree, dict) else 0
            branch_text = f"{branch_count} связей" if configured else "Не настроено"
            self.table.setItem(row, 3, QTableWidgetItem(branch_text))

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

    def _edit_catalog(self):
        if DocumentSourceCatalogDialog(self).exec():
            self._load_templates()

    def _edit_fields(self):
        template = self._selected_template()
        if not template:
            QMessageBox.information(self, "Конструктор документов", "Выберите шаблон.")
            return
        if TemplateFieldsDialog(template, self).exec():
            self._load_templates()

    def _edit_data_tree(self):
        template = self._selected_template()
        if not template:
            QMessageBox.information(self, "Конструктор документов", "Выберите шаблон.")
            return
        if TemplateDataTreeDialog(template, self).exec():
            self._load_templates()

    def _edit_layout(self):
        template = self._selected_template()
        if not template:
            QMessageBox.information(self, "Конструктор документов", "Выберите шаблон.")
            return
        if TemplateLayoutDialog(template, self).exec():
            self._load_templates()

    def _delete_template(self):
        template = self._selected_template()
        if not template:
            QMessageBox.information(self, "Конструктор документов", "Выберите шаблон.")
            return
        linked_documents = db.fetchone(
            "SELECT COUNT(*) AS count FROM documents WHERE template_id = ? OR doc_type = ?",
            (template.id, f"template:{template.id}"),
        )
        if linked_documents and linked_documents["count"]:
            QMessageBox.warning(
                self,
                "Шаблон используется",
                "Нельзя удалить шаблон: с ним связаны документы. Сначала удалите или отвяжите эти документы.",
            )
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
            "SELECT id, name, source_key, field_type, order_num, required FROM document_template_fields WHERE template_id = ? ORDER BY order_num, id",
            (template.id,),
        )
        if not rows:
            QMessageBox.information(self, "Конструктор документов", "Сначала добавьте поля в шаблон.")
            return
        fields = [
            (row["id"], row["name"], row["source_key"] or "", row["field_type"] or "source")
            for row in rows
        ]
        dialog = TemplateGenerateDialog(template, self.user, fields, self)
        if not dialog.exec():
            return
        values = dialog.values()
        missing = [
            label for row, (field_id, label, key, _field_type) in zip(rows, fields)
            if row["required"] and not str(_template_value(key, values, field_id) or "").strip()
        ]
        if missing:
            QMessageBox.warning(self, "Не заполнены обязательные поля", "Заполните поля: " + ", ".join(missing))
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
            generate_template_file(template, fields, values, path)
            rendered = [
                (label or key, _template_value(key, values, field_id))
                for field_id, label, key, _field_type in fields
            ]
            summary = "\n".join(f"{label}: {value}" for label, value in rendered)
            patient = values.get("patient")
            document = values.get("document")
            encounter = values.get("encounter")
            field_values = dict(values.get("__field_values__", {}))
            field_values.update({
                str(field_id): _template_value(key, values, field_id)
                for field_id, _label, key, _field_type in fields
            })
            field_values["__source_records__"] = {
                entity: record.id if record else None
                for entity, record in values.items()
                if entity != "__field_values__"
            }
            field_values["__generated_file__"] = path
            template_snapshot = {
                "template_id": template.id,
                "name": template.name,
                "version": template.version,
                "formats": template.formats,
                "layout_json": template.layout_json or "[]",
                "fields": [
                    {
                        "id": field_id,
                        "name": label,
                        "source_key": key,
                        "field_type": field_type,
                        "order_num": int(row["order_num"]),
                        "required": int(row["required"] or 0),
                    }
                    for row, (field_id, label, key, field_type) in zip(rows, fields)
                ],
            }
            field_values["__template_snapshot__"] = template_snapshot
            # Шаблонный документ становится обычной записью общей таблицы документов.
            # Автором всегда является текущий пользователь (в том числе Lead),
            # а выбранный работник хранится в содержимом/поле встречи.
            saved = Document(
                patient_id=patient.id if patient else None,
                classification="NS",
                doc_date=datetime.now().date(),
                author_id=self.user.id,
                doc_type=f"template:{template.id}",
                summary=template.name,
                content=summary,
                location=path,
                patient_personal_number=(patient.personal_number if patient else "") or "",
                encounter_id=encounter.id if encounter else None,
                template_id=template.id,
                template_values=json.dumps(field_values, ensure_ascii=False),
                template_version=template.version,
                template_snapshot=json.dumps(template_snapshot, ensure_ascii=False),
            )
            with db.transaction():
                saved.save()
                save_document_template_values(saved.id, fields, field_values)
            QMessageBox.information(self, "Конструктор документов", f"Документ сохранён в общей таблице документов и в файле:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка формирования документа", str(exc))
