"""
Страница общего реестра документов
"""

from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QFrame,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QDialog,
    QFormLayout,
    QScrollArea,
    QTextEdit,
    QDialogButtonBox,
    QComboBox,
)
from PyQt6.QtCore import Qt
import json

from models.db_models import (
    User, Document, DocumentTemplate, DOCUMENT_TYPE_PLAN, DOCUMENT_TYPE_MEETING,
    Encounter, EncounterGroup, Plan, TreatmentPlanItem, KmRecord, db,
)
from ui.styles import get_colors, RADIUS, FONTS, get_main_stylesheet
from ui.category_visuals import CategoryUnderlineDelegate, mark_category_item


class DocumentsPage(QWidget):
    """Единый реестр документов по всем категориям АА"""

    def __init__(self, user: User):
        super().__init__()
        self.user = user
        self.filtered_documents = []
        self._init_ui()

    def _init_ui(self):
        colors = get_colors()

        layout = QVBoxLayout()
        layout.setSpacing(16)
        layout.setContentsMargins(20, 20, 20, 20)

        filter_panel = self._create_filter_panel()
        layout.addWidget(filter_panel)

        self.table = self._create_table()
        layout.addWidget(self.table, 1)

        self.count_label = QLabel("")
        self.count_label.setObjectName("muted")
        layout.addWidget(self.count_label)

        self.setLayout(layout)
        self.setStyleSheet(
            f"background-color: {colors['bg']}; color: {colors['text']};"
        )

        self._load_documents()

    def _create_filter_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("documentsFilterPanel")
        panel.setFixedHeight(80)
        panel.setStyleSheet(self._filter_panel_style())

        layout = QHBoxLayout(panel)
        layout.setSpacing(12)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("searchInput")
        self.search_input.setPlaceholderText(
            "Поиск по категории АА, номеру документа, типу, содержанию, месту приобщения..."
        )
        self.search_input.setFixedWidth(520)
        self.search_input.setFixedHeight(34)
        self.search_input.textChanged.connect(self._load_documents)
        layout.addWidget(self.search_input)

        layout.addStretch()

        if self.user.role != User.ROLE_NURSE:
            add_btn = QPushButton("Новый документ")
            add_btn.setObjectName("filterButton")
            add_btn.setFixedHeight(34)
            add_btn.setMinimumWidth(122)
            add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            add_btn.setStyleSheet(self._filter_button_style())
            add_btn.clicked.connect(self._add_document)
            layout.addWidget(add_btn)

            edit_btn = QPushButton("Редактировать")
            edit_btn.setObjectName("filterButton")
            edit_btn.setFixedHeight(34)
            edit_btn.setMinimumWidth(118)
            edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            edit_btn.setStyleSheet(self._filter_button_style())
            edit_btn.clicked.connect(self._edit_selected_document)
            edit_btn.setText("Редактировать")
            edit_btn.setToolTip("Изменить содержимое выбранного документа")
            layout.addWidget(edit_btn)

            requisites_btn = QPushButton("Редактировать реквизиты документа")
            requisites_btn.setObjectName("filterButton")
            requisites_btn.setFixedHeight(34)
            requisites_btn.setMinimumWidth(210)
            requisites_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            requisites_btn.setStyleSheet(self._filter_button_style())
            requisites_btn.clicked.connect(self._edit_document_requisites)
            layout.addWidget(requisites_btn)

        refresh_btn = QPushButton("Обновить")
        refresh_btn.setObjectName("filterButton")
        refresh_btn.setFixedHeight(34)
        refresh_btn.setMinimumWidth(92)
        refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        refresh_btn.setStyleSheet(self._filter_button_style())
        refresh_btn.clicked.connect(self._load_documents)
        layout.addWidget(refresh_btn)

        return panel

    def _filter_panel_style(self) -> str:
        colors = get_colors()
        return f"""
            QFrame#documentsFilterPanel {{
                background-color: {colors['surface']};
                border: 1px solid {colors['line']};
                border-radius: {RADIUS['lg']}px;
                padding: 12px;
            }}
        """

    def _filter_button_style(self) -> str:
        colors = get_colors()
        return f"""
            QPushButton#filterButton {{
                background-color: {colors['surface']};
                border: 1px solid {colors['line']};
                border-radius: {RADIUS['sm']}px;
                padding: 4px 12px;
                min-height: 0px;
                font-weight: 500;
                font-size: {FONTS['size_xs']}pt;
                color: {colors['text']};
            }}
            QPushButton#filterButton:hover {{
                background-color: {colors['accent_light']};
                border: 1px solid {colors['accent']};
                color: {colors['accent']};
            }}
            QPushButton#filterButton:pressed {{
                background-color: {colors['accent']};
                border: 1px solid {colors['accent']};
                color: #FFFFFF;
            }}
        """

    def _create_table(self) -> QTableWidget:
        table = QTableWidget()
        table.setItemDelegateForColumn(1, CategoryUnderlineDelegate(table))
        table.setColumnCount(11)
        table.setHorizontalHeaderLabels(
            [
                "ID",
                "Категория АА",
                "Личный номер",
                "№ док.",
                "Признак",
                "Гриф",
                "Дата",
                "Вид документа",
                "Краткое содержание",
                "Куда приобщён",
                "Автор",
            ]
        )

        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(9, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(10, QHeaderView.ResizeMode.ResizeToContents)

        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        table.setShowGrid(True)
        if self.user.role == User.ROLE_NURSE:
            table.doubleClicked.connect(lambda *_: self._open_selected_document())
        else:
            table.doubleClicked.connect(lambda *_: self._edit_selected_document())

        return table

    def _load_documents(self):
        self.table.setRowCount(0)

        documents = Document.get_all(self.user)
        search_text = self.search_input.text().strip().lower()

        self.filtered_documents = []
        for doc in documents:
            patient = doc.patient
            author = doc.author
            group = doc.group

            search_blob = " ".join(
                str(part or "")
                for part in [
                    doc.id,
                    patient.callsign if patient else "",
                    patient.personal_number if patient else "",
                    doc.patient_personal_number,
                    doc.doc_number,
                    group.name if group else "",
                    group.category_display if group else "",
                    doc.classification_display,
                    self._get_doc_type_display(doc),
                    doc.summary,
                    doc.location,
                    author.full_name if author else "",
                ]
            ).lower()

            if search_text and search_text not in search_blob:
                continue

            self.filtered_documents.append(doc)

        for row, doc in enumerate(self.filtered_documents):
            patient = doc.patient
            author = doc.author
            group = doc.group

            self.table.insertRow(row)

            id_item = QTableWidgetItem(str(doc.id))
            id_item.setData(Qt.ItemDataRole.UserRole, doc.id)
            self.table.setItem(row, 0, id_item)
            callsign_item = QTableWidgetItem(patient.callsign if patient else "—")
            mark_category_item(callsign_item, patient.patient_type if patient else None)
            self.table.setItem(row, 1, callsign_item)
            self.table.setItem(
                row,
                2,
                QTableWidgetItem(
                    (patient.personal_number if patient else "")
                    or doc.patient_personal_number
                    or "—"
                ),
            )
            self.table.setItem(row, 3, QTableWidgetItem(doc.doc_number or "—"))
            self.table.setItem(row, 4, QTableWidgetItem(group.name if group else "—"))
            self.table.setItem(row, 5, QTableWidgetItem(doc.classification_display))
            self.table.setItem(
                row,
                6,
                QTableWidgetItem(
                    doc.doc_date.strftime("%d.%m.%Y") if doc.doc_date else "—"
                ),
            )
            self.table.setItem(row, 7, QTableWidgetItem(self._get_doc_type_display(doc)))
            self.table.setItem(row, 8, QTableWidgetItem(doc.summary or "—"))
            self.table.setItem(row, 9, QTableWidgetItem(doc.location or "—"))
            self.table.setItem(
                row, 10, QTableWidgetItem(author.full_name if author else "—")
            )

        self.count_label.setText(f"Документов найдено: {len(self.filtered_documents)}")

    def _get_doc_type_display(self, doc: Document) -> str:
        if doc.doc_type == DOCUMENT_TYPE_PLAN:
            return "План работы с категорией АА"
        if doc.doc_type == DOCUMENT_TYPE_MEETING:
            return "Встреча"
        if isinstance(doc.doc_type, str) and doc.doc_type.startswith("template:"):
            template = DocumentTemplate.get_by_id(int(doc.doc_type.split(":", 1)[1])) if hasattr(DocumentTemplate, "get_by_id") else None
            return f"Шаблон: {template.name}" if template else "Шаблон документа"
        return doc.doc_type or "—"

    def _get_selected_document(self):
        selected = self.table.selectedItems()
        if not selected:
            return None

        row = selected[0].row()
        if row < 0 or row >= len(self.filtered_documents):
            return None

        return self.filtered_documents[row]

    def _add_document(self):
        if self.user.role == User.ROLE_NURSE:
            return

        from ui.document_form import DocumentFormDialog

        dialog = DocumentFormDialog(
            self.user,
            None,
            None,
            allow_patient_select=True,
        )
        if dialog.exec():
            self._load_documents()

    def _edit_selected_document(self):
        if self.user.role == User.ROLE_NURSE:
            self._open_selected_document()
            return

        doc = self._get_selected_document()
        if not doc:
            QMessageBox.warning(
                self, "Предупреждение", "Выберите документ в таблице"
            )
            return

        self._edit_document_content(doc)

    def _edit_document_requisites(self):
        if self.user.role == User.ROLE_NURSE:
            return
        doc = self._get_selected_document()
        if not doc:
            QMessageBox.warning(
                self, "Предупреждение", "Выберите документ в таблице"
            )
            return
        from ui.document_form import DocumentFormDialog

        dialog = DocumentFormDialog(
            self.user,
            doc.patient,
            doc,
            allow_patient_select=True,
        )
        if dialog.exec():
            self._load_documents()

    def _edit_document_content(self, doc):
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Содержимое документа №{doc.doc_number or doc.id}")
        dialog.setMinimumSize(640, 420)
        dialog.resize(780, 560)
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        form.setSpacing(10)
        template_id = doc.template_id
        if not template_id and isinstance(doc.doc_type, str) and doc.doc_type.startswith("template:"):
            try:
                template_id = int(doc.doc_type.split(":", 1)[1])
            except ValueError:
                template_id = None
        template_fields = db.fetchall(
            "SELECT id, name, field_type, source_key FROM document_template_fields "
            "WHERE template_id = ? ORDER BY order_num, id",
            (template_id,),
        ) if template_id else []
        try:
            saved_values = json.loads(doc.template_values or "{}")
        except (TypeError, ValueError):
            saved_values = {}
        controls = []
        source_combos = {}
        source_objects = {"patient": doc.patient, "document": doc, "doctor": doc.author, "group": doc.group}
        if template_fields:
            from ui.document_templates_page import SOURCE_FIELDS

            entities = {
                (field["source_key"] or "").split(".", 1)[0]
                for field in template_fields
                if "." in (field["source_key"] or "")
            }
            patient = doc.patient
            patient_id = patient.id if patient else None
            encounter_records = Encounter.get_by_patient(patient_id) if patient_id else []
            plan_records = Plan.get_by_patient(patient_id) if patient_id else []
            plan_items = TreatmentPlanItem.get_by_patient(patient_id) if patient_id else []
            km_records = []
            if patient:
                related_encounter_ids = {item.id for item in encounter_records}
                km_records = [
                    item for item in KmRecord.get_all(self.user)
                    if (patient.personal_number and item.personal_number == patient.personal_number)
                    or item.encounter_id in related_encounter_ids
                    or item.document_id == doc.id
                ]
            source_options = {
                "encounter": encounter_records,
                "plan": plan_records,
                "plan_item": plan_items,
                "km": km_records,
                "group": EncounterGroup.get_all(),
                "document_ref": [
                    item for item in (Document.get_by_patient(patient_id) if patient_id else [])
                    if item.id != doc.id
                ],
            }
            source_labels = {
                "encounter": "Встреча для подстановки",
                "plan": "План для подстановки",
                "plan_item": "Пункт плана для подстановки",
                "km": "Запись КМ для подстановки",
                "group": "Признак для подстановки",
                "document_ref": "\u0414\u043e\u043a\u0443\u043c\u0435\u043d\u0442 \u0434\u043b\u044f \u043f\u043e\u0434\u0441\u0442\u0430\u043d\u043e\u0432\u043a\u0438",
            }
            saved_sources = saved_values.get("__source_records__", {})
            linked_encounter = doc.encounter
            for entity in ("encounter", "plan", "plan_item", "km", "group", "document_ref"):
                if entity not in entities:
                    continue
                combo = QComboBox()
                combo.addItem("Не выбрано", None)
                records = source_options.get(entity, [])
                linked = {
                    "encounter": linked_encounter.id if linked_encounter else None,
                    "plan": None,
                    "plan_item": linked_encounter.treatment_plan_item_id if linked_encounter else None,
                    "km": None,
                    "group": doc.group_id or (linked_encounter.group_id if linked_encounter else None),
                    "document_ref": None,
                }.get(entity)
                selected_id = saved_sources.get(entity, linked)
                for record in records:
                    if entity == "encounter":
                        label = f"{record.started_at:%d.%m.%Y %H:%M} · {record.reason or record.status_display}"
                    elif entity == "plan":
                        label = record.title or f"План №{record.id}"
                    elif entity == "plan_item":
                        label = record.event or f"Пункт №{record.id}"
                    elif entity == "km":
                        label = f"{record.callsign} · {record.info_essence or 'КМ'}"
                    elif entity == "document_ref":
                        label = f"{record.doc_date:%d.%m.%Y} ? {record.doc_number or record.doc_type or record.summary or ('#{record.id}')}"
                    else:
                        label = record.name
                    combo.addItem(label, record)
                    if record.id == selected_id:
                        combo.setCurrentIndex(combo.count() - 1)
                combo.setMinimumHeight(34)
                form.addRow(source_labels[entity], combo)
                source_combos[entity] = combo
                source_objects[entity] = combo.currentData()

            for field in template_fields:
                key = field["source_key"] or ""
                entity = key.split(".", 1)[0] if "." in key else ""
                value = self._template_source_value(key, source_objects)
                value = saved_values.get(str(field["id"]), value)
                if (
                    (field["field_type"] or "").lower() in {"multiline", "textarea", "long_text"}
                    or field["source_key"] == "custom.multiline"
                ):
                    editor = QTextEdit()
                    editor.setMinimumHeight(90)
                    editor.setPlainText(str(value or ""))
                    form.addRow(field["name"], editor)
                else:
                    editor = QLineEdit()
                    editor.setMinimumHeight(34)
                    editor.setText(str(value or ""))
                    form.addRow(field["name"], editor)
                editor.setProperty("sourceDefaultValue", str(value or ""))
                controls.append((str(field["id"]), editor, key))

            def update_source_values(entity):
                source_objects[entity] = source_combos[entity].currentData()
                for _field_id, editor, source_key in controls:
                    if source_key.split(".", 1)[0] != entity:
                        continue
                    previous = editor.property("sourceDefaultValue") or ""
                    current = editor.toPlainText() if isinstance(editor, QTextEdit) else editor.text()
                    if current == previous:
                        new_value = self._template_source_value(source_key, source_objects)
                        if isinstance(editor, QTextEdit):
                            editor.setPlainText(new_value)
                        else:
                            editor.setText(new_value)
                        editor.setProperty("sourceDefaultValue", new_value)

            for entity, combo in source_combos.items():
                combo.currentIndexChanged.connect(
                    lambda _index, selected_entity=entity: update_source_values(selected_entity)
                )
        else:
            editor = QTextEdit()
            editor.setPlainText(doc.content or "")
            form.addRow("Содержимое документа", editor)
            controls.append((None, editor))
        layout.addLayout(form, 1)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if not dialog.exec():
            return
        if template_fields:
            values = {
                key: (editor.toPlainText() if isinstance(editor, QTextEdit) else editor.text()).strip()
                for key, editor, _source_key in controls
            }
            values["__source_records__"] = {
                entity: (combo.currentData().id if combo.currentData() else None)
                for entity, combo in source_combos.items()
            }
            doc.template_values = json.dumps(values, ensure_ascii=False)
            doc.content = "\n".join(
                f"{field['name']}: {values.get(str(field['id']), '')}"
                for field in template_fields
            )
        else:
            doc.content = controls[0][1].toPlainText().strip()
        doc.save()
        self._load_documents()

    @staticmethod
    def _template_source_value(source_key, objects):
        if not source_key or "." not in source_key:
            return ""
        entity, attribute = source_key.split(".", 1)
        source = objects.get(entity)
        if entity == "document_ref":
            source = objects.get("document_ref")
            if not source:
                return ""
            if attribute == "doc_date":
                value = source.doc_date
                return value.strftime("%d.%m.%Y") if value else ""
            return str(getattr(source, attribute, "") or "")
        if entity == "doctor":
            encounter = objects.get("encounter")
            source = encounter.doctor if encounter else objects.get("doctor")
            if source:
                return f"{source.last_name} {source.first_name}".strip()
            return ""
        if entity == "encounter" and attribute == "doctor":
            doctor = source.doctor if source else None
            return f"{doctor.last_name} {doctor.first_name}".strip() if doctor else ""
        aliases = {
            ("encounter", "status"): "status_display",
            ("encounter", "reason"): "reason",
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
            value = {
                "adult": "Категория А",
                "child": "Категория Д",
                "undefined": "Категория К",
            }.get(value, value)
        if entity == "plan_item" and attribute == "is_completed":
            value = "Выполнено" if value else "Не выполнено"
        if hasattr(value, "strftime"):
            try:
                value = value.strftime("%d.%m.%Y %H:%M")
            except TypeError:
                value = value.strftime("%d.%m.%Y")
        return "" if value is None else str(value)

    def _open_selected_document(self):
        doc = self._get_selected_document()
        if not doc:
            QMessageBox.warning(
                self, "Предупреждение", "Выберите документ в таблице"
            )
            return

        self._open_document_dialog(doc)

    def _open_document_dialog(self, doc: Document):
        patient = doc.patient
        author = doc.author
        group = doc.group

        dialog = QDialog(self)
        doc_title_number = doc.doc_number or f"ID {doc.id}"
        dialog.setWindowTitle(f"Документ №{doc_title_number}")
        dialog.resize(700, 520)
        dialog.setMinimumSize(600, 420)

        colors = get_colors()
        layout = QVBoxLayout(dialog)
        layout.setSpacing(16)
        layout.setContentsMargins(20, 20, 20, 20)

        title = QLabel(f"Документ №{doc_title_number}")
        layout.addWidget(title)

        info_frame = QFrame()
        info_frame.setStyleSheet(
            f"""
            QFrame {{
                background-color: {colors['surface_muted']};
                border-radius: {RADIUS['md']}px;
                padding: 12px;
            }}
        """
        )
        info_layout = QFormLayout(info_frame)
        info_layout.setSpacing(4)
        info_layout.setHorizontalSpacing(12)
        info_layout.setVerticalSpacing(4)
        info_layout.setLabelAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight
        )

        current_patient_number = (
            (patient.personal_number if patient else "")
            or doc.patient_personal_number
            or "—"
        )

        fields = [
            ("Категория АА:", patient.callsign if patient else "—"),
            ("Признак:", group.name if group else "—"),
            ("Номер документа:", str(doc.doc_number) if doc.doc_number else "—"),
            ("Гриф секретности:", doc.classification_display),
            ("Дата:", doc.doc_date.strftime("%d.%m.%Y") if doc.doc_date else "—"),
            ("Автор:", author.full_name if author else "—"),
            ("Вид документа:", self._get_doc_type_display(doc)),
            ("Краткое содержание:", doc.summary or "—"),
            ("Содержимое:", doc.content or "—"),
            ("Куда приобщён:", doc.location or "—"),
            ("Личный номер категории АА:", current_patient_number),
        ]

        for label, value in fields:
            lbl = QLabel(label)
            lbl.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
            val = QLabel(value)
            val.setWordWrap(True)
            val.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            val.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            info_layout.addRow(lbl, val)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent; border: none;")
        scroll.setWidget(info_frame)
        layout.addWidget(scroll, 1)

        button_layout = QHBoxLayout()
        button_layout.addStretch()

        close_btn = QPushButton("Закрыть")
        close_btn.setObjectName("actionButton")
        close_btn.setFixedHeight(40)
        close_btn.clicked.connect(dialog.accept)
        button_layout.addWidget(close_btn)

        layout.addLayout(button_layout)
        dialog.exec()

    def update_styles(self):
        colors = get_colors()
        self.setStyleSheet(get_main_stylesheet())
        self.setStyleSheet(
            f"background-color: {colors['bg']}; color: {colors['text']};"
        )

        panel = self.findChild(QFrame, "documentsFilterPanel")
        if panel:
            panel.setStyleSheet(self._filter_panel_style())
        for button in self.findChildren(QPushButton, "filterButton"):
            button.setStyleSheet(self._filter_button_style())
