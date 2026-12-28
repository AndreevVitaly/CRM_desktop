from ui.persistent_table import QTableWidget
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
    QTableWidgetItem,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QDialog,
    QFormLayout,
    QScrollArea,
    QTextEdit,
    QTextBrowser,
    QDialogButtonBox,
    QComboBox,
)
from PyQt6.QtCore import Qt
import json
import os
from html import escape

from models.db_models import (
    User, Document, DocumentTemplate, DOCUMENT_TYPE_PLAN, DOCUMENT_TYPE_MEETING,
    Encounter, EncounterGroup, Plan, TreatmentPlanItem, KmRecord,
)
from ui.styles import get_colors, RADIUS, FONTS, get_main_stylesheet
from ui.category_visuals import CategoryUnderlineDelegate, mark_category_item


class _ActiveDatabaseProxy:
    def __getattr__(self, name):
        from models import db_models
        return getattr(db_models.db, name)


db = _ActiveDatabaseProxy()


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
        table.doubleClicked.connect(lambda *_: self._open_selected_document())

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
            # Конструктор документов отключён, поэтому старая ссылка на шаблон
            # не должна обращаться к удалённой таблице и ронять список документов.
            return "Документ по прежнему шаблону"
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

        patient = doc.patient
        if doc.doc_type == DOCUMENT_TYPE_MEETING and patient:
            encounter = doc.encounter
            if not encounter:
                encounter = Encounter()
                encounter.patient_id = patient.id
                encounter.doctor_id = (
                    self.user.id if self.user.role == User.ROLE_DOCTOR
                    else doc.author_id or self.user.id
                )
                encounter.started_at = doc.doc_date
                encounter.reason = doc.summary or ""
                encounter.status = Encounter.STATUS_FINISHED
                encounter.document_id = doc.id
                encounter.save()
                doc.encounter_id = encounter.id
                doc.save()
            from ui.encounter_edit_form import EncounterEditDialog

            dialog = EncounterEditDialog(self.user, patient, encounter)
            if dialog.exec():
                self._load_documents()
        elif doc.doc_type == DOCUMENT_TYPE_PLAN and patient:
            from ui.plan_work_items_form import PlanWorkItemsFormDialog

            dialog = PlanWorkItemsFormDialog(self.user, patient, doc)
            if dialog.exec():
                self._load_documents()
        else:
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
        # Конструктор документов отключён вместе с его таблицами. Старые
        # документы редактируются как обычные документы по основным полям.
        template_fields = []
        try:
            saved_values = json.loads(doc.template_values or "{}")
        except (TypeError, ValueError):
            saved_values = {}
        # Хранилище шаблонов отключено; старые документы продолжают открываться
        # по основным полям без обращения к удалённым таблицам конструктора.
        normalized_values = []
        for saved in normalized_values:
            if saved["template_field_id"] is not None:
                saved_values.setdefault(str(saved["template_field_id"]), saved["value"] or "")
            if saved["source_entity"] and saved["source_record_id"] is not None:
                saved_values.setdefault("__source_records__", {}).setdefault(
                    saved["source_entity"], saved["source_record_id"]
                )
        # Снимки старых шаблонов намеренно не активируем: таблицы конструктора
        # удалены, поэтому документ должен открываться как обычный документ.
        template_snapshot = None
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
            relations = db.fetchall("SELECT * FROM document_source_relations WHERE enabled = 1")
            for relation in relations:
                if relation["child_entity"] in entities and relation["parent_entity"] not in {"patient", "custom"}:
                    entities.add(relation["parent_entity"])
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
                "document": Document.get_by_patient(patient_id) if patient_id else [],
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
            if doc not in source_options["document"]:
                source_options["document"].append(doc)
            source_labels = {
                "document": "Документ для подстановки",
                "encounter": "Встреча для подстановки",
                "plan": "План для подстановки",
                "plan_item": "Пункт плана для подстановки",
                "km": "Запись КМ для подстановки",
                "group": "Признак для подстановки",
                "document_ref": "\u0414\u043e\u043a\u0443\u043c\u0435\u043d\u0442 \u0434\u043b\u044f \u043f\u043e\u0434\u0441\u0442\u0430\u043d\u043e\u0432\u043a\u0438",
            }
            saved_sources = saved_values.get("__source_records__", {})
            linked_encounter = doc.encounter
            def source_label(entity, record):
                if entity == "document":
                    return f"{record.doc_date:%d.%m.%Y} · {record.summary or record.doc_type or ('#' + str(record.id))}"
                if entity == "encounter":
                    return f"{record.started_at:%d.%m.%Y %H:%M} · {record.reason or record.status_display}"
                if entity == "plan":
                    return record.title or f"План №{record.id}"
                if entity == "plan_item":
                    return record.event or f"Пункт №{record.id}"
                if entity == "km":
                    return f"{record.callsign} · {record.info_essence or 'КМ'}"
                if entity == "document_ref":
                    return f"{record.doc_date:%d.%m.%Y} · {record.doc_number or record.doc_type or record.summary or ('#' + str(record.id))}"
                return getattr(record, "name", str(record.id))
            for entity in ("document", "encounter", "plan", "plan_item", "km", "group", "document_ref"):
                if entity not in entities:
                    continue
                combo = QComboBox()
                combo.addItem("Не выбрано", None)
                records = source_options.get(entity, [])
                linked = {
                    "document": doc.id,
                    "encounter": linked_encounter.id if linked_encounter else None,
                    "plan": None,
                    "plan_item": linked_encounter.treatment_plan_item_id if linked_encounter else None,
                    "km": None,
                    "group": doc.group_id or (linked_encounter.group_id if linked_encounter else None),
                    "document_ref": None,
                }.get(entity)
                selected_id = saved_sources.get(entity, linked)
                from ui.document_templates_page import filter_related_records
                records = filter_related_records(entity, records, source_objects, relations)
                for record in records:
                    combo.addItem(source_label(entity, record), record)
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
                for relation in relations:
                    child = relation["child_entity"]
                    if relation["parent_entity"] != entity or child not in source_combos:
                        continue
                    child_combo = source_combos[child]
                    previous_id = getattr(child_combo.currentData(), "id", None)
                    child_records = filter_related_records(child, source_options.get(child, []), source_objects, relations)
                    child_combo.blockSignals(True)
                    child_combo.clear()
                    child_combo.addItem("Не выбрано", None)
                    for record in child_records:
                        child_combo.addItem(source_label(child, record), record)
                        if record.id == previous_id:
                            child_combo.setCurrentIndex(child_combo.count() - 1)
                    child_combo.blockSignals(False)
                    source_objects[child] = child_combo.currentData()
                    update_source_values(child)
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
            missing = [
                field["name"] for field in template_fields
                if field["required"] and not str(values.get(str(field["id"]), "") or "").strip()
            ]
            if missing:
                QMessageBox.warning(dialog, "Не заполнены обязательные поля", "Заполните поля: " + ", ".join(missing))
                return
            values["__source_records__"] = {
                entity: (combo.currentData().id if combo.currentData() else None)
                for entity, combo in source_combos.items()
            }
            values["__template_snapshot__"] = template_snapshot or {
                "template_id": template_id,
                "name": doc.summary,
                "version": doc.template_version or 1,
                "fields": [dict(field) for field in template_fields],
                "layout_json": (DocumentTemplate.get_by_id(template_id).layout_json if template_id and DocumentTemplate.get_by_id(template_id) else "[]"),
            }
            values["__template_snapshot__"]["fields"] = [
                {
                    "id": field["id"], "name": field["name"],
                    "source_key": field.get("source_key", "") if isinstance(field, dict) else (field["source_key"] or ""),
                    "field_type": field.get("field_type", "source") if isinstance(field, dict) else (field["field_type"] or "source"),
                    "required": int(field.get("required", 0) if isinstance(field, dict) else field["required"] or 0),
                    "order_num": int(field.get("order_num", 0) if isinstance(field, dict) else field["order_num"] or 0),
                }
                for field in template_fields
            ]
            if saved_values.get("__generated_file__"):
                values["__generated_file__"] = saved_values["__generated_file__"]
            doc.template_values = json.dumps(values, ensure_ascii=False)
            doc.template_snapshot = json.dumps(values["__template_snapshot__"], ensure_ascii=False)
            doc.template_version = values["__template_snapshot__"].get("version", doc.template_version or 1)
            doc.content = "\n".join(
                f"{field['name']}: {values.get(str(field['id']), '')}"
                for field in template_fields
            )
        else:
            doc.content = controls[0][1].toPlainText().strip()
        if template_fields:
            with db.transaction():
                doc.save()
                from ui.document_templates_page import save_document_template_values
                save_document_template_values(doc.id, [
                    (field["id"], field["name"], field.get("source_key", "") if isinstance(field, dict) else (field["source_key"] or ""), field.get("field_type", "source") if isinstance(field, dict) else (field["field_type"] or "source"))
                    for field in template_fields
                ], values)
        else:
            doc.save()
        file_update_error = None
        if template_fields:
            generated_file = saved_values.get("__generated_file__") or doc.location
            if saved_values.get("__generated_file__") and not os.path.isfile(generated_file):
                file_update_error = "Исходный файл не найден по сохранённому пути."
            elif generated_file and os.path.isfile(generated_file):
                try:
                    from ui.document_templates_page import generate_template_file

                    template = DocumentTemplate.get_by_id(template_id)
                    if template and template_snapshot:
                        template.layout_json = template_snapshot.get("layout_json", template.layout_json)
                    if template and os.path.splitext(generated_file)[1].lower() in {".docx", ".xlsx"}:
                        render_sources = {
                            "patient": doc.patient,
                            "document": doc,
                            "doctor": doc.author,
                            "group": doc.group,
                            "__field_values__": {
                                field_id: values.get(field_id, "")
                                for field_id, _editor, _source_key in controls
                            },
                        }
                        render_sources.update(source_objects)
                        fields_for_export = [
                            (field["id"], field["name"], field["source_key"] or "", field["field_type"] or "source")
                            for field in template_fields
                        ]
                        generate_template_file(template, fields_for_export, render_sources, generated_file)
                except Exception as exc:
                    file_update_error = str(exc)
        self._load_documents()
        if file_update_error:
            QMessageBox.warning(
                self,
                "Содержимое сохранено",
                f"Данные сохранены в PULSAR, но файл документа не удалось обновить:\n{file_update_error}",
            )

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
        dialog.setWindowTitle(f"Просмотр документа №{doc_title_number}")
        dialog.resize(860, 680)
        dialog.setMinimumSize(640, 440)

        colors = get_colors()
        layout = QVBoxLayout(dialog)
        layout.setSpacing(14)
        layout.setContentsMargins(24, 24, 24, 20)

        title = QLabel(f"Документ №{doc_title_number}")
        title.setStyleSheet("font-size: 16pt; font-weight: 600;")
        layout.addWidget(title)

        current_patient_number = (
            (patient.personal_number if patient else "")
            or doc.patient_personal_number
            or "—"
        )
        metadata = [
            ("Вид документа", self._get_doc_type_display(doc)),
            ("Дата", doc.doc_date.strftime("%d.%m.%Y") if doc.doc_date else "—"),
            ("Категория АА", patient.callsign if patient else "—"),
            ("Личный номер", current_patient_number),
            ("Признак", group.name if group else "—"),
            ("Гриф секретности", doc.classification_display),
            ("Автор", author.full_name if author else "—"),
            ("Куда приобщён", doc.location or "—"),
        ]
        meta_html = "".join(
            f'<tr><td class="label">{escape(label)}</td><td>{escape(str(value or "—"))}</td></tr>'
            for label, value in metadata
        )
        content = (doc.content or "").strip()
        summary = (doc.summary or "").strip()
        if content:
            body = escape(content).replace("\n", "<br>")
        else:
            body = '<span class="empty">Текст документа пока не добавлен.</span>'
        summary_html = (
            f'<p class="summary">{escape(summary).replace(chr(10), "<br>")}</p>'
            if summary else ""
        )
        viewer = QTextBrowser(dialog)
        viewer.setOpenExternalLinks(False)
        viewer.setStyleSheet(
            f"QTextBrowser {{ background: {colors['surface']}; color: {colors['text']}; "
            f"border: 1px solid {colors['line']}; border-radius: {RADIUS['md']}px; "
            "padding: 20px; font-size: 11pt; }}"
        )
        viewer.setHtml(
            f'<style>body{{color:{colors["text"]};font-family:"Segoe UI",sans-serif;}}'
            f'table{{width:100%;border-collapse:collapse;margin-bottom:22px;}}'
            f'td{{padding:5px 12px 5px 0;vertical-align:top;}}'
            f'.label{{color:{colors["text_muted"]};width:165px;}}'
            f'h2{{font-size:13pt;margin:18px 0 10px 0;}}'
            f'.summary{{font-weight:600;line-height:1.5;}}'
            f'.body{{line-height:1.6;white-space:pre-wrap;}}'
            f'.empty{{color:{colors["text_muted"]};font-style:italic;}}</style>'
            f'<table>{meta_html}</table><h2>Содержание документа</h2>'
            f'{summary_html}<div class="body">{body}</div>'
        )
        layout.addWidget(viewer, 1)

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
