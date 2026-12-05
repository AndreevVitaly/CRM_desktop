"""
Страница дашборда
"""

from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QFrame,
    QGridLayout,
    QScrollArea,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
)
from PyQt6.QtCore import Qt, QEvent, QDate
from PyQt6.QtGui import QFont, QEnterEvent
from datetime import datetime, timedelta

from models.db_models import (
    User,
    Patient,
    Encounter,
    Event,
    Facility,
    Document,
    DOCUMENT_TYPE_PLAN,
    TreatmentPlanItem,
    PatientMeetingSchedule,
)
from ui.styles import get_colors, FONTS, RADIUS
from ui.calendar_style import PulsarDateEdit, configure_date_edit


class KPICard(QFrame):
    """KPI карточка с обработкой наведения"""

    def __init__(self, title: str, value: str, subtitle: str = ""):
        super().__init__()
        self._title = title
        self._value = value
        self._subtitle = subtitle
        self._is_hovered = False
        self._init_ui()

    def _init_ui(self):
        """Инициализация интерфейса"""
        self.setObjectName("kpiCard")
        self.setFixedHeight(140)
        self.setStyleSheet(self._get_stylesheet())

        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        # Заголовок
        self.title_label = QLabel(self._title)
        self.title_label.setObjectName("kpiCardTitle")
        self.title_label.setStyleSheet(self._get_title_stylesheet())
        layout.addWidget(self.title_label)

        # Значение
        self.value_label = QLabel(self._value)
        self.value_label.setObjectName("kpiCardValue")
        self.value_label.setStyleSheet(self._get_value_stylesheet())
        layout.addWidget(self.value_label)

        # Подзаголовок
        self.subtitle_label = None
        if self._subtitle:
            self.subtitle_label = QLabel(self._subtitle)
            self.subtitle_label.setObjectName("kpiCardSubtitle")
            self.subtitle_label.setStyleSheet(self._get_subtitle_stylesheet())
            layout.addWidget(self.subtitle_label)

    def _get_stylesheet(self) -> str:
        """Получить стили для карточки"""
        colors = get_colors()
        # Фиксируем border в 2px всегда, чтобы layout не прыгал
        # Меняем только цвет рамки при наведении
        if self._is_hovered:
            return f"""
                QFrame#kpiCard {{
                    background-color: {colors['accent_light']};
                    border: 2px solid {colors['accent']};
                    border-radius: {RADIUS['lg']}px;
                    padding: 19px;
                }}
            """
        return f"""
            QFrame#kpiCard {{
                background-color: {colors['surface']};
                border: 2px solid {colors['line']};
                border-radius: {RADIUS['lg']}px;
                padding: 19px;
            }}
        """

    def _get_title_stylesheet(self) -> str:
        """Получить стили для заголовка"""
        colors = get_colors()
        return f"font-size: {FONTS['size_medium']}pt; color: {colors['text_muted']}; font-weight: 600; background-color: transparent;"

    def _get_value_stylesheet(self) -> str:
        """Получить стили для значения"""
        colors = get_colors()
        return f"""
            font-size: 36px;
            font-weight: 700;
            color: {colors['accent']};
            background-color: transparent;
        """

    def _get_subtitle_stylesheet(self) -> str:
        """Получить стили для подзаголовка"""
        colors = get_colors()
        return f"font-size: {FONTS['size_small']}pt; color: {colors['text_muted']}; background-color: transparent;"

    def enterEvent(self, event: QEnterEvent):
        """Обработка наведения мыши"""
        self._is_hovered = True
        self.setStyleSheet(self._get_stylesheet())
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent):
        """Обработка ухода мыши"""
        self._is_hovered = False
        self.setStyleSheet(self._get_stylesheet())
        super().leaveEvent(event)

    def update_styles(self):
        """Обновить стили при смене темы"""
        self.setStyleSheet(self._get_stylesheet())
        self.title_label.setStyleSheet(self._get_title_stylesheet())
        self.value_label.setStyleSheet(self._get_value_stylesheet())
        if self.subtitle_label:
            self.subtitle_label.setStyleSheet(self._get_subtitle_stylesheet())


