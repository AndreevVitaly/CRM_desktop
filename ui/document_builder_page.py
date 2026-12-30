from ui.persistent_table import QTableWidget
"""Минимальная начальная страница конструктора документов."""

from datetime import datetime
import uuid

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QLabel,
    QListWidget,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QMenu,
    QPushButton,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from models.db_models import Patient, User, db
from ui.styles import get_colors, get_main_stylesheet

DOCUMENT_TYPES = (
    ("Справка", "certificate"),
    ("Отчёт", "report"),
    ("Форма", "form"),
)
DOCUMENT_TYPE_LABELS = {code: label for label, code in DOCUMENT_TYPES}
SUBJECT_TYPES = (("По работнику", "worker"), ("По категории АА", "patient"))
SUBJECT_TYPE_LABELS = {code: label for label, code in SUBJECT_TYPES}
AA_SOURCE_FIELDS = (
    ("Позывной", "callsign"),
    ("Личный номер", "personal_number"),
    ("Тип категории АА", "patient_type"),
    ("Отделение", "department"),
    ("Телефон", "phone"),
    ("Номер документа", "document_id"),
    ("Место работы", "employer"),
    ("Адрес", "address"),
)


def _template_dialog_style() -> str:
    colors = get_colors()
    return get_main_stylesheet() + f"""
        QFrame#templateSummary {{
            background: {colors['surface']};
            border: 1px solid {colors['line']};
            border-radius: 12px;
        }}
        QLabel#templateDetailLabel {{ color: {colors['text_muted']}; }}
        QLabel#templateSectionTitle {{
            color: {colors['text']}; font-weight: 600;
        }}
        QListWidget#templateFieldList {{
            background: {colors['surface']};
            color: {colors['text']};
            border: 1px solid {colors['line']};
            border-radius: 10px;
            outline: none;
        }}
        QListWidget#templateFieldList::item {{
            padding: 8px 12px;
            border-bottom: 1px solid {colors['line_light']};
        }}
        QListWidget#templateFieldList::item:selected {{
            background: {colors['accent_light']};
            color: {colors['text']};
        }}
        QPushButton#categorySelector {{
            background: {colors['surface']};
            color: {colors['text']};
            border: 1px solid {colors['line']};
            border-radius: 8px;
            text-align: left;
            padding: 0 34px 0 12px;
            font-weight: 500;
        }}
        QPushButton#categorySelector:hover {{
            border: 1px solid {colors['accent']};
            background: {colors['surface_muted']};
        }}
        QPushButton#categorySelector:focus {{
            border: 1px solid {colors['accent']};
            background: {colors['surface']};
        }}
        QLabel#categoryArrow {{ color: {colors['text_muted']}; }}
        QMenu#categoryMenu {{
            background: {colors['surface']};
            color: {colors['text']};
            border: 1px solid {colors['line']};
            padding: 5px;
        }}
        QMenu#categoryMenu::item {{ padding: 7px 14px; }}
        QMenu#categoryMenu::item:selected {{
            background: {colors['accent_light']};
            color: {colors['text']};
        }}
        QMenu#categoryMenu::separator {{
            height: 1px;
            background: {colors['line']};
            margin: 4px 8px;
        }}
    """


