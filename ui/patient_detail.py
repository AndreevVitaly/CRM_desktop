from ui.persistent_table import QTableWidget
"""
Детальная карточка категории АА
"""

from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QFrame,
    QPushButton,
    QTabWidget,
    QTableWidgetItem,
    QHeaderView,
    QTextEdit,
    QLineEdit,
    QComboBox,
    QMessageBox,
    QDateEdit,
    QTimeEdit,
    QSpinBox,
    QGroupBox,
    QGridLayout,
    QWidget,
    QMenu,
    QFileDialog,
    QScrollArea,
)
from PyQt6.QtCore import Qt, QDate, QTime
from PyQt6.QtGui import QFont, QCursor, QColor
from datetime import datetime
from pathlib import Path

from models.db_models import (
    User,
    Patient,
    Encounter,
    Note,
    Prescription,
    Diagnosis,
    TreatmentPlanItem,
    PatientInteraction,
    Facility,
    Document,
    DOCUMENT_CLASSIFICATION_CHOICES,
    DOCUMENT_TYPE_PLAN,
)
from ui.styles import get_colors, FONTS, RADIUS



class EncounterViewDialog(QDialog):
    """Полноэкранный просмотр данных встречи без режима редактирования."""

    def __init__(self, user: User, patient: Patient, document: Document, encounter: Encounter, parent=None, on_changed=None):
        super().__init__(parent)
        self.user = user
        self.patient = patient
        self.document = document
        self.encounter = encounter
        self.on_changed = on_changed
        self.colors = get_colors()
        self.setWindowTitle(f"Данные встречи: {patient.full_name}")
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self.setMinimumSize(1100, 760)
        self._init_ui()
        self.showMaximized()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(16)

        title = QLabel(self._title_text())
        title.setFont(QFont(FONTS["family"], 18, QFont.Weight.Bold))
        title.setWordWrap(True)
        layout.addWidget(title)

        meta = QLabel(self._meta_text())
        meta.setObjectName("muted")
        meta.setWordWrap(True)
        layout.addWidget(meta)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        grid = QGridLayout(content)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(14)

        left = QVBoxLayout()
        left.setSpacing(12)
        right = QVBoxLayout()
        right.setSpacing(12)

        left.addWidget(self._section_title("Основные данные"))
        left.addWidget(self._info_grid([
            ("Дата", self._format_datetime(self.encounter.started_at or self.document.doc_date)),
            ("Работник", self._doctor_name()),
            ("Результат", self.encounter.meeting_result_display or "—"),
            ("Статус", self.encounter.status_display or "—"),
            ("Признак", self.encounter.group.name if self.encounter.group else "—"),
            ("Документ", self.document.doc_number or f"#{self.document.id}"),
            ("Причина", self.encounter.reason or self.document.summary or "—"),
        ]))

        left.addWidget(self._text_block("Информация от источника", self.encounter.patient_info))
        left.addWidget(self._text_block("Описание встречи", self.encounter.meeting_description))
        left.addWidget(self._text_block("Мероприятия для исполнения источником", self.encounter.patient_tasks))
        left.addStretch()

        right.addWidget(self._section_title("Оценка информации"))
        right.addWidget(self._info_grid([
            ("Актуальность", self.encounter.information_relevance or "—"),
            ("Важность", self.encounter.information_importance or "—"),
            ("Своевременность", self._choice_label(Encounter.INFORMATION_TIMELINESS_CHOICES, self.encounter.information_timeliness)),
            ("Полнота", self._choice_label(Encounter.INFORMATION_COMPLETENESS_CHOICES, self.encounter.information_completeness)),
            ("Новизна", self._choice_label(Encounter.INFORMATION_NOVELTY_CHOICES, self.encounter.information_novelty)),
            ("Достоверность", self._choice_label(Encounter.INFORMATION_RELIABILITY_CHOICES, self.encounter.information_reliability)),
        ]))

        right.addWidget(self._text_block("Мероприятия в отношении категории АА", self.encounter.patient_measures))
        right.addWidget(self._text_block("Мероприятия общего формата", self.encounter.general_measures))
        right.addWidget(self._informants_table())
        right.addStretch()

        left_widget = QWidget()
        left_widget.setLayout(left)
        right_widget = QWidget()
        right_widget.setLayout(right)
        grid.addWidget(left_widget, 0, 0)
        grid.addWidget(right_widget, 0, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        scroll.setWidget(content)
        layout.addWidget(scroll, 1)

        buttons = QHBoxLayout()
        buttons.addStretch()
        edit_btn = QPushButton("Редактировать")
        edit_btn.setFixedHeight(40)
        edit_btn.setMinimumWidth(140)
        edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        edit_btn.clicked.connect(self._edit_encounter)
        buttons.addWidget(edit_btn)

        close_btn = QPushButton("Закрыть")
        close_btn.setFixedHeight(40)
        close_btn.setMinimumWidth(120)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)

        self.setStyleSheet(self._style())

    def _edit_encounter(self):
        from ui.encounter_edit_form import EncounterEditDialog

        dialog = EncounterEditDialog(self.user, self.patient, self.encounter)
        if dialog.exec():
            if self.encounter.id and not self.document.encounter_id:
                self.document.encounter_id = self.encounter.id
                self.document.save()
            refreshed = Encounter.get_by_id(self.encounter.id) if self.encounter.id else None
            if refreshed:
                self.encounter = refreshed
            refreshed_document = Document.get_by_id(self.document.id) if self.document.id else None
            if refreshed_document:
                self.document = refreshed_document
            if self.on_changed:
                self.on_changed()
            self.accept()

    def _title_text(self) -> str:
        patient_part = f"{self.patient.callsign or '—'} л.н. {self.patient.personal_number or '—'}"
        if self.encounter.meeting_result == "message":
            return f"Сообщение от {patient_part}"
        if self.encounter.meeting_result == "certificate":
            return f"Справка о встрече с {patient_part}"
        if self.encounter.meeting_result_display:
            return f"{self.encounter.meeting_result_display} {patient_part}"
        return f"Встреча с {patient_part}"

    def _meta_text(self) -> str:
        parts = [
            self._format_datetime(self.encounter.started_at or self.document.doc_date),
            self._doctor_name(),
            self.document.doc_number or f"#{self.document.id}",
        ]
        return " • ".join(part for part in parts if part and part != "—")

    def _doctor_name(self) -> str:
        if self.encounter.doctor:
            return self.encounter.doctor.full_name
        if self.document.author:
            return self.document.author.full_name
        return "—"

    @staticmethod
    def _format_datetime(value) -> str:
        if not value:
            return "—"
        if isinstance(value, datetime):
            return value.strftime("%d.%m.%Y %H:%M")
        if hasattr(value, "strftime"):
            return value.strftime("%d.%m.%Y")
        return str(value)

    @staticmethod
    def _choice_label(choices, value) -> str:
        if not value:
            return "—"
        return dict(choices).get(value, value)

    def _section_title(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setFont(QFont(FONTS["family"], 12, QFont.Weight.Bold))
        return label

    def _info_grid(self, rows: list[tuple[str, str]]) -> QWidget:
        widget = QFrame()
        widget.setObjectName("viewPanel")
        layout = QGridLayout(widget)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setHorizontalSpacing(14)
        layout.setVerticalSpacing(8)
        for row, (label_text, value_text) in enumerate(rows):
            label = QLabel(label_text)
            label.setObjectName("fieldLabel")
            value = QLabel(value_text or "—")
            value.setWordWrap(True)
            layout.addWidget(label, row, 0, Qt.AlignmentFlag.AlignTop)
            layout.addWidget(value, row, 1)
        layout.setColumnStretch(1, 1)
        return widget

    def _text_block(self, title: str, text: str) -> QWidget:
        widget = QFrame()
        widget.setObjectName("viewPanel")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        label = QLabel(title)
        label.setFont(QFont(FONTS["family"], 11, QFont.Weight.Bold))
        value = QLabel(text or "—")
        value.setWordWrap(True)
        value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(label)
        layout.addWidget(value)
        return widget

    def _informants_table(self) -> QWidget:
        from models.db_models import EncounterInformant

        widget = QFrame()
        widget.setObjectName("viewPanel")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)
        layout.addWidget(self._section_title("О ком сообщил источник"))

        table = QTableWidget()
        table.setColumnCount(4)
        table.setHorizontalHeaderLabels(["ФИО", "Должность", "Место работы", "Суть информации / меры"])
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.verticalHeader().setVisible(False)
        table.setShowGrid(True)
        table.setMinimumHeight(220)
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

        informants = EncounterInformant.get_by_encounter(self.encounter.id) if self.encounter.id else []
        table.setRowCount(len(informants) if informants else 1)
        if not informants:
            table.setSpan(0, 0, 1, 4)
            table.setItem(0, 0, QTableWidgetItem("—"))
        for row, item in enumerate(informants):
            info = "\n".join(part for part in (item.info_essence, item.measures_taken) if part) or "—"
            values = [item.full_name or "—", item.position or "—", item.workplace or "—", info]
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                table.setItem(row, column, cell)
        table.resizeRowsToContents()
        layout.addWidget(table)
        return widget

    def _style(self) -> str:
        colors = self.colors
        return f"""
            QDialog {{ background-color: {colors['bg']}; color: {colors['text']}; }}
            QLabel {{
                color: {colors['text']};
                background-color: transparent;
                border: none;
            }}
            QLabel#muted, QLabel#fieldLabel {{ color: {colors['text_muted']}; }}
            QFrame#viewPanel {{
                background-color: {colors['surface']};
                border: 1px solid {colors['line']};
                border-radius: {RADIUS['sm']}px;
            }}
            QFrame#viewPanel QLabel,
            QFrame#viewPanel QWidget {{
                background-color: {colors['surface']};
                border: none;
            }}
            QScrollArea {{ border: none; background-color: {colors['bg']}; }}
            QScrollArea QWidget {{ background-color: {colors['bg']}; }}
            QTableWidget {{
                background-color: {colors['surface']};
                alternate-background-color: {colors['surface']};
                color: {colors['text']};
                border: 1px solid {colors['line']};
                gridline-color: {colors['line']};
            }}
            QTableWidget::viewport {{ background-color: {colors['surface']}; }}
            QTableWidget::item {{
                background-color: {colors['surface']};
                color: {colors['text']};
                border: none;
            }}
            QHeaderView::section {{
                background-color: {colors['table_header_bg']};
                color: {colors['text_muted']};
                border: none;
                border-bottom: 1px solid {colors['line']};
                padding: 8px;
            }}
            QPushButton {{
                background-color: {colors['surface']};
                color: {colors['text']};
                border: 1px solid {colors['line']};
                border-radius: {RADIUS['md']}px;
                padding: 8px 18px;
            }}
            QPushButton:hover {{ background-color: {colors['surface_muted']}; }}
        """