class CalendarPanel(QFrame):
    """Календарь рабочего дня с режимами день/неделя/месяц."""

    def __init__(self, user: User, calendar_state=None):
        super().__init__()
        self.user = user
        self.calendar_state = calendar_state or {}
        # На главном экране сразу показываем весь текущий месяц, чтобы
        # пользователь видел план и встречи без дополнительного переключения.
        self.mode = self.calendar_state.get("mode", "month")
        self.selected_date = self.calendar_state.get("selected_date", datetime.now().date())
        self.setObjectName("dashboardCalendar")
        self._init_ui()
        self._load_events()

    def _init_ui(self):
        colors = get_colors()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        top = QHBoxLayout()
        title = QLabel("Календарь рабочего места")
        title.setObjectName("sectionTitle")
        top.addWidget(title)
        top.addStretch()

        for label, mode in (("День", "day"), ("Неделя", "week"), ("Месяц", "month")):
            button = QPushButton(label)
            button.setObjectName("calendarModeButton")
            button.setCheckable(True)
            button.setMinimumWidth(82)
            button.setFixedHeight(32)
            button.clicked.connect(lambda _checked=False, value=mode: self._set_mode(value))
            top.addWidget(button)
            setattr(self, f"{mode}_button", button)

        self.day_input = PulsarDateEdit()
        self.day_input.setObjectName("calendarDateEdit")
        configure_date_edit(self.day_input)
        self.day_input.setDisplayFormat("dd.MM.yyyy")
        self.day_input.setDate(
            QDate(
                self.selected_date.year,
                self.selected_date.month,
                self.selected_date.day,
            )
        )
        self.day_input.setFixedSize(132, 32)
        self.day_input.dateChanged.connect(self._date_changed)
        top.addWidget(self.day_input)

        for label, delta in (("‹", -1), ("›", 1)):
            button = QPushButton(label)
            button.setObjectName("calendarNavButton")
            button.setFixedSize(32, 32)
            button.clicked.connect(lambda _checked=False, value=delta: self._shift_date(value))
            top.addWidget(button)

        layout.addLayout(top)

        self.caption = QLabel()
        self.caption.setObjectName("muted")
        layout.addWidget(self.caption)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(
            ["Дата", "Время", "Раздел", "Отделение", "Категория АА", "Событие"]
        )
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.cellClicked.connect(self._open_planning_section)
        self.table.setCursor(Qt.CursorShape.PointingHandCursor)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        layout.addWidget(self.table, 1)
        self._apply_style(colors)

    def _open_planning_section(self, row: int, _column: int):
        """Открывает раздел планирования для выбранной записи календаря."""
        if row < 0 or row >= self.table.rowCount():
            return
        main_window = self.window()
        type_item = self.table.item(row, 2)
        entry_type = type_item.text() if type_item else ""
        target_page = "meeting_schedule" if "Встреч" in entry_type else "planning"
        navigate = getattr(main_window, "_navigate", None)
        if callable(navigate):
            navigate(target_page)

    def _apply_style(self, colors):
        self.setStyleSheet(
            f"""
            QFrame#dashboardCalendar {{
                background: {colors['surface']};
                border: 1px solid {colors['line']};
                border-radius: {RADIUS['lg']}px;
            }}
            QFrame#dashboardCalendar QLabel {{ background: transparent; color: {colors['text']}; }}
            QFrame#dashboardCalendar QLabel#muted {{ color: {colors['text_muted']}; }}
            QFrame#dashboardCalendar QPushButton#calendarModeButton,
            QFrame#dashboardCalendar QPushButton#calendarNavButton,
            QFrame#dashboardCalendar QDateEdit {{
                background: {colors['surface']};
                color: {colors['text']};
                border: 1px solid {colors['line']};
                border-radius: {RADIUS['sm']}px;
                padding: 4px 8px;
            }}
            QFrame#dashboardCalendar QPushButton#calendarModeButton:hover,
            QFrame#dashboardCalendar QPushButton#calendarNavButton:hover,
            QFrame#dashboardCalendar QDateEdit:hover {{
                border-color: {colors['accent']};
                background: {colors['accent_light']};
            }}
            QFrame#dashboardCalendar QPushButton#calendarModeButton:checked {{
                background: {colors['accent']};
                color: #FFFFFF;
                border-color: {colors['accent']};
            }}
            QFrame#dashboardCalendar QTableWidget {{
                background: {colors['surface']};
                color: {colors['text']};
                border: 1px solid {colors['line']};
                gridline-color: {colors['line']};
                alternate-background-color: {colors['bg']};
            }}
            QFrame#dashboardCalendar QHeaderView::section {{
                background: {colors['table_header_bg']};
                color: {colors['text_muted']};
                border: none;
                padding: 6px;
            }}
            """
        )

    def _set_mode(self, mode: str):
        self.mode = mode
        self._load_events()

    def _date_changed(self, value: QDate):
        self.selected_date = value.toPyDate()
        self._load_events()

    def _shift_date(self, direction: int):
        if self.mode == "day":
            self.selected_date += timedelta(days=direction)
        elif self.mode == "week":
            self.selected_date += timedelta(days=7 * direction)
        else:
            month = self.selected_date.month - 1 + direction
            year = self.selected_date.year + month // 12
            month = month % 12 + 1
            self.selected_date = self.selected_date.replace(year=year, month=month, day=1)
        self.day_input.setDate(QDate(self.selected_date.year, self.selected_date.month, self.selected_date.day))
        self._load_events()

    def _date_range(self):
        if self.mode == "day":
            return self.selected_date, self.selected_date
        if self.mode == "week":
            start = self.selected_date - timedelta(days=self.selected_date.weekday())
            return start, start + timedelta(days=6)
        start = self.selected_date.replace(day=1)
        if start.month == 12:
            next_month = start.replace(year=start.year + 1, month=1)
        else:
            next_month = start.replace(month=start.month + 1)
        return start, next_month - timedelta(days=1)

    @staticmethod
    def _format_calendar_time(value) -> str:
        if not value:
            return "—"
        if hasattr(value, "strftime"):
            return value.strftime("%H:%M")
        text = str(value).strip()
        return text[:5] if len(text) >= 5 else text

    def _load_events(self):
        start, end = self._date_range()
        start_dt = datetime.combine(start, datetime.min.time())
        end_dt = datetime.combine(end + timedelta(days=1), datetime.min.time())
        entries = []
        schedule_doctor_id = self.user.id if self.user.role == User.ROLE_DOCTOR else None
        schedule = PatientMeetingSchedule.get_for_month(
            schedule_doctor_id, self.selected_date.year, self.selected_date.month
        )
        scheduled_entries = {}
        for schedule_item in schedule.values():
            if start <= schedule_item.meeting_date <= end:
                patient = Patient.get_by_id(schedule_item.patient_id)
                if patient:
                    scheduled_entries[(patient.id, schedule_item.meeting_date)] = (
                        schedule_item,
                        patient,
                    )

        for event in Event.get_all(user=self.user, date_from=start, date_to=end):
            entries.append((event.event_date, event.event_time, "Мероприятие", event.department_display, "—", event.title, event.is_completed))

        for encounter in Encounter.get_all(user=self.user, start_date=start_dt, end_date=end_dt):
            patient = Patient.get_by_id(encounter.patient_id)
            if patient:
                entries.append((encounter.started_at.date(), encounter.started_at.time(), "Встреча", patient.department_display, patient.callsign, encounter.reason or "Встреча", encounter.status == Encounter.STATUS_FINISHED))

        for schedule_item, patient in scheduled_entries.values():
            entries.append(
                (
                    schedule_item.meeting_date,
                    None,
                    "Встреча по графику",
                    patient.department_display,
                    patient.callsign,
                    "Плановая встреча",
                    schedule_item.status == PatientMeetingSchedule.STATUS_COMPLETED,
                )
            )

        for document in Document.get_all(user=self.user):
            if document.doc_type != DOCUMENT_TYPE_PLAN or not document.doc_date:
                continue
            patient = Patient.get_by_id(document.patient_id)
            if start <= document.doc_date <= end:
                entries.append((document.doc_date, None, "План", patient.department_display if patient else "—", patient.callsign if patient else "—", document.summary or document.doc_number or "План работы", False))

            for plan_item in TreatmentPlanItem.get_by_plan(document.id):
                if plan_item.due_date and start <= plan_item.due_date <= end:
                    entries.append((plan_item.due_date, None, "Пункт плана", patient.department_display if patient else "—", patient.callsign if patient else "—", plan_item.event or "Пункт плана", plan_item.is_completed))

        entries.sort(key=lambda item: (item[0], self._format_calendar_time(item[1]), item[2]))
        self.table.setRowCount(0)
        for item in entries:
            row = self.table.rowCount()
            self.table.insertRow(row)
            event_date = item[0].strftime("%d.%m") if hasattr(item[0], "strftime") else str(item[0])[:5]
            values = [event_date, self._format_calendar_time(item[1]), item[2], item[3] or "—", item[4] or "—", item[5]]
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(str(value)))

        if self.mode == "day":
            caption = self.selected_date.strftime("%d.%m.%Y")
        else:
            caption = f"{start.strftime('%d.%m.%Y')} — {end.strftime('%d.%m.%Y')}"
        self.caption.setText(f"{caption} · мероприятий и планов: {len(entries)}")
        for button, mode in ((self.day_button, "day"), (self.week_button, "week"), (self.month_button, "month")):
            button.setChecked(mode == self.mode)

    def update_styles(self):
        self._apply_style(get_colors())


