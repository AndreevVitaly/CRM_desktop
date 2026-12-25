"""
PULSAR - Десктопная CRM для работы с отделениями
Главный файл запуска
"""

import sys
import traceback
from utils.app_version import get_app_version
from PyQt6.QtWidgets import QApplication, QMessageBox, QInputDialog, QLineEdit
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from models.db_models import init_db, db
from ui.login_window import LoginWindow
from ui.main_window import MainWindow
from ui.native_window_theme import apply_native_theme_to_app, install_native_theme_filter
from ui.styles import FONTS, configure_ui_scale, get_main_stylesheet
from utils.app_paths import get_db_path, migrate_legacy_app_data
from utils.crash_reporting import write_crash_report
from utils.db_encryption import (
    encrypt_existing_database,
    is_encrypted_database,
    is_plain_sqlite_database,
    is_sqlcipher_available,
)

app_state = {
    "login_window": None,
    "main_window": None,
}


def exception_hook(exctype, value, tb):
    """Глобальный обработчик исключений"""
    error_msg = "".join(traceback.format_exception(exctype, value, tb))
    try:
        if sys.stderr is not None:
            sys.stderr.write(f"Uncaught exception: {error_msg}\n")
            sys.stderr.flush()
    except Exception:
        pass
    report_result = write_crash_report(error_msg)

    if report_result.path:
        report_status = f"Отчёт сохранён:\n{report_result.path}"
        if report_result.errors:
            report_status += "\n\nОсновной путь был недоступен; использован резервный."
    else:
        report_status = (
            "Не удалось записать отчёт об ошибке. Скопируйте подробности из окна."
        )

    logging_details = "\n".join(report_result.errors)
    detailed_text = error_msg
    if logging_details:
        detailed_text += "\n\nОшибки записи журнала:\n" + logging_details

    # Показываем сообщение об ошибке
    try:
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Icon.Critical)
        msg.setWindowTitle("Ошибка")
        msg.setText(f"Произошла ошибка: {value}\n\n{report_status}")
        msg.setDetailedText(detailed_text)
        msg.exec()
    except Exception:
        # Последний шанс для сборок, запущенных из терминала или отладчика.
        try:
            sys.__stderr__.write(detailed_text + "\n" + report_status + "\n")
            sys.__stderr__.flush()
        except Exception:
            return


def main():
    """Точка входа в приложение"""

    # Устанавливаем глобальный обработчик исключений
    sys.excepthook = exception_hook

    # Создание приложения
    app = QApplication(sys.argv)
    app.setApplicationName("PULSAR")
    app.setApplicationVersion(get_app_version())
    app.setOrganizationName("PULSAR")
    configure_ui_scale(app.primaryScreen())

    # Установка шрифта и стилей с учетом размера экрана
    font = QFont("Segoe UI", FONTS["size_normal"])
    app.setFont(font)
    app.setStyle("Fusion")
    app.setStyleSheet(get_main_stylesheet())
    install_native_theme_filter(app)
    apply_native_theme_to_app(app)

    try:
        migrate_legacy_app_data()
    except Exception as exc:
        QMessageBox.critical(
            None,
            "Ошибка хранилища PULSAR",
            "Не удалось подготовить пользовательский каталог данных.\n\n"
            f"{exc}",
        )
        sys.exit(1)

    db_password = request_database_password()
    if db_password is None:
        sys.exit(0)

    db_path = get_db_path()
    if not prepare_database(db_path, db_password):
        sys.exit(1)

    # Инициализация БД
    init_db(str(db_path), db_password)

    # Окно входа
    login_window = LoginWindow()
    app_state["login_window"] = login_window
    login_window.login_successful.connect(
        lambda user: on_login_success(user, login_window)
    )
    login_window.show()
    apply_native_theme_to_app(app)

    sys.exit(app.exec())


def request_database_password() -> str | None:
    if not is_sqlcipher_available():
        QMessageBox.critical(
            None,
            "SQLCipher",
            "SQLCipher не установлен. Установите зависимости из requirements.txt.",
        )
        return None

    while True:
        password, ok = QInputDialog.getText(
            None,
            "Пароль базы данных",
            "Введите пароль базы данных PULSAR:",
            QLineEdit.EchoMode.Password,
        )
        if not ok:
            return None
        if password:
            return password
        QMessageBox.warning(None, "Пароль базы данных", "Пароль не может быть пустым")


def prepare_database(db_path, password: str) -> bool:
    if not db_path.exists():
        return True

    if is_encrypted_database(db_path, password):
        return True

    if is_plain_sqlite_database(db_path):
        reply = QMessageBox.question(
            None,
            "Шифрование базы данных",
            (
                "Текущая база medcrm.db еще не зашифрована.\n\n"
                "Зашифровать ее сейчас с введенным паролем?\n"
                "Перед заменой будет создана резервная копия."
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return False
        try:
            backup_path = encrypt_existing_database(db_path, password)
        except Exception as exc:
            QMessageBox.critical(None, "Ошибка шифрования базы", str(exc))
            return False
        QMessageBox.information(
            None,
            "База зашифрована",
            f"База данных зашифрована.\nРезервная копия: {backup_path}",
        )
        return True

    QMessageBox.critical(
        None,
        "Ошибка базы данных",
        "База не открывается. Возможно, введен неверный пароль.",
    )
    return False


def on_login_success(user, login_window):
    """Успешный вход"""
    login_window.close()

    # Главное окно
    main_window = MainWindow(user)
    app_state["main_window"] = main_window
    app_state["login_window"] = None
    main_window.showMaximized()  # Открываем на весь экран
    apply_native_theme_to_app()

    # Загрузка дашборда
    main_window._navigate("dashboard")


if __name__ == "__main__":
    main()