class AaSelectionButton(QPushButton):
    """Выбор одной, нескольких или всех доступных категорий АА."""

    def __init__(self, user: User, parent=None):
        super().__init__("Все категории АА", parent)
        self.setObjectName("categorySelector")
        self.setFixedHeight(38)
        self.setMinimumWidth(260)
        self.setMaximumWidth(300)
        self.setToolTip("Выбраны все доступные категории АА")
        arrow = QLabel("▾", self)
        arrow.setObjectName("categoryArrow")
        arrow.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        arrow_layout = QHBoxLayout(self)
        arrow_layout.setContentsMargins(0, 0, 12, 0)
        arrow_layout.addStretch()
        arrow_layout.addWidget(arrow)
        self.user = user
        self._selected_ids: set[int] = set()
        self._all_selected = True
        menu = QMenu(self)
        menu.setObjectName("categoryMenu")
        menu.setMinimumWidth(280)
        menu.aboutToShow.connect(self._fill_menu)
        self.setMenu(menu)

    def selected_patient_ids(self) -> list[int] | None:
        """None означает все доступные категории АА."""
        return None if self._all_selected else sorted(self._selected_ids)

    def _select_all(self):
        self._all_selected = True
        self._selected_ids.clear()
        self.setText("Все категории АА")
        self.setToolTip("Выбраны все доступные категории АА")

    def _toggle_patient(self, patient_id: int, callsign: str):
        if self._all_selected:
            self._selected_ids.clear()
            self._all_selected = False
        if patient_id in self._selected_ids:
            self._selected_ids.remove(patient_id)
        else:
            self._selected_ids.add(patient_id)
        if not self._selected_ids:
            self._select_all()
        elif len(self._selected_ids) == 1:
            self.setText(callsign)
            self.setToolTip(callsign)
        else:
            self.setText(f"Выбрано категорий АА: {len(self._selected_ids)}")
            self.setToolTip(self.text())

    def _fill_menu(self):
        menu = self.menu()
        menu.clear()
        patients = Patient.get_all(user=self.user)
        available_ids = {patient.id for patient in patients}
        if not self._all_selected:
            self._selected_ids.intersection_update(available_ids)
            if not self._selected_ids:
                self._select_all()

        all_action = QAction("Все категории АА", menu)
        all_action.setCheckable(True)
        all_action.setChecked(self._all_selected)
        all_action.triggered.connect(self._select_all)
        menu.addAction(all_action)
        menu.addSeparator()
        for patient in patients:
            label = patient.callsign or f"Категория АА №{patient.id}"
            if patient.personal_number:
                label += f" · {patient.personal_number}"
            action = QAction(label, menu)
            action.setCheckable(True)
            action.setChecked(patient.id in self._selected_ids)
            action.triggered.connect(
                lambda checked=False, patient_id=patient.id, name=label:
                self._toggle_patient(patient_id, name)
            )
            menu.addAction(action)
        if not patients:
            empty_action = menu.addAction("Нет доступных категорий АА")
            empty_action.setEnabled(False)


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
        show_button = QPushButton("Показать шаблон")
        show_button.clicked.connect(self._show_template)
        toolbar.addWidget(show_button)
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

    def _show_template(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Показать шаблон", "Выберите шаблон в таблице.")
            return
        id_item = self.table.item(row, 0)
        if id_item is None:
            return
        template = db.fetchone(
            "SELECT id, name, document_type, subject_type FROM document_builder_templates "
            "WHERE id = ? AND owner_id = ? AND is_active = 1",
            (int(id_item.text()), self.user.id),
        )
        if not template:
            QMessageBox.warning(self, "Показать шаблон", "Шаблон не найден.")
            self._load_templates()
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Просмотр шаблона")
        dialog.setMinimumWidth(560)
        dialog.setStyleSheet(_template_dialog_style())
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        colors = get_colors()
        title = QLabel(template["name"])
        title.setWordWrap(True)
        title.setStyleSheet(f"font-size: 16pt; font-weight: 600; color: {colors['text']};")
        layout.addWidget(title)
        summary = QFrame(dialog)
        summary.setObjectName("templateSummary")
        details = QFormLayout(summary)
        details.setContentsMargins(16, 16, 16, 16)
        details.setHorizontalSpacing(18)
        details.setVerticalSpacing(12)
        fields = (
            ("Название шаблона", template["name"]),
            ("Тип документа", DOCUMENT_TYPE_LABELS.get(template["document_type"], template["document_type"])),
            ("Вид справки", SUBJECT_TYPE_LABELS.get(template["subject_type"] or "", "—")),
        )
        for label, value in fields:
            name_label = QLabel(f"{label}:")
            name_label.setObjectName("templateDetailLabel")
            value_label = QLabel(str(value or "—"))
            value_label.setWordWrap(True)
            value_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            details.addRow(name_label, value_label)
        if template["subject_type"] == "patient":
            category_label = QLabel("Категории АА:")
            category_label.setObjectName("templateDetailLabel")
            details.addRow(category_label, AaSelectionButton(self.user, summary))
        layout.addWidget(summary)
        fields_title = QLabel("Поля шаблона")
        fields_title.setObjectName("templateSectionTitle")
        layout.addWidget(fields_title)
        field_list = QListWidget(dialog)
        field_list.setObjectName("templateFieldList")
        field_list.setMinimumHeight(180)
        layout.addWidget(field_list)

        def refresh_fields():
            field_list.clear()
            rows = db.fetchall(
                "SELECT label FROM document_builder_fields WHERE template_id = ? "
                "ORDER BY order_num, id",
                (template["id"],),
            )
            for field in rows:
                field_list.addItem(field["label"])
            if not rows:
                field_list.addItem("Поля ещё не добавлены")

        refresh_fields()
        add_button = QPushButton("Добавить поле")
        add_button.setObjectName("secondaryBtn")
        add_button.setEnabled(
            template["document_type"] == "certificate"
            and template["subject_type"] == "patient"
        )
        if not add_button.isEnabled():
            add_button.setToolTip("Пока доступны только поля справки по категории АА")
        add_button.clicked.connect(
            lambda: self._add_aa_field(dialog, template["id"], refresh_fields)
        )
        close_button = QPushButton("Закрыть")
        close_button.setObjectName("secondaryBtn")
        close_button.clicked.connect(dialog.accept)
        footer = QHBoxLayout()
        footer.setSpacing(10)
        footer.addStretch()
        footer.addWidget(add_button)
        footer.addWidget(close_button)
        layout.addLayout(footer)
        dialog.exec()

    def _add_aa_field(self, parent, template_id, refresh_fields):
        existing = {
            row["source_key"] for row in db.fetchall(
                "SELECT source_key FROM document_builder_fields WHERE template_id = ?",
                (template_id,),
            )
        }
        available = [(label, key) for label, key in AA_SOURCE_FIELDS if key not in existing]
        if not available:
            QMessageBox.information(parent, "Добавить поле", "Все доступные поля уже добавлены.")
            return
        dialog = QDialog(parent)
        dialog.setWindowTitle("Добавить поле категории АА")
        dialog.setMinimumWidth(440)
        dialog.setStyleSheet(get_main_stylesheet())
        form = QFormLayout(dialog)
        combo = QComboBox(dialog)
        for label, key in available:
            combo.addItem(label, key)
        form.addRow("Данные категории АА", combo)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Добавить")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if not dialog.exec():
            return
        order_row = db.fetchone(
            "SELECT COALESCE(MAX(order_num), 0) + 1 AS next_order "
            "FROM document_builder_fields WHERE template_id = ?",
            (template_id,),
        )
        db.execute(
            "INSERT INTO document_builder_fields "
            "(template_id, source_entity, source_key, label, order_num, created_at) "
            "VALUES (?, 'patient', ?, ?, ?, ?)",
            (template_id, combo.currentData(), combo.currentText(),
             order_row["next_order"], datetime.now().isoformat()),
        )
        db.commit()
        refresh_fields()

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