class DashboardPage(QWidget):
    """Страница дашборда"""

    def __init__(self, user: User, calendar_state=None):
        super().__init__()
        self.user = user
        self.calendar_state = calendar_state or {}
        self._init_ui()

    def _init_ui(self):
        """Инициализация интерфейса"""
        colors = get_colors()

        # Scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background-color: transparent; border: none;")

        content_widget = QWidget()
        content_widget.setObjectName("contentWidget")
        content_widget.setStyleSheet(
            f"background-color: {colors['bg']}; color: {colors['text']};"
        )
        scroll.setWidget(content_widget)

        layout = QVBoxLayout(content_widget)
        layout.setSpacing(20)
        layout.setContentsMargins(24, 24, 24, 24)

        # Приветствие
        greeting = self._create_greeting()
        greeting.setAutoFillBackground(False)
        layout.addWidget(greeting)

        # Основной календарь рабочего места
        self.calendar_panel = CalendarPanel(self.user, self.calendar_state)
        layout.addWidget(self.calendar_panel, 1)

        # KPI карточки
        stats_list = self._create_stats_list(self._get_kpi_data())
        layout.addWidget(stats_list, 0, Qt.AlignmentFlag.AlignLeft)

        actions_layout = QHBoxLayout()
        actions_layout.setSpacing(12)

        quick_actions = self._get_quick_actions()
        for text, callback in quick_actions:
            btn = self._create_action_button(text)
            btn.clicked.connect(callback)
            actions_layout.addWidget(btn)

        actions_layout.addStretch()
        layout.addLayout(actions_layout)

        layout.addStretch()

        self.setLayout(layout)
        self.setStyleSheet(
            f"background-color: {colors['bg']}; color: {colors['text']};"
        )

    def _create_greeting(self) -> QLabel:
        """Приветствие пользователя"""
        colors = get_colors()

        greeting = QLabel(f"Добрый день, {self.user.first_name}!")
        greeting.setObjectName("greeting")
        greeting.setStyleSheet(
            f"""
            font-size: {FONTS['size_xlarge']}pt;
            font-weight: 700;
            color: {colors['text']};
            background-color: transparent;
        """
        )
        return greeting

    def _get_kpi_data(self) -> list:
        """Получение KPI данных для роли"""
        user = self.user

        if user.role == User.ROLE_ADMIN:
            total_patients = Patient.get_all(include_inactive=False)
            total_doctors = len(User.get_by_role(User.ROLE_DOCTOR))
            today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            visits_today = len(
                Encounter.get_unique_meetings(
                    start_date=today,
                    end_date=today + timedelta(days=1),
                )
            )
            events_today = len(Event.get_all(include_completed=False))

            return [
                ("Всего в категории АА", str(len(total_patients)), "активных"),
                ("Работников", str(total_doctors), "в системе"),
                ("Встреч", str(visits_today), "сегодня"),
                ("Мероприятий", str(events_today), "запланировано"),
            ]

        elif user.role == User.ROLE_REGISTRAR:
            total_patients = Patient.get_all(include_inactive=False)
            total_users = len(User.get_all())

            return [
                ("Всего в категории АА", str(len(total_patients)), "активных"),
                ("Пользователей", str(total_users), "в системе"),
                ("Встреч", "—", "сегодня"),
                ("Мероприятий", "—", "запланировано"),
            ]

        elif user.role == User.ROLE_LEAD:
            dept_patients = Patient.get_all(user=user)
            dept_doctors = User.get_by_role(User.ROLE_DOCTOR)
            dept_doctors = [d for d in dept_doctors if d.department == user.department]

            return [
                ("Категорий АА отделения", str(len(dept_patients)), ""),
                ("Работников в отделении", str(len(dept_doctors)), ""),
                ("Встреч", "—", "сегодня"),
                ("Мероприятий", "—", "отделение"),
            ]

        elif user.role == User.ROLE_DOCTOR:
            my_patients = Patient.get_all(user=user)
            my_encounters = Encounter.get_unique_meetings(user=user)

            return [
                ("Моих категорий АА", str(len(my_patients)), ""),
                ("Встреч", str(len(my_encounters)), "всего"),
                ("Планов", "—", "лечения"),
                ("Мероприятий", "—", ""),
            ]

        elif user.role == User.ROLE_NURSE:
            dept_patients = Patient.get_all(user=user)

            return [
                ("Категорий АА отделения", str(len(dept_patients)), ""),
                ("Встреч", "—", "сегодня"),
                ("Процедур", "—", "запланировано"),
                ("Мероприятий", "—", ""),
            ]

        return [
            ("Категорий АА", "0", ""),
            ("Встреч", "0", ""),
            ("Планов", "0", ""),
            ("Мероприятий", "0", ""),
        ]

    def _create_kpi_card(self, title: str, value: str, subtitle: str) -> KPICard:
        """Создание KPI карточки"""
        return KPICard(title, value, subtitle)

    def _create_stats_list(self, items: list) -> QWidget:
        colors = get_colors()

        container = QWidget()
        container.setObjectName("statsList")
        container.setStyleSheet("background-color: transparent;")

        layout = QGridLayout(container)
        layout.setContentsMargins(0, 6, 0, 6)
        layout.setHorizontalSpacing(16)
        layout.setVerticalSpacing(14)

        for row, (title, value, subtitle) in enumerate(items):
            label_text = f"{title} {str(subtitle).lower()}" if subtitle else title
            title_label = QLabel(label_text)
            title_label.setObjectName("statsLabel")
            title_label.setStyleSheet(
                f"font-size: {FONTS['size_medium']}pt; color: {colors['text_muted']}; background-color: transparent;"
            )

            value_label = QLabel(value)
            value_label.setObjectName("statsValue")
            value_label.setAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
            value_label.setStyleSheet(
                f"font-size: {FONTS['size_large']}pt; font-weight: 700; color: {colors['accent']}; background-color: transparent;"
            )

            layout.addWidget(title_label, row, 0)
            layout.addWidget(value_label, row, 1)

        return container

    def update_styles(self):
        """Обновить стили при смене темы"""
        colors = get_colors()

        # Обновляем общий фон
        self.setStyleSheet(
            f"background-color: {colors['bg']}; color: {colors['text']};"
        )

        # Обновляем фон content_widget внутри scroll area
        scroll_area = self.findChild(QScrollArea)
        if scroll_area:
            scroll_area.setStyleSheet("background-color: transparent; border: none;")
            content_widget = scroll_area.widget()
            if content_widget:
                content_widget.setStyleSheet(
                    f"background-color: {colors['bg']}; color: {colors['text']};"
                )

        # Обновляем все QLabel в виджете
        for label in self.findChildren(QLabel):
            if label.objectName() == "greeting":
                label.setStyleSheet(
                    f"""
                    font-size: {FONTS['size_xlarge']}pt;
                    font-weight: 700;
                    color: {colors['text']};
                    background-color: transparent;
                """
                )
            elif label.objectName() == "sectionTitle":
                label.setStyleSheet(
                    f"font-size: {FONTS['size_title']}pt; font-weight: 700; color: {colors['text']}; margin: 10px 0; background-color: transparent;"
                )
            elif label.objectName() == "statsLabel":
                label.setStyleSheet(
                    f"font-size: {FONTS['size_medium']}pt; color: {colors['text_muted']}; background-color: transparent;"
                )
            elif label.objectName() == "statsValue":
                label.setStyleSheet(
                    f"font-size: {FONTS['size_large']}pt; font-weight: 700; color: {colors['accent']}; background-color: transparent;"
                )

        # Обновляем все KPI карточки
        for card in self.findChildren(KPICard):
            card.update_styles()

        if hasattr(self, "calendar_panel"):
            self.calendar_panel.update_styles()

        # Обновляем кнопки быстрых действий
        for btn in self.findChildren(QPushButton, "actionButton"):
            btn.setStyleSheet(
                f"""
                QPushButton {{
                    background-color: transparent;
                    border: 2px solid {colors['line']};
                    border-radius: {RADIUS['md']}px;
                    padding: 10px 20px;
                    font-weight: 600;
                    font-size: {FONTS['size_medium']}pt;
                    color: {colors['text']};
                }}
                QPushButton:hover {{
                    background-color: {colors['accent_light']};
                    border: 2px solid {colors['accent']};
                    color: {colors['accent']};
                }}
                QPushButton:pressed {{
                    background-color: #3B82F6;
                    border: 2px solid #3B82F6;
                    color: #FFFFFF;
                }}
            """
            )

        # Обновляем список мероприятий
        events_card = self.findChild(QFrame, "card")
        if events_card:
            events_card.setStyleSheet(
                f"""
                QFrame#card {{
                    background-color: {colors['surface']};
                    border: 1px solid {colors['line']};
                    border-radius: {RADIUS['lg']}px;
                }}
            """
            )
            # Обновляем элементы мероприятий
            for event_frame in events_card.findChildren(QFrame):
                if event_frame != events_card:
                    event_frame.setStyleSheet(
                        f"""
                        QFrame {{
                            background-color: {colors['surface_muted']};
                            border-radius: {RADIUS['md']}px;
                            padding: 12px;
                            margin-bottom: 8px;
                        }}
                    """
                    )

    def _get_quick_actions(self) -> list:
        """Получение быстрых действий для роли"""
        user = self.user
        actions = []

        # Кнопки быстрых действий пока не нужны для регистратора
        # Добавление пользователя доступно в разделе "Пользователи"

        return actions

    def _create_action_button(self, text: str) -> QPushButton:
        """Создание кнопки быстрого действия"""
        colors = get_colors()

        btn = QPushButton(text)
        btn.setObjectName("actionButton")
        btn.setFixedHeight(48)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet(
            f"""
            QPushButton {{
                background-color: transparent;
                border: 2px solid {colors['line']};
                border-radius: {RADIUS['md']}px;
                padding: 10px 20px;
                font-weight: 600;
                font-size: {FONTS['size_medium']}pt;
                color: {colors['text']};
            }}
            QPushButton:hover {{
                background-color: {colors['accent_light']};
                border: 2px solid {colors['accent']};
                color: {colors['accent']};
            }}
            QPushButton:pressed {{
                background-color: #3B82F6;
                border: 2px solid #3B82F6;
                color: #FFFFFF;
            }}
        """
        )
        return btn

    def _add_user(self):
        """Добавить пользователя"""
        from ui.user_form import UserFormDialog

        dialog = UserFormDialog(self.user, None)
        if dialog.exec():
            pass
