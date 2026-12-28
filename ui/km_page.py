from ui.persistent_table import QTableWidget
from html import escape
"""
Страница КМ (Комиссионные Мероприятия)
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
    QComboBox,
    QDialog,
    QTextBrowser,
)
from PyQt6.QtCore import Qt

from models.db_models import User, KmRecord
from ui.styles import get_colors, FONTS, RADIUS


class KmPage(QWidget):
    """Страница таблицы КМ"""

    def __init__(self, user: User):
        super().__init__()
        self.user = user
        self._init_ui()

    def _init_ui(self):
        """Инициализация интерфейса"""
        colors = get_colors()

        layout = QVBoxLayout()
        layout.setSpacing(16)
        layout.setContentsMargins(20, 20, 20, 20)

        # Панель фильтров
        filter_panel = self._create_filter_panel()
        layout.addWidget(filter_panel)

        # Таблица КМ
        self.table = self._create_table()
        layout.addWidget(self.table, 1)

        self.setLayout(layout)
        self.setStyleSheet(
            f"background-color: {colors['bg']}; color: {colors['text']};"
        )

        self._load_km_records()

    def _create_filter_panel(self) -> QFrame:
        """Панель фильтров"""
        panel = QFrame()
        panel.setObjectName("kmFilterPanel")
        panel.setFixedHeight(80)
        panel.setStyleSheet(self._filter_panel_style())

        layout = QHBoxLayout(panel)
        layout.setSpacing(12)

        # Поиск по позывному/ФИО/личному номеру
        search_label = QLabel("Поиск:")
        search_label.setStyleSheet("font-weight: bold; background-color: transparent;")
        layout.addWidget(search_label)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("searchInput")
        self.search_input.setPlaceholderText("Позывной, личный номер или ФИО")
        self.search_input.setFixedWidth(250)
        self.search_input.setFixedHeight(34)
        self.search_input.textChanged.connect(self._load_km_records)
        layout.addWidget(self.search_input)

        layout.addStretch()

        # Кнопка обновления
        refresh_btn = QPushButton("Обновить")
        refresh_btn.setObjectName("filterButton")
        refresh_btn.setFixedHeight(34)
        refresh_btn.setMinimumWidth(92)
        refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        refresh_btn.setStyleSheet(self._filter_button_style())
        refresh_btn.clicked.connect(self._load_km_records)
        layout.addWidget(refresh_btn)

        return panel

    def _filter_panel_style(self) -> str:
        colors = get_colors()
        return f"""
            QFrame#kmFilterPanel {{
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
        """Таблица КМ"""
        colors = get_colors()

        table = QTableWidget()
        table.setColumnCount(9)
        table.setHorizontalHeaderLabels(
            [
                "№",
                "Позывной",
                "Личный номер",
                "№ документа",
                "Должность",
                "ФИО",
                "Место работы",
                "Суть информации",
                "Принятые меры",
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
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.ResizeToContents)

        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setAlternatingRowColors(False)
        table.verticalHeader().setVisible(False)
        table.setShowGrid(True)
        table.doubleClicked.connect(self._show_record)

        return table

    def _load_km_records(self):
        """Загрузка записей КМ"""
        self.table.setRowCount(0)

        records = KmRecord.get_all(self.user)

        # Фильтрация
        search_text = self.search_input.text().lower()

        filtered_records = []
        for record in records:
            # Фильтр по поиску
            if search_text:
                if not (
                    (record.callsign and search_text in record.callsign.lower())
                    or (
                        record.personal_number
                        and search_text in record.personal_number.lower()
                    )
                    or (record.full_name and search_text in record.full_name.lower())
                ):
                    continue

            filtered_records.append(record)

        self.filtered_records = filtered_records

        for idx, record in enumerate(filtered_records):
            row = self.table.rowCount()
            self.table.insertRow(row)

            # Номер по порядку
            self.table.setItem(row, 0, QTableWidgetItem(str(idx + 1)))

            # Позывной
            self.table.setItem(row, 1, QTableWidgetItem(record.callsign or "—"))

            # Личный номер
            self.table.setItem(row, 2, QTableWidgetItem(record.personal_number or "—"))

            # Номер документа
            self.table.setItem(row, 3, QTableWidgetItem(record.document_number or "—"))

            # Должность
            self.table.setItem(row, 4, QTableWidgetItem(record.position or "—"))

            # ФИО
            self.table.setItem(row, 5, QTableWidgetItem(record.full_name or "—"))

            # Место работы
            self.table.setItem(row, 6, QTableWidgetItem(record.workplace or "—"))

            # Суть информации
            info_essence = record.info_essence or "—"
            if len(info_essence) > 50:
                info_essence = info_essence[:50] + "..."
            self.table.setItem(row, 7, QTableWidgetItem(info_essence))

            # Принятые меры
            measures = record.measures_taken or "—"
            if len(measures) > 50:
                measures = measures[:50] + "..."
            self.table.setItem(row, 8, QTableWidgetItem(measures))

        self.update_count_label(len(filtered_records))

    def _show_record(self, index):
        row = index.row()
        if row < 0 or row >= len(self.filtered_records):
            return
        record = self.filtered_records[row]
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Данные по личности — {record.full_name or record.callsign or 'КМ'}")
        dialog.resize(760, 600)
        dialog.setMinimumSize(560, 400)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(12)
        title = QLabel(record.full_name or record.callsign or "Данные по личности")
        title.setStyleSheet("font-size: 13pt; font-weight: 600;")
        layout.addWidget(title)
        colors = get_colors()
        fields = (
            ("Позывной", record.callsign),
            ("Личный номер", record.personal_number),
            ("№ документа", record.document_number),
            ("Должность", record.position),
            ("ФИО", record.full_name),
            ("Место работы", record.workplace),
            ("Суть информации", record.info_essence),
            ("Принятые меры", record.measures_taken),
        )
        parts = []
        for label, value in fields:
            text = escape(str(value or "—")).replace("\n", "<br>")
            parts.append(
                f'<tr><td class="label">{escape(label)}</td>'
                f'<td class="value">{text}</td></tr>'
            )
        viewer = QTextBrowser(dialog)
        viewer.setOpenExternalLinks(False)
        viewer.setStyleSheet(
            f"QTextBrowser {{ background: {colors['surface']}; color: {colors['text']}; "
            f"border: 1px solid {colors['line']}; border-radius: {RADIUS['md']}px; "
            "padding: 12px; font-size: 9pt; }}"
        )
        viewer.setHtml(
            f'<style>table{{width:100%;border-collapse:collapse;}}'
            f'td{{padding:5px 8px;vertical-align:top;}}'
            f'.label{{color:{colors["text_muted"]};font-weight:600;width:145px;}}'
            '</style><table>' + "".join(parts) + '</table>'
        )
        layout.addWidget(viewer, 1)
        close_button = QPushButton("Закрыть")
        close_button.clicked.connect(dialog.accept)
        layout.addWidget(close_button, alignment=Qt.AlignmentFlag.AlignRight)
        dialog.exec()

    def update_count_label(self, count: int):
        """Обновление метки с количеством записей"""
        # Найдем или создадим метку
        if not hasattr(self, 'count_label'):
            from PyQt6.QtWidgets import QLabel
            self.count_label = QLabel("")
            self.count_label.setObjectName("muted")
            self.layout().addWidget(self.count_label)
        
        self.count_label.setText(f"Найдено записей: {count}")

    def update_styles(self):
        """Обновление стилей при смене темы"""
        colors = get_colors()
        self.setStyleSheet(
            f"background-color: {colors['bg']}; color: {colors['text']};"
        )

        panel = self.findChild(QFrame, "kmFilterPanel")
        if panel:
            panel.setStyleSheet(self._filter_panel_style())
        for button in self.findChildren(QPushButton, "filterButton"):
            button.setStyleSheet(self._filter_button_style())

        for widget in self.findChildren(QLabel):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        for widget in self.findChildren(QPushButton):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        for widget in self.findChildren(QComboBox):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        for widget in self.findChildren(QTableWidget):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        for widget in self.findChildren(QFrame):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
