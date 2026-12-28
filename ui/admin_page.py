from __future__ import annotations
from ui.persistent_table import QTableWidget

import shutil
import json
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidgetItem,
    QHeaderView,
    QVBoxLayout,
    QWidget,
)

from models.db_models import User, db
from ui.styles import FONTS, RADIUS, get_colors, scaled
from utils.app_paths import get_db_path
from utils.db_encryption import (
    has_sqlite_header,
    is_sqlcipher_available,
    rekey_open_database,
)
from utils.sync_exchange import get_import_logs


class AdminPage(QWidget):
    def __init__(self, user: User, on_export=None, on_import=None):
        super().__init__()
        self.user = user
        self.on_export = on_export
        self.on_import = on_import
        self._init_ui()

    def _init_ui(self):
        colors = get_colors()
        page_layout = QVBoxLayout(self)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background-color: transparent; border: none;")

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(scaled(20), scaled(20), scaled(20), scaled(20))
        layout.setSpacing(scaled(16))

        title = QLabel("Администрирование")
        title.setObjectName("adminTitle")
        title.setStyleSheet(self._title_style())
        layout.addWidget(title)

        layout.addWidget(self._create_database_card())
        layout.addWidget(self._create_exchange_card())
        layout.addWidget(self._create_import_log_card(), 1)
        layout.addStretch()

        scroll.setWidget(content)
        page_layout.addWidget(scroll)
        self.setStyleSheet(
            f"background-color: {colors['bg']}; color: {colors['text']};"
        )

    def _card(self, title: str) -> tuple[QFrame, QVBoxLayout]:
        colors = get_colors()
        card = QFrame()
        card.setObjectName("adminCard")
        card.setStyleSheet(self._card_style())
        layout = QVBoxLayout(card)
        layout.setContentsMargins(scaled(16), scaled(14), scaled(16), scaled(16))
        layout.setSpacing(scaled(12))

        label = QLabel(title)
        label.setObjectName("adminCardTitle")
        label.setStyleSheet(self._card_title_style())
        layout.addWidget(label)
        return card, layout

    def _button(self, text: str) -> QPushButton:
        colors = get_colors()
        btn = QPushButton(text)
        btn.setObjectName("adminButton")
        btn.setFixedHeight(scaled(28, 24))
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet(self._button_style())
        return btn

    def _card_style(self) -> str:
        colors = get_colors()
        return f"""
            QFrame#adminCard {{
                background-color: {colors['surface']};
                border: 1px solid {colors['line']};
                border-radius: {RADIUS['md']}px;
            }}
        """

    def _title_style(self) -> str:
        colors = get_colors()
        return (
            f"font-size: {FONTS['size_header']}pt; "
            f"font-weight: 700; color: {colors['text']};"
        )

    def _card_title_style(self) -> str:
        colors = get_colors()
        return (
            f"font-size: {FONTS['size_large']}pt; "
            f"font-weight: 700; color: {colors['text']}; "
            "background-color: transparent;"
        )

    def _muted_label_style(self) -> str:
        colors = get_colors()
        return (
            f"color: {colors['text_muted']}; "
            f"font-size: {FONTS['size_small']}pt; "
            "font-weight: 600; background-color: transparent;"
        )

    def _value_label_style(self) -> str:
        colors = get_colors()
        return (
            f"color: {colors['text']}; "
            f"font-size: {FONTS['size_medium']}pt; "
            "font-weight: 500; background-color: transparent;"
        )

    def _note_label_style(self) -> str:
        colors = get_colors()
        return f"color: {colors['text_muted']}; background-color: transparent;"

    def _button_style(self) -> str:
        colors = get_colors()
        return f"""
            QPushButton#adminButton {{
                background-color: transparent;
                border: 1px solid {colors['line']};
                border-radius: {RADIUS['sm']}px;
                padding: {scaled(3)}px {scaled(10)}px;
                font-weight: 600;
                font-size: {FONTS['size_xs']}pt;
                color: {colors['text']};
            }}
            QPushButton#adminButton:hover {{
                background-color: {colors['accent_light']};
                border: 1px solid {colors['accent']};
                color: {colors['accent']};
            }}
            QPushButton#adminButton:pressed {{
                background-color: {colors['accent']};
                border: 1px solid {colors['accent']};
                color: #FFFFFF;
            }}
        """

    def _create_database_card(self) -> QFrame:
        card, layout = self._card("База данных")
        card.setMinimumHeight(scaled(136, 116))
        colors = get_colors()
        db_path = get_db_path()
        encrypted = db_path.exists() and not has_sqlite_header(db_path)
        status = "зашифрована" if encrypted else "обычная SQLite"

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(scaled(16))
        grid.setVerticalSpacing(scaled(8))
        rows = [
            ("Статус", status),
            (
                "SQLCipher",
                "доступен" if is_sqlcipher_available() else "не установлен",
            ),
            ("Путь", str(db_path)),
        ]
        for row, (name, value) in enumerate(rows):
            grid.setRowMinimumHeight(row, scaled(22, 18))

            name_label = QLabel(name)
            name_label.setObjectName("adminMutedLabel")
            name_label.setFixedWidth(scaled(110, 92))
            name_label.setMinimumHeight(scaled(22, 18))
            name_label.setAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
            )
            name_label.setStyleSheet(self._muted_label_style())

            value_label = QLabel(str(value))
            value_label.setObjectName("adminValueLabel")
            value_label.setMinimumHeight(scaled(22, 18))
            value_label.setWordWrap(True)
            value_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            value_label.setAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
            )
            value_label.setStyleSheet(self._value_label_style())

            grid.addWidget(name_label, row, 0)
            grid.addWidget(value_label, row, 1)
        layout.addLayout(grid)
        layout.addSpacing(scaled(6))

        actions = QHBoxLayout()
        backup_btn = self._button("Создать резервную копию")
        backup_btn.clicked.connect(self._backup_database)
        actions.addWidget(backup_btn)

        rekey_btn = self._button("Сменить пароль БД")
        rekey_btn.clicked.connect(self._change_database_password)
        actions.addWidget(rekey_btn)
        actions.addStretch()
        layout.addLayout(actions)
        return card

    def _create_import_log_card(self) -> QFrame:
        card, layout = self._card("Журнал импортов")

        actions = QHBoxLayout()
        refresh_btn = self._button("Обновить")
        refresh_btn.clicked.connect(self._load_import_logs)
        actions.addWidget(refresh_btn)
        actions.addStretch()
        layout.addLayout(actions)

        self.import_log_table = QTableWidget()
        self.import_log_table.setColumnCount(11)
        self.import_log_table.setHorizontalHeaderLabels(
            [
                "Импорт",
                "Импортировал",
                "Автор пакета",
                "Роль",
                "Экспорт",
                "Всего",
                "Новые",
                "Обновлено",
                "Пропущено",
                "Состав пакета",
                "Файл",
            ]
        )
        self.import_log_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.import_log_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.import_log_table.verticalHeader().setVisible(False)
        header = self.import_log_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        for col in range(10):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(10, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.import_log_table)

        self._load_import_logs()
        return card

    def _load_import_logs(self):
        if not hasattr(self, "import_log_table"):
            return
        self.import_log_table.setRowCount(0)
        for log in get_import_logs(30):
            summary = {}
            try:
                summary = json.loads(log.get("summary_json") or "{}")
            except json.JSONDecodeError:
                pass
            details = summary.get("details", {})
            users = details.get("users", {})
            facilities = details.get("facilities", {})
            patients = details.get("patients", {})
            documents = details.get("documents", {})
            encounters = details.get("encounters", {})
            plans = details.get("treatment_plan_items", {})
            km_records = details.get("km_records", {})
            package_path = log.get("package_path", "") or ""
            package_name = Path(package_path).name if package_path else ""

            row = self.import_log_table.rowCount()
            self.import_log_table.insertRow(row)
            total_new = int(summary.get("new", 0) or 0)
            total_updated = int(summary.get("updated", 0) or 0)
            total_skipped = self._summary_skipped(summary)
            total_processed = total_new + total_updated + total_skipped
            values = [
                log.get("imported_at", ""),
                log.get("imported_by_username", "") or "",
                log.get("package_author", "") or "",
                log.get("package_role", "") or "",
                log.get("package_exported_at", "") or "",
                total_processed,
                total_new,
                total_updated,
                total_skipped,
                (
                    f"Польз.: {self._summary_short(users)}; "
                    f"Места: {self._summary_short(facilities)}; "
                    f"Категории АА: {self._summary_short(patients)}; "
                    f"Д: {self._summary_short(documents)}; "
                    f"В: {self._summary_short(encounters)}; "
                    f"П: {self._summary_short(plans)}; "
                    f"КМ: {self._summary_short(km_records)}; "
                    f"связи: {summary.get('relinked_documents', 0) or 0}"
                ),
                package_name,
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setToolTip(package_path if col == 10 and package_path else str(value))
                self.import_log_table.setItem(row, col, item)

    def _summary_short(self, item: dict) -> str:
        return f"+{item.get('new', 0)} / ~{item.get('updated', 0)}"

    def _summary_skipped(self, item: dict) -> int:
        return sum(
            int(item.get(key, 0) or 0)
            for key in (
                "skipped_local_newer",
                "skipped_same_or_unknown",
                "skipped_without_uuid",
                "skipped_unmapped_doctor",
                "skipped_unmapped_reference",
            )
        )

    def _create_exchange_card(self) -> QFrame:
        card, layout = self._card("Обмен данными")
        colors = get_colors()
        note = QLabel(
            "Экспорт создает защищенный пакет. Импорт применяет пользователей, места, категории АА, документы, встречи, планы и КМ после подтверждения."
        )
        note.setWordWrap(True)
        note.setObjectName("adminNoteLabel")
        note.setStyleSheet(self._note_label_style())
        layout.addWidget(note)

        actions = QHBoxLayout()
        export_btn = self._button("Экспорт")
        export_btn.setEnabled(self.on_export is not None)
        if self.on_export:
            export_btn.clicked.connect(self.on_export)
        actions.addWidget(export_btn)

        import_btn = self._button("Импорт")
        import_btn.setEnabled(self.on_import is not None)
        if self.on_import:
            import_btn.clicked.connect(self.on_import)
        actions.addWidget(import_btn)
        actions.addStretch()
        layout.addLayout(actions)
        return card

    def update_styles(self):
        colors = get_colors()
        self.setStyleSheet(
            f"background-color: {colors['bg']}; color: {colors['text']};"
        )

        for card in self.findChildren(QFrame, "adminCard"):
            card.setStyleSheet(self._card_style())
        for label in self.findChildren(QLabel, "adminTitle"):
            label.setStyleSheet(self._title_style())
        for label in self.findChildren(QLabel, "adminCardTitle"):
            label.setStyleSheet(self._card_title_style())
        for label in self.findChildren(QLabel, "adminMutedLabel"):
            label.setStyleSheet(self._muted_label_style())
        for label in self.findChildren(QLabel, "adminValueLabel"):
            label.setStyleSheet(self._value_label_style())
        for label in self.findChildren(QLabel, "adminNoteLabel"):
            label.setStyleSheet(self._note_label_style())
        for button in self.findChildren(QPushButton, "adminButton"):
            button.setStyleSheet(self._button_style())

        for widget in self.findChildren(QTableWidget):
            widget.style().unpolish(widget)
            widget.style().polish(widget)

    def _backup_database(self):
        source = get_db_path()
        if not source.exists():
            QMessageBox.warning(self, "Резервная копия", "Файл базы данных не найден")
            return

        default_name = f"medcrm_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Создать резервную копию",
            default_name,
            "SQLite DB (*.db)",
        )
        if not file_path:
            return

        try:
            shutil.copy2(source, Path(file_path))
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка резервной копии", str(exc))
            return
        QMessageBox.information(self, "Резервная копия", "Резервная копия создана")

    def _change_database_password(self):
        current_password, ok = QInputDialog.getText(
            self,
            "Смена пароля БД",
            "Введите текущий пароль базы:",
            QLineEdit.EchoMode.Password,
        )
        if not ok:
            return

        new_password, ok = QInputDialog.getText(
            self,
            "Смена пароля БД",
            "Введите новый пароль базы:",
            QLineEdit.EchoMode.Password,
        )
        if not ok:
            return

        repeat_password, ok = QInputDialog.getText(
            self,
            "Смена пароля БД",
            "Повторите новый пароль:",
            QLineEdit.EchoMode.Password,
        )
        if not ok:
            return
        if new_password != repeat_password:
            QMessageBox.warning(self, "Смена пароля БД", "Новые пароли не совпадают")
            return

        try:
            rekey_open_database(db, current_password, new_password)
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка смены пароля БД", str(exc))
            return

        QMessageBox.information(
            self,
            "Смена пароля БД",
            "Пароль базы данных изменен. При следующем запуске используйте новый пароль.",
        )