class PatientDetailDialog(QDialog):
    """Диалог детальной информации о категории АА"""

    def __init__(self, user: User, patient_id: int):
        super().__init__()
        self.user = user
        self.patient = Patient.get_by_id(patient_id)
        self.setWindowTitle(f"Категория АА: {self.patient.full_name}")
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.WindowMinimizeButtonHint
            | Qt.WindowType.WindowMaximizeButtonHint
            | Qt.WindowType.WindowCloseButtonHint
        )
        self.setMinimumSize(1000, 700)
        self._init_ui()
        self.showMaximized()

    def _init_ui(self):
        """Инициализация интерфейса"""
        try:
            colors = get_colors()
            self._colors = colors

            layout = self.layout()
            if layout is None:
                layout = QVBoxLayout()
                self.setLayout(layout)
            else:
                self._clear_layout(layout)
            layout.setSpacing(16)
            layout.setContentsMargins(20, 20, 20, 20)

            # Заголовок
            header = self._create_header()
            layout.addWidget(header)

            # Вкладки
            self.tabs = QTabWidget()
            self.tabs.addTab(self._create_info_tab(), "Информация")
            self.tabs.addTab(self._create_encounters_tab(), "Встречи")
            self.plan_tab_index = 2  # Индекс вкладки "План"
            self.tabs.addTab(self._create_plan_tab(), "План")
            self.tabs.addTab(self._create_documents_tab(), "Документы")
            self.tabs.addTab(self._create_log_tab(), "Журнал")
            self.tabs.currentChanged.connect(self._on_detail_tab_changed)

            layout.addWidget(self.tabs, 1)

            # Кнопки
            buttons_layout = QHBoxLayout()
            buttons_layout.addStretch()

            can_manage_patient = self.user.role in (
                User.ROLE_ADMIN,
                User.ROLE_REGISTRAR,
                User.ROLE_LEAD,
            ) or self.patient.doctor_id == self.user.id
            if can_manage_patient:
                edit_btn = QPushButton("Редактировать")
                edit_btn.setObjectName("secondaryBtn")
                edit_btn.setFixedHeight(40)
                edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                edit_btn.setStyleSheet(self._get_dialog_button_style(colors))
                edit_btn.clicked.connect(self._edit_patient)
                buttons_layout.addWidget(edit_btn)

            if self.user.role in (User.ROLE_ADMIN, User.ROLE_REGISTRAR) or (
                self.patient.doctor_id == self.user.id
            ):
                delete_btn = QPushButton("Удалить")
                delete_btn.setObjectName("secondaryBtn")
                delete_btn.setFixedHeight(40)
                delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                delete_btn.setStyleSheet(self._get_dialog_button_style(colors))
                delete_btn.clicked.connect(self._delete_patient)
                buttons_layout.addWidget(delete_btn)

            close_btn = QPushButton("Закрыть")
            close_btn.setObjectName("secondaryBtn")
            close_btn.setFixedHeight(40)
            close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            close_btn.setStyleSheet(self._get_dialog_button_style(colors))
            close_btn.clicked.connect(self.accept)
            buttons_layout.addWidget(close_btn)

            layout.addLayout(buttons_layout)

            self.setStyleSheet(
                f"background-color: {colors['bg']}; color: {colors['text']}; QGroupBox {{ color: {colors['text']}; }}"
            )
        except Exception as e:
            import traceback

            error_msg = (
                f"Ошибка при создании интерфейса:\n{str(e)}\n\n{traceback.format_exc()}"
            )
            print(error_msg)
            QMessageBox.critical(None, "Ошибка", error_msg)
            raise

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            child_layout = item.layout()
            if child_layout:
                self._clear_layout(child_layout)
            widget = item.widget()
            if widget:
                widget.deleteLater()

    def update_theme(self):
        """Обновление темы у уже открытой карточки категории АА."""
        current_tab = self.tabs.currentIndex() if hasattr(self, "tabs") else 0
        self._init_ui()
        if hasattr(self, "tabs") and 0 <= current_tab < self.tabs.count():
            self.tabs.setCurrentIndex(current_tab)
        self.update()

    def _get_status_color(self, is_completed):
        """Получить цвет статуса выполнения"""
        if is_completed:
            return Qt.GlobalColor.darkGreen
        # Для "В ожидании" — цвет текста текущей темы
        from PyQt6.QtGui import QColor

        text_color = self._colors.get("text", Qt.GlobalColor.black)
        return QColor(text_color)

    def _get_encounter_status_color(self, status: str):
        """Цвет статуса встречи в таблице."""
        colors = get_colors()
        status_colors = {
            "PLANNED": colors["accent"],
            "INPROGRESS": colors["warning"],
            "FINISHED": colors["success"],
        }
        return QColor(status_colors.get(status, colors["text"]))

    def _create_header(self) -> QFrame:
        """Заголовок с информацией о категории АА"""
        colors = get_colors()

        header = QFrame()
        header.setObjectName("card")
        header.setFixedHeight(100)
        header.setStyleSheet(
            f"""
            QFrame#card {{
                background-color: {colors['surface']};
                border: 1px solid {colors['line']};
                border-radius: {RADIUS['lg']}px;
                padding: 16px;
            }}
        """
        )

        layout = QHBoxLayout(header)

        # Информация
        info_layout = QVBoxLayout()

        name_label = QLabel(self.patient.full_name)
        name_label.setStyleSheet(
            f"font-size: {FONTS['size_xlarge']}pt; font-weight: bold; color: {colors['text']}; background-color: transparent;"
        )
        name_label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        info_layout.addWidget(name_label)

        details = f"{self.patient.age} лет • {'Мужской' if self.patient.gender == 'M' else 'Женский'}"
        details += f" • {self.patient.department_display}"
        if self.patient.doctor:
            details += f" • Работник: {self.patient.doctor.full_name}"

        details_label = QLabel(details)
        details_label.setObjectName("muted")
        details_label.setStyleSheet(
            f"color: {colors['text_muted']}; background-color: transparent;"
        )
        details_label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        info_layout.addWidget(details_label)

        layout.addLayout(info_layout)
        layout.addStretch()

        # Статус
        status_label = QLabel("Активен" if self.patient.is_active else "Скрыт")
        status_label.setStyleSheet(
            f"""
            font-weight: bold;
            color: {colors['success'] if self.patient.is_active else colors['warning']};
            background-color: transparent;
        """
        )
        status_label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        layout.addWidget(status_label)

        return header

    def _get_dialog_button_style(self, colors) -> str:
        return f"""
            QPushButton#secondaryBtn {{
                background-color: transparent;
                border: 2px solid {colors['line']};
                border-radius: {RADIUS['md']}px;
                padding: 8px 18px;
                font-weight: 600;
                color: {colors['text']};
            }}
            QPushButton#secondaryBtn:hover {{
                background-color: {colors['surface_muted']};
                border: 2px solid {colors['accent']};
                color: {colors['accent']};
            }}
            QPushButton#secondaryBtn:pressed {{
                background-color: {colors['accent']};
                border: 2px solid {colors['accent']};
                color: #FFFFFF;
            }}
        """

    def _create_info_tab(self) -> QWidget:
        """Вкладка информации"""
        colors = get_colors()

        widget = QWidget()
        main_layout = QVBoxLayout()
        main_layout.setSpacing(16)
        main_layout.setContentsMargins(16, 16, 16, 16)

        # Скролл для контента
        from PyQt6.QtWidgets import QScrollArea

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background-color: transparent; border: none;")

        content_widget = QWidget()
        layout = QGridLayout()
        layout.setSpacing(12)
        layout.setContentsMargins(0, 0, 0, 0)

        row = 0

        # Личные данные (левая колонка)
        fields = [
            (
                "Тип категории АА:",
                {
                    "adult": "Категория А",
                    "child": "Категория Д",
                    "undefined": "Категория К",
                }.get(self.patient.patient_type, "—"),
            ),
            ("Позывной:", self.patient.callsign or "—"),
            ("Личный номер:", self.patient.personal_number or "—"),
            (
                "Пол:",
                {"M": "Мужской", "F": "Женский"}.get(self.patient.gender, "—"),
            ),
            ("Отделение:", self.patient.department_display or "—"),
            (
                "Работник:",
                self.patient.doctor.full_name if self.patient.doctor else "Не назначен",
            ),
        ]

        for label, value in fields:
            lbl = QLabel(label)
            lbl.setStyleSheet("font-weight: bold; background-color: transparent;")
            layout.addWidget(lbl, row, 0)

            val = QLabel(value)
            val.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
            val.setStyleSheet(
                f"color: {colors['text']}; background-color: transparent;"
            )
            layout.addWidget(val, row, 1)
            row += 1

        # Контакты (правая колонка)
        row_contacts = 0
        col = 2
        contact_fields = [
            ("Контакт для связи:", self.patient.emergency_contact or "—"),
        ]

        for label, value in contact_fields:
            lbl = QLabel(label)
            lbl.setStyleSheet("font-weight: bold; background-color: transparent;")
            layout.addWidget(lbl, row_contacts, col)

            val = QLabel(value)
            val.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
            val.setStyleSheet(
                f"color: {colors['text']}; background-color: transparent;"
            )
            layout.addWidget(val, row_contacts, col + 1)
            row_contacts += 1

        # Документы и место размещения (продолжение левой колонки)
        row = len(fields)
        doc_fields = [
            ("Полис ОМС:", self.patient.insurance_number or "—"),
            ("Место работы:", self.patient.employer or "—"),
        ]

        for label, value in doc_fields:
            lbl = QLabel(label)
            lbl.setStyleSheet("font-weight: bold; background-color: transparent;")
            layout.addWidget(lbl, row, 0)

            val = QLabel(value)
            val.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
            val.setStyleSheet(
                f"color: {colors['text']}; background-color: transparent;"
            )
            layout.addWidget(val, row, 1)
            row += 1

        # Место размещения
        if self.patient.facility:
            facility_text = (
                f"{self.patient.facility.name} ({self.patient.facility.type_display})"
            )
            lbl = QLabel("Место размещения:")
            lbl.setStyleSheet("font-weight: bold; background-color: transparent;")
            layout.addWidget(lbl, row, 0)

            val = QLabel(facility_text)
            val.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
            val.setStyleSheet(
                f"color: {colors['text']}; background-color: transparent;"
            )
            layout.addWidget(val, row, 1)

        layout.setColumnStretch(1, 1)
        layout.setColumnStretch(3, 1)

        # Новая строка для документов
        row = max(row, row_contacts)

        # Справка об изучении
        row += 1
        study_group = QGroupBox("Справка об изучении")
        study_group.setStyleSheet(
            """
            QGroupBox {
                font-weight: bold;
                border: 1px solid """
            + colors["line"]
            + """;
                border-radius: """
            + str(RADIUS["md"])
            + """px;
                margin-top: 8px;
                padding-top: 12px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 8px;
            }
        """
        )
        study_layout = QGridLayout()
        study_layout.setSpacing(8)
        study_layout.setContentsMargins(12, 16, 12, 12)

        study_layout.addWidget(QLabel("Номер дела:"), 0, 0)
        study_case_label = QLabel(self.patient.study_case_number or "—")
        study_case_label.setStyleSheet(
            f"color: {colors['text']}; background-color: transparent;"
        )
        study_case_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.NoTextInteraction
        )
        study_layout.addWidget(study_case_label, 0, 1)

        study_layout.addWidget(QLabel("Номера листов:"), 1, 0)
        study_sheets_label = QLabel(self.patient.study_sheet_numbers or "—")
        study_sheets_label.setStyleSheet(
            f"color: {colors['text']}; background-color: transparent;"
        )
        study_sheets_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.NoTextInteraction
        )
        study_layout.addWidget(study_sheets_label, 1, 1)

        study_group.setLayout(study_layout)
        layout.addWidget(study_group, row, 0, 1, 4)

        # Рапорт на поступление
        row += 1
        admission_group = QGroupBox("Рапорт на поступление")
        admission_group.setStyleSheet(
            """
            QGroupBox {
                font-weight: bold;
                border: 1px solid """
            + colors["line"]
            + """;
                border-radius: """
            + str(RADIUS["md"])
            + """px;
                margin-top: 8px;
                padding-top: 12px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 8px;
            }
        """
        )
        admission_layout = QGridLayout()
        admission_layout.setSpacing(8)
        admission_layout.setContentsMargins(12, 16, 12, 12)

        admission_layout.addWidget(QLabel("Номер документа:"), 0, 0)
        admission_number_label = QLabel(self.patient.admission_report_number or "—")
        admission_number_label.setStyleSheet(
            f"color: {colors['text']}; background-color: transparent;"
        )
        admission_number_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.NoTextInteraction
        )
        admission_layout.addWidget(admission_number_label, 0, 1)

        admission_layout.addWidget(QLabel("Дата документа:"), 1, 0)
        admission_date_label = QLabel(
            self.patient.admission_report_date.strftime("%d.%m.%Y")
            if self.patient.admission_report_date
            else "—"
        )
        admission_date_label.setStyleSheet(
            f"color: {colors['text']}; background-color: transparent;"
        )
        admission_date_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.NoTextInteraction
        )
        admission_layout.addWidget(admission_date_label, 1, 1)

        admission_layout.addWidget(QLabel("Дата санкции:"), 2, 0)
        admission_sanction_label = QLabel(
            self.patient.admission_sanction_date.strftime("%d.%m.%Y")
            if self.patient.admission_sanction_date
            else "—"
        )
        admission_sanction_label.setStyleSheet(
            f"color: {colors['text']}; background-color: transparent;"
        )
        admission_sanction_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.NoTextInteraction
        )
        admission_layout.addWidget(admission_sanction_label, 2, 1)

        admission_group.setLayout(admission_layout)
        layout.addWidget(admission_group, row, 0, 1, 4)

        # Рапорт о поступлении
        row += 1
        arrival_group = QGroupBox("Рапорт о поступлении")
        arrival_group.setStyleSheet(
            """
            QGroupBox {
                font-weight: bold;
                border: 1px solid """
            + colors["line"]
            + """;
                border-radius: """
            + str(RADIUS["md"])
            + """px;
                margin-top: 8px;
                padding-top: 12px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 8px;
            }
        """
        )
        arrival_layout = QGridLayout()
        arrival_layout.setSpacing(8)
        arrival_layout.setContentsMargins(12, 16, 12, 12)

        arrival_layout.addWidget(QLabel("Номер документа:"), 0, 0)
        arrival_number_label = QLabel(self.patient.arrival_report_number or "—")
        arrival_number_label.setStyleSheet(
            f"color: {colors['text']}; background-color: transparent;"
        )
        arrival_number_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.NoTextInteraction
        )
        arrival_layout.addWidget(arrival_number_label, 0, 1)

        arrival_layout.addWidget(QLabel("Дата документа:"), 1, 0)
        arrival_date_label = QLabel(
            self.patient.arrival_report_date.strftime("%d.%m.%Y")
            if self.patient.arrival_report_date
            else "—"
        )
        arrival_date_label.setStyleSheet(
            f"color: {colors['text']}; background-color: transparent;"
        )
        arrival_date_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.NoTextInteraction
        )
        arrival_layout.addWidget(arrival_date_label, 1, 1)

        arrival_layout.addWidget(QLabel("Дата санкции:"), 2, 0)
        arrival_sanction_label = QLabel(
            self.patient.arrival_sanction_date.strftime("%d.%m.%Y")
            if self.patient.arrival_sanction_date
            else "—"
        )
        arrival_sanction_label.setStyleSheet(
            f"color: {colors['text']}; background-color: transparent;"
        )
        arrival_sanction_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.NoTextInteraction
        )
        arrival_layout.addWidget(arrival_sanction_label, 2, 1)

        arrival_group.setLayout(arrival_layout)
        layout.addWidget(arrival_group, row, 0, 1, 4)

        content_widget.setLayout(layout)
        scroll.setWidget(content_widget)
        main_layout.addWidget(scroll)

        widget.setLayout(main_layout)
        return widget

    def _create_encounters_tab(self) -> QWidget:
        """Вкладка встреч"""
        colors = get_colors()

        widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        filter_layout = QHBoxLayout()
        filter_layout.setSpacing(8)

        filter_label = QLabel("Статус:")
        filter_label.setStyleSheet(f"color: {colors['text_muted']};")
        filter_layout.addWidget(filter_label)

        self.encounter_status_filter = QComboBox()
        self.encounter_status_filter.setMinimumHeight(34)
        self.encounter_status_filter.setMaximumWidth(220)
        self.encounter_status_filter.addItem("Все", "")
        self.encounter_status_filter.addItem("Запланирован", "PLANNED")
        self.encounter_status_filter.addItem("В процессе", "INPROGRESS")
        self.encounter_status_filter.addItem("Завершен", "FINISHED")
        self.encounter_status_filter.currentIndexChanged.connect(self._load_encounters)
        self.encounter_status_filter.setStyleSheet(
            f"""
            QComboBox {{
                background-color: {colors['surface']};
                color: {colors['text']};
                border: 1px solid {colors['line']};
                border-radius: 6px;
                padding: 6px 10px;
            }}
            QComboBox:hover {{
                border-color: {colors['accent']};
            }}
            QComboBox QAbstractItemView {{
                background-color: {colors['surface']};
                color: {colors['text']};
                selection-background-color: {colors['accent_light']};
            }}
            """
        )
        filter_layout.addWidget(self.encounter_status_filter)

        filter_layout.addStretch()

        edit_encounter_btn = QPushButton("РЕДАКТИРОВАТЬ")
        edit_encounter_btn.setObjectName("actionButton")
        edit_encounter_btn.setFixedHeight(36)
        edit_encounter_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        edit_encounter_btn.clicked.connect(self._edit_encounter)
        filter_layout.addWidget(edit_encounter_btn)

        word_btn = QPushButton("WORD")
        word_btn.setObjectName("actionButton")
        word_btn.setFixedHeight(36)
        word_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        word_btn.clicked.connect(self._export_selected_encounter_word)
        filter_layout.addWidget(word_btn)

        excel_btn = QPushButton("EXCEL")
        excel_btn.setObjectName("actionButton")
        excel_btn.setFixedHeight(36)
        excel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        excel_btn.clicked.connect(self._export_encounters_excel)
        filter_layout.addWidget(excel_btn)

        layout.addLayout(filter_layout)

        # Таблица встреч
        self.encounters_table = QTableWidget()
        self.encounters_table.setColumnCount(9)
        self.encounters_table.setHorizontalHeaderLabels(
            [
                "Дата",
                "Работник",
                "Результат",
                "Причина",
                "Признак",
                "Статус",
                "Информация",
                "Документ",
                "Заметки",
            ]
        )

        header = self.encounters_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.ResizeToContents)

        self.encounters_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.encounters_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.encounters_table.verticalHeader().setVisible(False)
        self.encounters_table.setShowGrid(False)
        self.encounters_table.doubleClicked.connect(self._open_encounter_view)

        layout.addWidget(self.encounters_table, 1)

        self._load_encounters()

        widget.setLayout(layout)
        return widget

    def _load_encounters(self):
        """Загрузка встреч из документов типа "Встреча" с данными из Encounter"""
        self.encounters_table.setRowCount(0)

        from models.db_models import Document, DOCUMENT_TYPE_MEETING, Encounter

        # Получаем все документы типа "Встреча" категории АА
        documents = Document.get_by_patient(self.patient.id)
        encounter_docs = [d for d in documents if d.doc_type == DOCUMENT_TYPE_MEETING]
        selected_status = ""
        if hasattr(self, "encounter_status_filter"):
            selected_status = self.encounter_status_filter.currentData() or ""
        for doc in encounter_docs:
            encounter = doc.encounter
            status = (
                encounter.status
                if encounter and encounter.status
                else Encounter.STATUS_FINISHED
            )
            if selected_status and status != selected_status:
                continue
            row = self.encounters_table.rowCount()
            self.encounters_table.insertRow(row)

            # Дата документа
            date_str = doc.doc_date.strftime("%d.%m.%Y") if doc.doc_date else "—"
            date_item = QTableWidgetItem(date_str)
            date_item.setData(Qt.ItemDataRole.UserRole, doc.id)
            self.encounters_table.setItem(row, 0, date_item)

            # Автор документа (работник)
            author_name = doc.author.full_name if doc.author else "—"
            self.encounters_table.setItem(row, 1, QTableWidgetItem(author_name))

            # Результат встречи (из Encounter)
            result_display = "—"
            if encounter and encounter.meeting_result:
                result_display = encounter.meeting_result_display
            self.encounters_table.setItem(row, 2, QTableWidgetItem(result_display))

            # Краткое содержание как причина
            self.encounters_table.setItem(row, 3, QTableWidgetItem(doc.summary or "—"))

            group_name = "—"
            if encounter and encounter.group:
                group_name = encounter.group.name
            self.encounters_table.setItem(row, 4, QTableWidgetItem(group_name))

            # Статус (из Encounter или по умолчанию завершён)
            status_display = "Завершен"
            if encounter and encounter.status:
                status_display = encounter.status_display
            status_item = QTableWidgetItem(status_display)
            status_item.setForeground(self._get_encounter_status_color(status))
            self.encounters_table.setItem(row, 5, status_item)

            # Информация от категории АА (кратко)
            patient_info_short = "—"
            if encounter and encounter.patient_info:
                patient_info_short = encounter.patient_info[:50] + (
                    "..." if len(encounter.patient_info) > 50 else ""
                )
            self.encounters_table.setItem(row, 6, QTableWidgetItem(patient_info_short))

            # Номер документа
            doc_number_str = str(doc.doc_number) if doc.doc_number else f"#{doc.id}"
            self.encounters_table.setItem(row, 7, QTableWidgetItem(doc_number_str))

            # Заметки (пустая колонка)
            self.encounters_table.setItem(row, 8, QTableWidgetItem("—"))

    def _get_encounter_document_by_row(self, row: int):
        from models.db_models import DOCUMENT_TYPE_MEETING, Document

        doc_id_item = self.encounters_table.item(row, 0)
        doc_id = doc_id_item.data(Qt.ItemDataRole.UserRole) if doc_id_item else None
        if not doc_id:
            return None

        document = Document.get_by_id(doc_id)
        if not document or document.doc_type != DOCUMENT_TYPE_MEETING:
            return None
        return document

    def _encounter_from_document_for_export(self, document):
        from models.db_models import Encounter

        encounter = document.encounter
        if encounter:
            return encounter

        return Encounter(
            patient_id=self.patient.id,
            doctor_id=document.author_id or self.user.id,
            started_at=document.doc_date,
            reason=document.summary or "",
            status=Encounter.STATUS_FINISHED,
            document_id=document.id,
        )

    def _export_selected_encounter_word(self):
        selected = self.encounters_table.selectedItems()
        if not selected:
            QMessageBox.warning(self, "Экспорт Word", "Выберите встречу в таблице")
            return

        document = self._get_encounter_document_by_row(selected[0].row())
        if not document:
            QMessageBox.warning(self, "Экспорт Word", "Не удалось найти встречу")
            return

        encounter = self._encounter_from_document_for_export(document)
        from utils.office_export import (
            build_encounter_docx_filename,
            export_encounter_to_docx,
        )

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить встречу в Word",
            build_encounter_docx_filename(self.patient, encounter),
            "Word (*.docx)",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if not file_path:
            return
        file_path = self._ensure_file_suffix(file_path, ".docx")
        if not self._confirm_file_overwrite(file_path, "Экспорт Word"):
            return

        try:
            export_encounter_to_docx(self.patient, encounter, file_path)
        except RuntimeError as exc:
            QMessageBox.warning(self, "Экспорт Word", str(exc))
            return
        except PermissionError:
            QMessageBox.warning(
                self,
                "Экспорт Word",
                "Не удалось заменить файл. Закройте его в Word и попробуйте снова.",
            )
            return
        except Exception as exc:
            QMessageBox.critical(self, "Экспорт Word", f"Не удалось создать файл:\n{exc}")
            return

        QMessageBox.information(self, "Экспорт Word", "Встреча сохранена в Word")

    def _export_encounters_excel(self):
        from utils.office_export import (
            build_patient_encounters_xlsx_filename,
            collect_patient_encounter_rows,
            export_patient_encounters_to_xlsx,
        )

        if not collect_patient_encounter_rows(self.patient):
            QMessageBox.information(self, "Экспорт Excel", "У категории АА нет встреч")
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить встречи в Excel",
            build_patient_encounters_xlsx_filename(self.patient),
            "Excel (*.xlsx)",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if not file_path:
            return
        file_path = self._ensure_file_suffix(file_path, ".xlsx")
        if not self._confirm_file_overwrite(file_path, "Экспорт Excel"):
            return

        try:
            export_patient_encounters_to_xlsx(self.patient, file_path)
        except RuntimeError as exc:
            QMessageBox.warning(self, "Экспорт Excel", str(exc))
            return
        except Exception as exc:
            QMessageBox.critical(
                self, "Экспорт Excel", f"Не удалось создать файл:\n{exc}"
            )
            return

        QMessageBox.information(self, "Экспорт Excel", "Встречи сохранены в Excel")

    def _ensure_file_suffix(self, file_path: str, suffix: str) -> str:
        return file_path if file_path.lower().endswith(suffix) else f"{file_path}{suffix}"

    def _confirm_file_overwrite(self, file_path: str, title: str) -> bool:
        path = Path(file_path)
        if not path.exists():
            return True

        reply = QMessageBox.question(
            self,
            title,
            f"Файл уже существует:\n{path}\n\nЗаменить его?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return reply == QMessageBox.StandardButton.Yes

    def _create_plan_tab(self) -> QWidget:
        """Вкладка плана лечения"""
        colors = get_colors()

        widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        plan_actions_layout = QHBoxLayout()

        # Кнопка добавления плана
        if self.user.role in (User.ROLE_ADMIN, User.ROLE_LEAD, User.ROLE_DOCTOR):
            add_btn = QPushButton("Создать план работы")
            add_btn.setFixedHeight(36)
            add_btn.clicked.connect(self._add_plan_item)
            plan_actions_layout.addWidget(add_btn)

        word_btn = QPushButton("WORD")
        word_btn.setObjectName("actionButton")
        word_btn.setFixedHeight(36)
        word_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        word_btn.clicked.connect(self._export_selected_plan_word)
        plan_actions_layout.addWidget(word_btn)
        plan_actions_layout.addStretch()
        layout.addLayout(plan_actions_layout)

        # Таблица планов (документов)
        plans_label = QLabel("Планы работы:")
        plans_label.setStyleSheet(
            f"font-weight: bold; font-size: {FONTS['size_normal']}pt;"
        )
        layout.addWidget(plans_label)

        self.plans_table = QTableWidget()
        self.plans_table.setColumnCount(5)
        self.plans_table.setHorizontalHeaderLabels(
            ["№", "№ плана", "Дата", "Описание", "Пунктов"]
        )

        header = self.plans_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)

        self.plans_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.plans_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.plans_table.verticalHeader().setVisible(False)
        self.plans_table.setShowGrid(False)
        self.plans_table.setMinimumHeight(120)
        self.plans_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.plans_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.plans_table.setMaximumHeight(200)
        self.plans_table.selectionModel().selectionChanged.connect(
            self._on_plan_selected
        )
        self.plans_table.doubleClicked.connect(self._open_plan_work_from_double_click)

        layout.addWidget(self.plans_table)

        # Таблица пунктов выбранного плана
        items_label = QLabel("Пункты плана:")
        items_label.setStyleSheet(
            f"font-weight: bold; font-size: {FONTS['size_normal']}pt;"
        )
        layout.addWidget(items_label)

        self.plan_table = QTableWidget()
        self.plan_table.setColumnCount(4)
        self.plan_table.setHorizontalHeaderLabels(
            ["✓", "Мероприятие", "Срок исполнения", "Статус"]
        )

        header = self.plan_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)

        self.plan_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.plan_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.plan_table.verticalHeader().setVisible(False)
        self.plan_table.setShowGrid(False)
        self.plan_table.setMinimumHeight(160)
        self.plan_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.plan_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        layout.addWidget(self.plan_table, 1)

        # Кнопки действий
        buttons_layout = QHBoxLayout()
        buttons_layout.setContentsMargins(0, 8, 0, 0)

        if self.user.role in (User.ROLE_ADMIN, User.ROLE_LEAD, User.ROLE_DOCTOR):
            edit_plan_btn = QPushButton("Редактировать пункты")
            edit_plan_btn.setFixedHeight(36)
            edit_plan_btn.clicked.connect(self._edit_plan)
            buttons_layout.addWidget(edit_plan_btn)

        toggle_btn = QPushButton("Переключить статус пункта")
        toggle_btn.setObjectName("secondaryBtn")
        toggle_btn.setFixedHeight(36)
        toggle_btn.clicked.connect(self._toggle_plan_item)
        buttons_layout.addWidget(toggle_btn)

        if self.user.role in (User.ROLE_ADMIN, User.ROLE_LEAD, User.ROLE_DOCTOR):
            delete_btn = QPushButton("Удалить пункт")
            delete_btn.setObjectName("dangerBtn")
            delete_btn.setFixedHeight(36)
            delete_btn.clicked.connect(self._delete_plan_item)
            buttons_layout.addWidget(delete_btn)

        buttons_layout.addStretch()
        layout.addLayout(buttons_layout)

        self._load_plans()
        self._load_plan_items()

        widget.setLayout(layout)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setWidget(widget)
        return scroll

    def _open_plan_work_from_double_click(self, index):
        """Открытие окна работы с планом по двойному клику"""
        row = index.row()
        doc_id_item = self.plans_table.item(row, 0)
        if not doc_id_item:
            return

        doc_id = doc_id_item.data(Qt.ItemDataRole.UserRole)
        if not doc_id:
            return

        doc = Document.get_by_id(doc_id)
        if not doc:
            return

        from ui.plan_work_items_form import PlanWorkItemsFormDialog

        dialog = PlanWorkItemsFormDialog(self.user, self.patient, doc)
        if dialog.exec():
            self._load_plans()
            # Восстанавливаем выделение и обновляем пункты
            for r in range(self.plans_table.rowCount()):
                item = self.plans_table.item(r, 0)
                if item and item.data(Qt.ItemDataRole.UserRole) == doc.id:
                    self.plans_table.selectRow(r)
                    self._refresh_plan_items()
                    break
            self._load_documents()

    def _on_plan_selected(self, selected, deselected):
        """При выборе плана загружаем его пункты и запоминаем id"""
        selected_indexes = self.plans_table.selectionModel().selectedRows()
        if selected_indexes:
            row = selected_indexes[0].row()
            doc_id_item = self.plans_table.item(row, 0)
            if doc_id_item:
                self._selected_plan_id = doc_id_item.data(Qt.ItemDataRole.UserRole)
            self._load_plan_items_for_row(row)
        else:
            self._selected_plan_id = None

    def _load_plans(self):
        """Загрузка документов-планов"""
        saved_plan_id = self._get_selected_plan_id()
        self.plans_table.setRowCount(0)
        self._selected_plan_id = None

        plans = Document.get_by_patient(self.patient.id)
        plan_docs = [d for d in plans if d.doc_type == DOCUMENT_TYPE_PLAN]

        for doc in plan_docs:
            row = self.plans_table.rowCount()
            self.plans_table.insertRow(row)

            # Сохраняем id документа в скрытой роли
            id_item = QTableWidgetItem(str(doc.id))
            id_item.setData(Qt.ItemDataRole.UserRole, doc.id)
            id_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.plans_table.setItem(row, 0, id_item)

            doc_number = str(doc.doc_number) if doc.doc_number else "—"
            self.plans_table.setItem(row, 1, QTableWidgetItem(doc_number))

            date_str = doc.doc_date.strftime("%d.%m.%Y") if doc.doc_date else "—"
            self.plans_table.setItem(row, 2, QTableWidgetItem(date_str))

            summary = doc.summary or "—"
            self.plans_table.setItem(row, 3, QTableWidgetItem(summary))

            items_count = len(TreatmentPlanItem.get_by_plan(doc.id))
            self.plans_table.setItem(row, 4, QTableWidgetItem(str(items_count)))

        # Восстанавливаем выделение
        if saved_plan_id:
            for r in range(self.plans_table.rowCount()):
                item = self.plans_table.item(r, 0)
                if item and item.data(Qt.ItemDataRole.UserRole) == saved_plan_id:
                    self.plans_table.selectRow(r)
                    self._selected_plan_id = saved_plan_id
                    break

    def _load_plan_items_for_row(self, plan_row):
        """Загрузка пунктов плана для выбранной строки плана"""
        if plan_row < 0 or plan_row >= self.plans_table.rowCount():
            self.plan_table.setRowCount(0)
            return

        doc_id_item = self.plans_table.item(plan_row, 0)
        if not doc_id_item:
            self.plan_table.setRowCount(0)
            return

        doc_id = doc_id_item.data(Qt.ItemDataRole.UserRole)
        if not doc_id:
            self.plan_table.setRowCount(0)
            return

        self.plan_table.setRowCount(0)
        plan_items = TreatmentPlanItem.get_by_plan(doc_id)

        for item in plan_items:
            row = self.plan_table.rowCount()
            self.plan_table.insertRow(row)

            check_item = QTableWidgetItem("✓" if item.is_completed else "")
            check_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.plan_table.setItem(row, 0, check_item)

            self.plan_table.setItem(row, 1, QTableWidgetItem(item.event))

            due_date = item.due_date.strftime("%d.%m.%Y") if item.due_date else "—"
            self.plan_table.setItem(row, 2, QTableWidgetItem(due_date))

            status = "Выполнено" if item.is_completed else "В ожидании"
            status_item = QTableWidgetItem(status)
            status_item.setForeground(
                Qt.GlobalColor.darkGreen
                if item.is_completed
                else self._get_status_color(False)
            )
            self.plan_table.setItem(row, 3, status_item)

    def _load_plan_items(self):
        """Загрузка пунктов плана из всех документов-планов"""
        self.plan_table.setRowCount(0)

        # Загружаем все документы-планы категории АА
        plans = Document.get_by_patient(self.patient.id)
        plan_docs = [d for d in plans if d.doc_type == DOCUMENT_TYPE_PLAN]

        # Загружаем все пункты из всех планов
        all_items = []
        for plan_doc in plan_docs:
            items = TreatmentPlanItem.get_by_plan(plan_doc.id)
            all_items.extend(items)

        # Сортируем по order_num и дате создания
        all_items.sort(key=lambda x: (x.order_num, x.created_at or datetime.min))

        for item in all_items:
            row = self.plan_table.rowCount()
            self.plan_table.insertRow(row)

            # Чекбокс
            check_item = QTableWidgetItem("✓" if item.is_completed else "")
            check_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.plan_table.setItem(row, 0, check_item)

            # Мероприятие
            self.plan_table.setItem(row, 1, QTableWidgetItem(item.event))

            # Срок
            due_date = item.due_date.strftime("%d.%m.%Y") if item.due_date else "—"
            self.plan_table.setItem(row, 2, QTableWidgetItem(due_date))

            # Статус
            status = "Выполнено" if item.is_completed else "В ожидании"
            status_item = QTableWidgetItem(status)
            status_item.setForeground(
                Qt.GlobalColor.darkGreen
                if item.is_completed
                else self._get_status_color(False)
            )
            self.plan_table.setItem(row, 3, status_item)

    def _create_documents_tab(self) -> QWidget:
        """Вкладка документов"""
        colors = get_colors()

        widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        # Кнопка добавления документа
        if self.user.role in (
            User.ROLE_ADMIN,
            User.ROLE_LEAD,
            User.ROLE_REGISTRAR,
            User.ROLE_DOCTOR,
        ):
            add_btn = QPushButton("Добавить документ")
            add_btn.setFixedHeight(36)
            add_btn.clicked.connect(self._add_document)
            layout.addWidget(add_btn)

        # Таблица документов
        self.documents_table = QTableWidget()
        self.documents_table.setColumnCount(7)
        self.documents_table.setHorizontalHeaderLabels(
            [
                "№",
                "№ док.",
                "Гриф",
                "Дата",
                "Вид документа",
                "Краткое содержание",
                "Куда приобщён",
            ]
        )

        header = self.documents_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)

        self.documents_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.documents_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.documents_table.verticalHeader().setVisible(False)
        self.documents_table.setShowGrid(False)
        self.documents_table.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        self.documents_table.customContextMenuRequested.connect(
            self._show_document_context_menu
        )
        self.documents_table.doubleClicked.connect(self._open_document)

        layout.addWidget(self.documents_table, 1)

        # Кнопки действий
        buttons_layout = QHBoxLayout()
        buttons_layout.setContentsMargins(0, 8, 0, 0)

        if self.user.role in (
            User.ROLE_ADMIN,
            User.ROLE_LEAD,
            User.ROLE_REGISTRAR,
            User.ROLE_DOCTOR,
        ):
            edit_btn = QPushButton("Редактировать")
            edit_btn.setObjectName("secondaryBtn")
            edit_btn.setFixedHeight(36)
            edit_btn.clicked.connect(self._edit_document)
            buttons_layout.addWidget(edit_btn)

        if self.user.role in (User.ROLE_ADMIN, User.ROLE_LEAD, User.ROLE_REGISTRAR):
            delete_btn = QPushButton("Удалить")
            delete_btn.setObjectName("dangerBtn")
            delete_btn.setFixedHeight(36)
            delete_btn.clicked.connect(self._delete_document)
            buttons_layout.addWidget(delete_btn)

        buttons_layout.addStretch()
        layout.addLayout(buttons_layout)

        self._load_documents()

        widget.setLayout(layout)
        return widget

    def _load_documents(self):
        """Загрузка документов"""
        try:
            self.documents_table.setRowCount(0)
            documents = Document.get_by_patient(self.patient.id)

            for doc in documents:
                row = self.documents_table.rowCount()
                self.documents_table.insertRow(row)

                # Номер по порядку
                row_number_item = QTableWidgetItem(str(row + 1))
                row_number_item.setData(Qt.ItemDataRole.UserRole, doc.id)
                self.documents_table.setItem(row, 0, row_number_item)

                # Номер документа
                doc_number_str = str(doc.doc_number) if doc.doc_number else "—"
                self.documents_table.setItem(row, 1, QTableWidgetItem(doc_number_str))

                # Гриф секретности
                class_item = QTableWidgetItem(doc.classification_display)
                self.documents_table.setItem(row, 2, class_item)

                # Дата
                date_str = doc.doc_date.strftime("%d.%m.%Y") if doc.doc_date else "—"
                self.documents_table.setItem(row, 3, QTableWidgetItem(date_str))

                # Вид документа
                if doc.doc_type == DOCUMENT_TYPE_PLAN:
                    # Для плана показываем количество пунктов
                    items_count = len(TreatmentPlanItem.get_by_plan(doc.id))
                    doc_type_display = f"План работы ({items_count} п.)"
                else:
                    doc_type_display = doc.doc_type or "—"
                self.documents_table.setItem(row, 4, QTableWidgetItem(doc_type_display))

                # Краткое содержание
                self.documents_table.setItem(
                    row, 5, QTableWidgetItem(doc.summary or "—")
                )

                # Куда приобщён
                self.documents_table.setItem(
                    row, 6, QTableWidgetItem(doc.location or "—")
                )
        except Exception as e:
            import traceback

            print(f"Ошибка при загрузке документов: {e}\n{traceback.format_exc()}")
            QMessageBox.warning(
                self, "Ошибка", f"Не удалось загрузить документы: {str(e)}"
            )

    def _add_document(self):
        """Добавление документа"""
        from ui.document_form import DocumentFormDialog

        dialog = DocumentFormDialog(self.user, self.patient, None)
        if dialog.exec():
            self._refresh_document_views()
            self._log_interaction("document_add", "Добавлен документ")

    def _refresh_document_views(self):
        """Обновить связанные списки, не закрывая карточку категории АА."""
        self._load_documents()
        self._load_encounters()
        self._load_plans()

    def _on_detail_tab_changed(self, index: int):
        """Обновить содержимое вкладки при возвращении к ней."""
        if index == 1:
            self._load_encounters()
        elif index == 2:
            self._load_plans()
            self._refresh_plan_items()
        elif index == 3:
            self._load_documents()
        elif index == 4:
            self._load_log()

    def _edit_document(self):
        """Редактирование документа"""
        selected = self.documents_table.selectedItems()
        if not selected:
            QMessageBox.warning(
                self, "Предупреждение", "Выберите документ для редактирования"
            )
            return

        row = selected[0].row()
        self._edit_document_at_row(row)

    def _open_document(self, index):
        """Открытие документа"""
        selected = self.documents_table.selectedItems()
        if not selected:
            return

        row = selected[0].row()
        self._open_document_at_row(row)

    def _delete_document(self):
        """Удаление документа"""
        selected = self.documents_table.selectedItems()
        if not selected:
            QMessageBox.warning(self, "Предупреждение", "Выберите документ")
            return

        row = selected[0].row()
        self._delete_document_at_row(row)

    def _show_document_context_menu(self, position):
        """Показать контекстное меню для документов"""
        row = self.documents_table.rowAt(position.y())
        if row is None:
            return

        # Определяем тип документа
        doc = self._get_document_by_row(row)
        if not doc:
            return

        menu = QMenu(self)

        # Действия для просмотра
        view_action = menu.addAction("Просмотр")
        view_action.triggered.connect(lambda: self._open_document_at_row(row))

        # Действия для редактирования (только для авторизованных ролей)
        if self.user.role in (
            User.ROLE_ADMIN,
            User.ROLE_LEAD,
            User.ROLE_REGISTRAR,
            User.ROLE_DOCTOR,
        ):
            edit_action = menu.addAction("Редактировать")
            edit_action.triggered.connect(lambda: self._edit_document_at_row(row))

        if self.user.role in (User.ROLE_ADMIN, User.ROLE_LEAD, User.ROLE_REGISTRAR):
            menu.addSeparator()

            delete_action = menu.addAction("Удалить")
            delete_action.triggered.connect(lambda: self._delete_document_at_row(row))

        menu.exec(self.documents_table.viewport().mapToGlobal(position))

    def _open_document_at_row(self, row):
        """Открыть документ по строке"""
        doc = self._get_document_by_row(row)
        if not doc:
            return

        # Для плана работы — переключаемся на вкладку "План" и выбираем план
        if doc.doc_type == DOCUMENT_TYPE_PLAN:
            self.tabs.setCurrentIndex(self.plan_tab_index)
            # Находим строку плана в таблице
            for r in range(self.plans_table.rowCount()):
                item = self.plans_table.item(r, 0)
                if item and item.data(Qt.ItemDataRole.UserRole) == doc.id:
                    self.plans_table.selectRow(r)
                    break
            return

        # Диалог просмотра документа
        from PyQt6.QtWidgets import (
            QDialog,
            QVBoxLayout,
            QHBoxLayout,
            QLabel,
            QFrame,
            QPushButton,
            QFormLayout,
            QScrollArea,
        )

        dialog = QDialog(self)
        doc_title_number = doc.doc_number or f"ID {doc.id}"
        dialog.setWindowTitle(f"Документ №{doc_title_number}")
        dialog.resize(700, 520)
        dialog.setMinimumSize(600, 420)

        colors = get_colors()
        layout = QVBoxLayout(dialog)
        layout.setSpacing(16)
        layout.setContentsMargins(20, 20, 20, 20)

        # Заголовок
        title = QLabel(f"Документ №{doc_title_number}")
        title.setStyleSheet(f"font-size: {FONTS['size_title']}pt; font-weight: bold;")
        title.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        layout.addWidget(title)

        # Информация о документе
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
            (doc.patient.personal_number if doc.patient else "")
            or doc.patient_personal_number
            or "—"
        )

        fields = [
            ("Номер документа:", str(doc.doc_number) if doc.doc_number else "—"),
            ("Гриф секретности:", doc.classification_display),
            ("Дата:", doc.doc_date.strftime("%d.%m.%Y") if doc.doc_date else "—"),
            ("Автор:", doc.author.full_name if doc.author else "—"),
            ("Вид документа:", doc.doc_type or "—"),
            ("Краткое содержание:", doc.summary or "—"),
            ("Куда приобщён:", doc.location or "—"),
            ("Личный номер категории АА:", current_patient_number),
        ]

        for label, value in fields:
            lbl = QLabel(label)
            lbl.setStyleSheet(
                f"font-weight: bold; color: {colors['text']}; background-color: transparent; padding: 2px 0;"
            )
            lbl.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
            lbl.setContentsMargins(0, 0, 0, 0)
            val = QLabel(value)
            val.setStyleSheet(
                f"color: {colors['text']}; background-color: transparent; padding: 2px 0;"
            )
            val.setWordWrap(True)
            val.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            val.setContentsMargins(0, 0, 0, 0)
            val.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            info_layout.addRow(lbl, val)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent; border: none;")
        scroll.setWidget(info_frame)
        layout.addWidget(scroll, 1)

        # Кнопки
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        close_btn = QPushButton("Закрыть")
        close_btn.setObjectName("secondaryBtn")
        close_btn.setFixedHeight(40)
        close_btn.clicked.connect(dialog.accept)
        button_layout.addWidget(close_btn)

        layout.addLayout(button_layout, 0)
        dialog.setStyleSheet(
            f"""
            background-color: {colors['bg']};
            color: {colors['text']};
            QLabel {{
                color: {colors['text']};
                background-color: transparent;
            }}
            """
        )
        dialog.exec()

    def _edit_document_at_row(self, row):
        """Редактировать документ по строке"""
        doc = self._get_document_by_row(row)
        if not doc:
            return

        self._open_document_edit_dialog(doc)

    def _get_document_by_row(self, row):
        """Получение документа из таблицы по сохранённому id строки."""
        if row < 0:
            return None

        id_item = self.documents_table.item(row, 0)
        doc_id = id_item.data(Qt.ItemDataRole.UserRole) if id_item else None
        if not doc_id:
            documents = Document.get_by_patient(self.patient.id)
            if row >= len(documents):
                return None
            return documents[row]

        return Document.get_by_id(doc_id)

    def _open_document_edit_dialog(self, doc):
        """Единая точка редактирования документов категории АА."""

        from ui.document_form import DocumentFormDialog

        dialog = DocumentFormDialog(self.user, self.patient, doc)

        if dialog.exec():
            self._refresh_document_views()
            if doc.doc_type == DOCUMENT_TYPE_PLAN:
                selected = self.plans_table.selectionModel().selectedRows()
                if selected:
                    self._load_plan_items_for_row(selected[0].row())
            self._log_interaction("document_edit", f"Изменён документ №{doc.id}")

    def _delete_document_at_row(self, row):
        """Удалить документ по строке"""
        reply = QMessageBox.question(
            self,
            "Подтверждение",
            "Удалить выбранный документ?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            doc = self._get_document_by_row(row)
            if not doc:
                return

            # Если это план, сначала удаляем его пункты
            if doc.doc_type == DOCUMENT_TYPE_PLAN:
                items = TreatmentPlanItem.get_by_plan(doc.id)
                for item in items:
                    item.delete()
            doc.delete()
            self._refresh_document_views()
            self._log_interaction("document_delete", f"Удалён документ №{doc.id}")

    def _create_log_tab(self) -> QWidget:
        """Вкладка журнала взаимодействий"""
        colors = get_colors()

        widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        # Таблица лога
        self.log_table = QTableWidget()
        self.log_table.setColumnCount(4)
        self.log_table.setHorizontalHeaderLabels(
            ["Дата", "Действие", "Пользователь", "Описание"]
        )

        header = self.log_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

        self.log_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.log_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.log_table.verticalHeader().setVisible(False)
        self.log_table.setShowGrid(False)

        layout.addWidget(self.log_table, 1)

        self._load_log()

        widget.setLayout(layout)
        return widget

    def _load_log(self):
        """Загрузка журнала"""
        self.log_table.setRowCount(0)
        interactions = PatientInteraction.get_by_patient(self.patient.id)

        for interaction in interactions:
            row = self.log_table.rowCount()
            self.log_table.insertRow(row)

            date_str = interaction.created_at.strftime("%d.%m.%Y %H:%M")
            self.log_table.setItem(row, 0, QTableWidgetItem(date_str))

            self.log_table.setItem(row, 1, QTableWidgetItem(interaction.action_display))

            user_name = interaction.user.full_name if interaction.user else "—"
            self.log_table.setItem(row, 2, QTableWidgetItem(user_name))

            self.log_table.setItem(
                row, 3, QTableWidgetItem(interaction.description or "—")
            )

    def _add_encounter(self):
        """Добавление встречи (через создание документа типа "Встреча" + создание записи Encounter)"""
        from ui.document_form import DocumentFormDialog
        from models.db_models import DOCUMENT_TYPE_MEETING, Encounter

        dialog = DocumentFormDialog(self.user, self.patient, None)
        if dialog.exec():
            self._refresh_document_views()
            doc = dialog.document
            if doc and doc.doc_type == DOCUMENT_TYPE_MEETING:
                # DocumentFormDialog атомарно создаёт и связывает встречу.
                encounter = (
                    Encounter.get_by_id(doc.encounter_id) if doc.encounter_id else None
                )
                if not encounter:
                    QMessageBox.critical(
                        self,
                        "Ошибка встречи",
                        "Документ сохранён без связанной встречи. Обновите список и "
                        "повторите создание встречи.",
                    )
                    return

                self._log_interaction("visit_created", "Создана новая встреча")

    def _open_encounter_view(self, index):
        """Открыть полноэкранный просмотр данных встречи по двойному клику."""
        row = index.row() if index is not None and index.isValid() else -1
        if row < 0:
            selected = self.encounters_table.selectedItems()
            if not selected:
                QMessageBox.warning(self, "Предупреждение", "Выберите встречу")
                return
            row = selected[0].row()

        document = self._get_encounter_document_by_row(row)
        if not document:
            QMessageBox.warning(self, "Предупреждение", "Не удалось найти встречу")
            return

        encounter = self._encounter_from_document_for_export(document)
        dialog = EncounterViewDialog(
            self.user, self.patient, document, encounter, self,
            on_changed=self._refresh_document_views,
        )
        dialog.exec()
    def _edit_encounter(self, index):
        """Редактирование встречи (двойной клик) - открывает расширенную форму встречи"""
        selected = self.encounters_table.selectedItems()
        if not selected:
            QMessageBox.warning(self, "Предупреждение", "Выберите встречу")
            return

        row = selected[0].row()

        from models.db_models import Document, DOCUMENT_TYPE_MEETING, Encounter

        doc_id_item = self.encounters_table.item(row, 0)
        doc_id = doc_id_item.data(Qt.ItemDataRole.UserRole) if doc_id_item else None
        if not doc_id:
            return

        doc = Document.get_by_id(doc_id)
        if not doc or doc.doc_type != DOCUMENT_TYPE_MEETING:
            return

        # Получаем или создаём запись Encounter
        encounter = doc.encounter

        if not encounter:
            # Создаём запись Encounter, если её нет
            encounter = Encounter()
            encounter.patient_id = self.patient.id
            encounter.doctor_id = (
                self.user.id
                if self.user.role == User.ROLE_DOCTOR
                else doc.author_id or self.user.id
            )
            encounter.started_at = doc.doc_date
            encounter.reason = doc.summary or ""
            encounter.status = Encounter.STATUS_FINISHED
            encounter.document_id = doc.id
            encounter.save()

            # Связываем документ с встречей
            doc.encounter_id = encounter.id
            doc.save()

        # Открываем расширенную форму редактирования встречи
        from ui.encounter_edit_form import EncounterEditDialog

        dialog = EncounterEditDialog(self.user, self.patient, encounter)
        if dialog.exec():
            self._load_encounters()
            self._load_documents()
            self._log_interaction(
                "visit_edit", f"Отредактирована встреча (док. №{doc.id})"
            )

    def _add_plan_item(self):
        """Создание плана работы (документ + пункты)"""
        from ui.document_form import DocumentFormDialog

        dialog = DocumentFormDialog(self.user, self.patient, None)
        if dialog.exec():
            doc = dialog.document
            if doc and doc.doc_type == DOCUMENT_TYPE_PLAN:
                self._load_plans()
                self._load_documents()
                # Переключаемся на вкладку "План" и выбираем новый план
                self.tabs.setCurrentIndex(self.plan_tab_index)
                for r in range(self.plans_table.rowCount()):
                    item = self.plans_table.item(r, 0)
                    if item and item.data(Qt.ItemDataRole.UserRole) == doc.id:
                        self.plans_table.selectRow(r)
                        break
                self._log_interaction("plan_item_add", "Создан план работы")

    def _edit_plan(self):
        """Переключение на вкладку плана лечения для редактирования пунктов"""
        plan_id = self._get_selected_plan_id()
        if not plan_id:
            QMessageBox.information(
                self,
                "Информация",
                "Выберите план работы для редактирования",
            )
            return

        doc = Document.get_by_id(plan_id)
        if not doc or doc.doc_type != DOCUMENT_TYPE_PLAN:
            QMessageBox.warning(self, "Ошибка", "Не удалось найти план")
            return

        # Переключаемся на вкладку "План"
        self.tabs.setCurrentIndex(self.plan_tab_index)

    def _export_selected_plan_word(self):
        plan_id = self._get_selected_plan_id()
        if not plan_id:
            QMessageBox.warning(self, "Экспорт Word", "Выберите план работы")
            return

        plan_document = Document.get_by_id(plan_id)
        if not plan_document or plan_document.doc_type != DOCUMENT_TYPE_PLAN:
            QMessageBox.warning(self, "Экспорт Word", "Не удалось найти план работы")
            return

        from utils.office_export import (
            build_plan_docx_filename,
            export_plan_to_docx,
        )

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить план в Word",
            build_plan_docx_filename(self.patient, plan_document),
            "Word (*.docx)",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if not file_path:
            return

        file_path = self._ensure_file_suffix(file_path, ".docx")
        if not self._confirm_file_overwrite(file_path, "Экспорт Word"):
            return

        try:
            export_plan_to_docx(self.patient, plan_document, file_path)
        except RuntimeError as exc:
            QMessageBox.warning(self, "Экспорт Word", str(exc))
            return
        except PermissionError:
            QMessageBox.warning(
                self,
                "Экспорт Word",
                "Не удалось заменить файл. Закройте его в Word и попробуйте снова.",
            )
            return
        except Exception as exc:
            QMessageBox.critical(self, "Экспорт Word", f"Не удалось создать файл:\n{exc}")
            return

        QMessageBox.information(self, "Экспорт Word", "План сохранен в Word")

    def _get_all_plan_items(self):
        """Получение всех пунктов плана из всех документов-планов"""
        plans = Document.get_by_patient(self.patient.id)
        plan_docs = [d for d in plans if d.doc_type == DOCUMENT_TYPE_PLAN]

        all_items = []
        for plan_doc in plan_docs:
            items = TreatmentPlanItem.get_by_plan(plan_doc.id)
            all_items.extend(items)

        all_items.sort(key=lambda x: (x.order_num, x.created_at or datetime.min))
        return all_items

    def _get_selected_plan_id(self):
        """Получение id выбранного плана"""
        return getattr(self, "_selected_plan_id", None)

    def _refresh_plan_items(self):
        """Обновление пунктов выбранного плана без сброса выделения"""
        plan_id = self._get_selected_plan_id()
        if not plan_id:
            self.plan_table.setRowCount(0)
            return

        self.plan_table.setRowCount(0)
        plan_items = TreatmentPlanItem.get_by_plan(plan_id)

        for item in plan_items:
            row = self.plan_table.rowCount()
            self.plan_table.insertRow(row)

            check_item = QTableWidgetItem("✓" if item.is_completed else "")
            check_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.plan_table.setItem(row, 0, check_item)

            self.plan_table.setItem(row, 1, QTableWidgetItem(item.event))

            due_date = item.due_date.strftime("%d.%m.%Y") if item.due_date else "—"
            self.plan_table.setItem(row, 2, QTableWidgetItem(due_date))

            status = "Выполнено" if item.is_completed else "В ожидании"
            status_item = QTableWidgetItem(status)
            status_item.setForeground(
                Qt.GlobalColor.darkGreen
                if item.is_completed
                else self._get_status_color(False)
            )
            self.plan_table.setItem(row, 3, status_item)

    def _toggle_plan_item(self):
        """Переключение статуса пункта плана"""
        selected = self.plan_table.selectedItems()
        if not selected:
            QMessageBox.warning(self, "Предупреждение", "Выберите пункт плана")
            return

        plan_id = self._get_selected_plan_id()
        if not plan_id:
            QMessageBox.warning(self, "Предупреждение", "Выберите план работы")
            return

        row = selected[0].row()
        plan_items = TreatmentPlanItem.get_by_plan(plan_id)
        if row < len(plan_items):
            item = plan_items[row]
            item.toggle()
            self._refresh_plan_items()
            self._load_plans()  # Обновляем счётчик пунктов
            self._log_interaction(
                "plan_item_toggle",
                f"{'Выполнен' if item.is_completed else 'Отменён'} пункт: {item.event}",
            )

    def _delete_plan_item(self):
        """Удаление пункта плана"""
        selected = self.plan_table.selectedItems()
        if not selected:
            QMessageBox.warning(self, "Предупреждение", "Выберите пункт плана")
            return

        plan_id = self._get_selected_plan_id()
        if not plan_id:
            QMessageBox.warning(self, "Предупреждение", "Выберите план работы")
            return

        reply = QMessageBox.question(
            self,
            "Подтверждение",
            "Удалить выбранный пункт плана?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            row = selected[0].row()
            plan_items = TreatmentPlanItem.get_by_plan(plan_id)
            if row < len(plan_items):
                item = plan_items[row]
                item.delete()
                self._refresh_plan_items()
                self._load_plans()  # Обновляем счётчик пунктов
                self._load_documents()
                self._log_interaction("plan_item_delete", f"Удалён пункт: {item.event}")

    def _edit_patient(self):
        """Редактирование категории АА"""
        from ui.patient_form import PatientFormDialog

        dialog = PatientFormDialog(self.user, self.patient)
        if dialog.exec():
            self.patient = Patient.get_by_id(self.patient.id)
            self.accept()

    def _delete_patient(self):
        """Мягко удаляет категорию АА, сохраняя историю связанных данных."""
        reply = QMessageBox.question(
            self,
            "Удаление категории АА",
            f"Удалить категорию АА «{self.patient.full_name}»?\n\n"
            "Записи встреч, документов и графика сохранятся в истории.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.patient.delete()
        self.accept()

    def _log_interaction(self, action: str, description: str):
        """Логирование взаимодействия"""
        interaction = PatientInteraction(
            patient_id=self.patient.id,
            user_id=self.user.id,
            action=action,
            description=description,
        )
        interaction.save()
