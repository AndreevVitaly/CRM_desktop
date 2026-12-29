"""
Модели данных для PULSAR
Аналогично Django-моделям из CRM_Hospital
"""

import sqlite3
import hashlib
import os
import uuid as uuid_lib
from contextlib import contextmanager
from datetime import datetime, date
from typing import Optional, List, Any
from dataclasses import dataclass


# ============================================================================
# КОНСТАНТЫ
# ============================================================================

DEFAULT_DEPARTMENT_SEED = [
    ("therapy", "1 отделение"),
    ("cardiology", "2 отделение"),
    ("neurology", "3 отделение"),
    ("psychiatry", "4 отделение"),
]

PATIENT_TYPE_CHOICES = [
    ("adult", "Категория А"),
    ("child", "Категория Д"),
    ("undefined", "Категория К"),
]

GENDER_CHOICES = [
    ("M", "Мужской"),
    ("F", "Женский"),
]

FACILITY_TYPES = [
    ("hospital", "Больница"),
    ("sanatorium", "Санаторий"),
    ("daycare", "Дневной стационар"),
]

EVENT_TYPES = [
    ("meeting", "Совещание"),
    ("training", "Обучение"),
    ("inspection", "Проверка"),
    ("report", "Отчёт"),
    ("other", "Другое"),
]

INTERACTION_ACTIONS = [
    ("visit_created", "Создан визит"),
    ("visit_closed", "Закрыт визит"),
    ("note_add", "Добавлена заметка"),
    ("rx_add", "Назначение лекарства"),
    ("patient_update", "Обновлена информация о категории АА"),
    ("facility_update", "Обновлена информация о месте размещения"),
    ("plan_item_add", "Добавлен пункт плана"),
    ("plan_item_delete", "Удалён пункт плана"),
    ("plan_item_toggle", "Изменён статус пункта плана"),
]

DOCUMENT_CLASSIFICATION_CHOICES = [
    ("NS", "НС"),
    ("DSP", "ДСП"),
    ("S", "С"),
    ("SS", "СС"),
]

DOCUMENT_TYPE_PLAN = "plan_work"  # План работы с категорией АА
DOCUMENT_TYPE_MEETING = "meeting"  # Встреча

PLAN_TYPE_CHOICES = [
    ("INDIVIDUAL", "Индивидуальный план"),
    ("ANNUAL", "Годовой план"),
    ("QUARTERLY", "Квартальный план"),
    ("MONTHLY", "Месячный план"),
    ("GENERAL", "Общий план мероприятий"),
]
PLAN_STATUS_CHOICES = [
    ("DRAFT", "Черновик"),
    ("ACTIVE", "Действует"),
    ("COMPLETED", "Завершён"),
    ("ARCHIVED", "Архив"),
    ("CANCELLED", "Отменён"),
]


# ============================================================================
# БАЗА ДАННЫХ
# ============================================================================


class Database:
    _instance = None
    _connection = None
    _last_cursor = None  # Сохраняем последний курсор для lastrowid

    def __new__(cls, db_path: str = "medcrm.db", password: str = ""):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.db_path = db_path
            cls._instance.password = password
            cls._instance._transaction_depth = 0
            cls._instance._transaction_counter = 0
        elif cls._instance.db_path != db_path or cls._instance.password != password:
            if cls._connection is not None:
                cls._connection.close()
                cls._connection = None
                cls._last_cursor = None
            cls._instance.db_path = db_path
            cls._instance.password = password
            cls._instance._transaction_depth = 0
        return cls._instance

    @staticmethod
    def _pragma_quote(value: str) -> str:
        return "'" + value.replace("'", "''") + "'"

    def _connect_sqlcipher(self):
        try:
            import sqlcipher3
        except ImportError as exc:
            raise RuntimeError(
                "SQLCipher не установлен. Установите sqlcipher3 для защищенной базы."
            ) from exc

        conn = sqlcipher3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlcipher3.Row
        conn.execute(f"PRAGMA key = {self._pragma_quote(self.password)}")
        conn.execute("SELECT count(*) FROM sqlite_master")
        return conn

    def connect(self):
        if self._connection is None:
            if getattr(self, "password", ""):
                self._connection = self._connect_sqlcipher()
            else:
                self._connection = sqlite3.connect(
                    self.db_path, check_same_thread=False
                )
                self._connection.row_factory = sqlite3.Row
            try:
                self._create_tables()
                self._prepare_foreign_key_integrity()
            except Exception:
                self._connection.rollback()
                self._connection.close()
                self._connection = None
                raise
        return self._connection

    @staticmethod
    def _table_columns(cursor, table_name: str) -> set[str]:
        return {
            row[1]
            for row in cursor.execute(f"PRAGMA table_info({table_name})").fetchall()
        }

    def _migrate_legacy_patients(self, cursor):
        """Атомарно переводит старую таблицу ФИО на структуру с позывным."""
        columns = self._table_columns(cursor, "patients")
        if "first_name" not in columns:
            return

        required_columns = {
            "id",
            "first_name",
            "last_name",
            "middle_name",
            "birth_date",
            "gender",
            "patient_type",
            "department",
            "doctor_id",
            "facility_id",
            "phone",
            "document_id",
            "insurance_number",
            "employer",
            "address",
            "emergency_contact",
            "is_active",
            "created_at",
        }
        missing_columns = sorted(required_columns - columns)
        if missing_columns:
            raise RuntimeError(
                "Невозможно обновить старую таблицу patients: отсутствуют поля "
                + ", ".join(missing_columns)
            )

        savepoint = "migrate_legacy_patients"
        cursor.execute(f"SAVEPOINT {savepoint}")
        try:
            # Остаток неудачной попытки нельзя использовать: он может быть неполным.
            cursor.execute("DROP TABLE IF EXISTS patients_new")
            cursor.execute(
                """
                CREATE TABLE patients_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    uuid TEXT,
                    callsign TEXT NOT NULL,
                    personal_number TEXT,
                    birth_date DATE NOT NULL,
                    gender TEXT(1),
                    patient_type TEXT DEFAULT 'adult',
                    department TEXT,
                    doctor_id INTEGER,
                    facility_id INTEGER,
                    phone TEXT,
                    document_id TEXT,
                    insurance_number TEXT,
                    employer TEXT,
                    address TEXT,
                    emergency_contact TEXT,
                    is_active BOOLEAN DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (doctor_id) REFERENCES users(id),
                    FOREIGN KEY (facility_id) REFERENCES facilities(id)
                )
                """
            )
            source_count = cursor.execute(
                "SELECT COUNT(*) FROM patients"
            ).fetchone()[0]
            cursor.execute(
                """
                INSERT INTO patients_new
                (id, callsign, personal_number, birth_date, gender, patient_type,
                 department, doctor_id, facility_id, phone, document_id,
                 insurance_number, employer, address, emergency_contact, is_active,
                 created_at, updated_at)
                SELECT
                    id,
                    COALESCE(
                        NULLIF(TRIM(
                            COALESCE(last_name, '') || ' ' ||
                            COALESCE(first_name, '') || ' ' ||
                            COALESCE(middle_name, '')
                        ), ''),
                        'Категория АА'
                    ),
                    NULL,
                    birth_date, gender, patient_type, department, doctor_id,
                    facility_id, phone, document_id, insurance_number,
                    employer, address, emergency_contact, is_active, created_at,
                    created_at
                FROM patients
                """
            )
            target_count = cursor.execute(
                "SELECT COUNT(*) FROM patients_new"
            ).fetchone()[0]
            if target_count != source_count:
                raise RuntimeError(
                    "Проверка миграции patients не пройдена: "
                    f"ожидалось {source_count} строк, скопировано {target_count}"
                )

            cursor.execute("DROP TABLE patients")
            cursor.execute("ALTER TABLE patients_new RENAME TO patients")
            cursor.execute(f"RELEASE SAVEPOINT {savepoint}")
        except Exception as exc:
            cursor.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
            cursor.execute(f"RELEASE SAVEPOINT {savepoint}")
            raise RuntimeError(
                "Не удалось безопасно обновить таблицу patients. "
                "Исходная таблица сохранена."
            ) from exc

    def _ensure_table_columns(self, cursor, table_name: str, column_definitions):
        """Атомарно добавляет отсутствующие колонки и проверяет итоговую схему."""
        columns = self._table_columns(cursor, table_name)
        missing = [
            (name, definition)
            for name, definition in column_definitions
            if name not in columns
        ]
        if not missing:
            return

        savepoint = f"migrate_{table_name}_columns"
        cursor.execute(f"SAVEPOINT {savepoint}")
        try:
            for column_name, column_definition in missing:
                cursor.execute(
                    f"ALTER TABLE {table_name} "
                    f"ADD COLUMN {column_name} {column_definition}"
                )

            migrated_columns = self._table_columns(cursor, table_name)
            still_missing = [
                name for name, _ in column_definitions if name not in migrated_columns
            ]
            if still_missing:
                raise RuntimeError(
                    f"После миграции {table_name} отсутствуют поля: "
                    + ", ".join(still_missing)
                )
            cursor.execute(f"RELEASE SAVEPOINT {savepoint}")
        except Exception as exc:
            try:
                cursor.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
                cursor.execute(f"RELEASE SAVEPOINT {savepoint}")
            except Exception as rollback_exc:
                raise RuntimeError(
                    f"Ошибка миграции таблицы {table_name}; также не удалось "
                    f"выполнить откат: {rollback_exc}. Исходная ошибка: {exc}"
                ) from exc
            raise RuntimeError(
                f"Не удалось безопасно обновить структуру таблицы {table_name}. "
                f"Поля: {', '.join(name for name, _ in missing)}. "
                f"Изменения схемы отменены. Причина: {exc}"
            ) from exc

    @staticmethod
    def _quote_identifier(value: str) -> str:
        return '"' + value.replace('"', '""') + '"'

    def _repair_nullable_foreign_keys(self, cursor) -> int:
        """Заменяет недействительные необязательные ссылки на NULL."""
        repaired = 0
        tables = cursor.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        for table_row in tables:
            table_name = table_row[0]
            table_sql = self._quote_identifier(table_name)
            column_info = {
                row[1]: row
                for row in cursor.execute(
                    f"PRAGMA table_info({table_sql})"
                ).fetchall()
            }
            foreign_keys = cursor.execute(
                f"PRAGMA foreign_key_list({table_sql})"
            ).fetchall()
            for foreign_key in foreign_keys:
                parent_table = foreign_key[2]
                column_name = foreign_key[3]
                parent_column = foreign_key[4]
                if column_info[column_name][3]:
                    continue

                column_sql = self._quote_identifier(column_name)
                parent_table_sql = self._quote_identifier(parent_table)
                parent_column_sql = self._quote_identifier(parent_column)
                cursor.execute(
                    f"""
                    UPDATE {table_sql}
                    SET {column_sql} = NULL
                    WHERE {column_sql} IS NOT NULL
                      AND (
                          {column_sql} = 0
                          OR NOT EXISTS (
                              SELECT 1 FROM {parent_table_sql} AS parent
                              WHERE parent.{parent_column_sql} = {table_sql}.{column_sql}
                          )
                      )
                    """
                )
                repaired += max(cursor.rowcount, 0)
        return repaired

    @staticmethod
    def _repair_required_foreign_keys(cursor) -> int:
        """Восстанавливает обязательные ссылки из связанных записей и пользователей."""
        repair_statements = (
            """
            UPDATE documents
            SET patient_id = (
                SELECT e.patient_id FROM encounters e
                JOIN patients p ON p.id = e.patient_id
                WHERE e.document_id = documents.id
                LIMIT 1
            )
            WHERE (patient_id = 0 OR NOT EXISTS (
                SELECT 1 FROM patients p WHERE p.id = documents.patient_id
            ))
              AND EXISTS (
                SELECT 1 FROM encounters e
                JOIN patients p ON p.id = e.patient_id
                WHERE e.document_id = documents.id
            )
            """,
            """
            UPDATE encounters
            SET patient_id = (
                SELECT d.patient_id FROM documents d
                JOIN patients p ON p.id = d.patient_id
                WHERE d.id = encounters.document_id
            )
            WHERE (patient_id = 0 OR NOT EXISTS (
                SELECT 1 FROM patients p WHERE p.id = encounters.patient_id
            ))
              AND EXISTS (
                SELECT 1 FROM documents d
                JOIN patients p ON p.id = d.patient_id
                WHERE d.id = encounters.document_id
            )
            """,
            """
            UPDATE encounters
            SET doctor_id = COALESCE(
                (
                    SELECT d.author_id FROM documents d
                    JOIN users u ON u.id = d.author_id
                    WHERE d.id = encounters.document_id
                ),
                (
                    SELECT p.doctor_id FROM patients p
                    JOIN users u ON u.id = p.doctor_id
                    WHERE p.id = encounters.patient_id
                ),
                (
                    SELECT u.id FROM users u
                    ORDER BY
                        CASE WHEN u.is_active = 1 THEN 0 ELSE 1 END,
                        CASE u.role
                            WHEN 'DOC' THEN 0
                            WHEN 'LEAD' THEN 1
                            WHEN 'ADMIN' THEN 2
                            ELSE 3
                        END,
                        u.id
                    LIMIT 1
                )
            )
            WHERE (doctor_id = 0 OR NOT EXISTS (
                SELECT 1 FROM users u WHERE u.id = encounters.doctor_id
            ))
              AND COALESCE(
                (
                    SELECT d.author_id FROM documents d
                    JOIN users u ON u.id = d.author_id
                    WHERE d.id = encounters.document_id
                ),
                (
                    SELECT p.doctor_id FROM patients p
                    JOIN users u ON u.id = p.doctor_id
                    WHERE p.id = encounters.patient_id
                ),
                (
                    SELECT u.id FROM users u
                    ORDER BY
                        CASE WHEN u.is_active = 1 THEN 0 ELSE 1 END,
                        CASE u.role
                            WHEN 'DOC' THEN 0
                            WHEN 'LEAD' THEN 1
                            WHEN 'ADMIN' THEN 2
                            ELSE 3
                        END,
                        u.id
                    LIMIT 1
                )
              ) IS NOT NULL
            """,
            """
            UPDATE documents
            SET author_id = (
                SELECT e.doctor_id FROM encounters e
                JOIN users u ON u.id = e.doctor_id
                WHERE e.document_id = documents.id
                LIMIT 1
            )
            WHERE (author_id = 0 OR NOT EXISTS (
                SELECT 1 FROM users u WHERE u.id = documents.author_id
            ))
              AND EXISTS (
                SELECT 1 FROM encounters e
                JOIN users u ON u.id = e.doctor_id
                WHERE e.document_id = documents.id
            )
            """,
            """
            UPDATE notes
            SET author_id = (
                SELECT e.doctor_id FROM encounters e
                JOIN users u ON u.id = e.doctor_id
                WHERE e.id = notes.encounter_id
            )
            WHERE (author_id = 0 OR NOT EXISTS (
                SELECT 1 FROM users u WHERE u.id = notes.author_id
            ))
              AND EXISTS (
                SELECT 1 FROM encounters e
                JOIN users u ON u.id = e.doctor_id
                WHERE e.id = notes.encounter_id
            )
            """,
            """
            UPDATE patient_meeting_schedule
            SET doctor_id = COALESCE(
                (
                    SELECT p.doctor_id FROM patients p
                    JOIN users u ON u.id = p.doctor_id
                    WHERE p.id = patient_meeting_schedule.patient_id
                ),
                (
                    SELECT created_by_id FROM patient_meeting_schedule source
                    JOIN users u ON u.id = source.created_by_id
                    WHERE source.id = patient_meeting_schedule.id
                )
            )
            WHERE (doctor_id = 0 OR NOT EXISTS (
                SELECT 1 FROM users u
                WHERE u.id = patient_meeting_schedule.doctor_id
            ))
              AND COALESCE(
                (SELECT p.doctor_id FROM patients p
                 JOIN users u ON u.id = p.doctor_id
                 WHERE p.id = patient_meeting_schedule.patient_id),
                (SELECT source.created_by_id FROM patient_meeting_schedule source
                 JOIN users u ON u.id = source.created_by_id
                 WHERE source.id = patient_meeting_schedule.id)
              ) IS NOT NULL
            """,
            """
            UPDATE treatment_plan_items
            SET patient_id = (
                SELECT d.patient_id FROM documents d
                JOIN patients p ON p.id = d.patient_id
                WHERE d.id = treatment_plan_items.plan_document_id
            )
            WHERE (patient_id = 0 OR NOT EXISTS (
                SELECT 1 FROM patients p
                WHERE p.id = treatment_plan_items.patient_id
            ))
              AND EXISTS (
                SELECT 1 FROM documents d
                JOIN patients p ON p.id = d.patient_id
                WHERE d.id = treatment_plan_items.plan_document_id
            )
            """,
            """
            DELETE FROM model_record_patients
            WHERE NOT EXISTS (
                SELECT 1 FROM model_records m
                WHERE m.id = model_record_patients.model_record_id
            )
               OR NOT EXISTS (
                SELECT 1 FROM patients p
                WHERE p.id = model_record_patients.patient_id
            )
            """,
        )
        repaired = 0
        # Два прохода разрешают взаимные ссылки documents ↔ encounters.
        for _ in range(2):
            for statement in repair_statements:
                cursor.execute(statement)
                repaired += max(cursor.rowcount, 0)
        return repaired

    @staticmethod
    def _foreign_key_violations(cursor):
        return cursor.execute("PRAGMA foreign_key_check").fetchall()

    @staticmethod
    def _format_foreign_key_violations(violations, limit: int = 12) -> str:
        lines = []
        for row in violations[:limit]:
            lines.append(
                f"таблица {row[0]}, строка {row[1]}, родитель {row[2]}, связь {row[3]}"
            )
        if len(violations) > limit:
            lines.append(f"...и ещё {len(violations) - limit}")
        return "; ".join(lines)

    def _prepare_foreign_key_integrity(self):
        """Исправляет безопасные нарушения и включает контроль внешних ключей."""
        cursor = self._connection.cursor()
        self._repair_interrupted_document_migration(cursor)
        nullable_repairs = self._repair_nullable_foreign_keys(cursor)
        required_repairs = self._repair_required_foreign_keys(cursor)
        violations = self._foreign_key_violations(cursor)
        if violations:
            details = self._format_foreign_key_violations(violations)
            raise RuntimeError(
                "В базе данных обнаружены несогласованные связи. "
                "Автоматическое исправление неоднозначных записей остановлено. "
                + details
            )

        self._connection.commit()
        self._connection.execute("PRAGMA foreign_keys = ON")
        enabled = self._connection.execute("PRAGMA foreign_keys").fetchone()[0]
        if enabled != 1:
            raise RuntimeError("Не удалось включить контроль внешних ключей SQLite")

        if nullable_repairs or required_repairs:
            print(
                "Исправлены связи базы данных: "
                f"необязательные — {nullable_repairs}, обязательные — {required_repairs}",
                flush=True,
            )

    def _repair_interrupted_document_migration(self, cursor):
        """Исправляет ссылки, оставшиеся после прерванного переименования documents."""
        stale_refs = cursor.execute(
            "SELECT name, sql FROM sqlite_master "
            "WHERE type = 'table' AND sql LIKE '%documents__old%'"
        ).fetchall()
        documents_sql = cursor.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'documents'"
        ).fetchone()
        if not stale_refs and not (documents_sql and documents_sql[0] and "patient_id INTEGER NOT NULL" in documents_sql[0]):
            return

        # writable_schema здесь меняет только имя родительской таблицы во
        # внешних ключах и допускает NULL в поле категории шаблонного документа.
        cursor.execute("PRAGMA writable_schema = ON")
        try:
            cursor.execute(
                "UPDATE sqlite_master SET sql = replace(sql, 'documents__old', 'documents') "
                "WHERE type = 'table' AND sql LIKE '%documents__old%'"
            )
            cursor.execute(
                "UPDATE sqlite_master SET sql = replace(sql, 'patient_id INTEGER NOT NULL', 'patient_id INTEGER') "
                "WHERE type = 'table' AND name = 'documents'"
            )
        finally:
            cursor.execute("PRAGMA writable_schema = OFF")
        schema_version = cursor.execute("PRAGMA schema_version").fetchone()[0]
        cursor.execute(f"PRAGMA schema_version = {schema_version + 1}")
        integrity = cursor.execute("PRAGMA integrity_check").fetchall()
        if integrity and integrity[0][0] != "ok":
            raise RuntimeError(f"Схема базы после восстановления некорректна: {integrity[0][0]}")

    def _create_tables(self):
        cursor = self._connection.cursor()

        # Таблица пользователей
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                first_name TEXT,
                last_name TEXT,
                middle_name TEXT DEFAULT '',
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'REG',
                department TEXT,
                is_active BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS departments (
                code TEXT PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                is_active BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """
        )

        for code, name in DEFAULT_DEPARTMENT_SEED:
            cursor.execute(
                """
                INSERT OR IGNORE INTO departments (code, name, is_active)
                VALUES (?, ?, 1)
            """,
                (code, name),
            )
            cursor.execute(
                """
                UPDATE departments
                SET name = ?
                WHERE code = ? AND name != ?
            """,
                (name, code, name),
            )

        # Таблица мест размещения
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS facilities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                type TEXT,
                address TEXT
            )
        """
        )

        # Таблица категорий АА
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS patients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT,
                callsign TEXT NOT NULL,
                personal_number TEXT,
                birth_date DATE NOT NULL,
                gender TEXT(1),
                patient_type TEXT DEFAULT 'adult',
                department TEXT,
                doctor_id INTEGER,
                facility_id INTEGER,
                phone TEXT,
                document_id TEXT,
                insurance_number TEXT,
                employer TEXT,
                address TEXT,
                emergency_contact TEXT,
                is_active BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (doctor_id) REFERENCES users(id),
                FOREIGN KEY (facility_id) REFERENCES facilities(id)
            )
        """
        )

        # Таблица модели угроз и наличия категорий АА
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS model_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                threat TEXT NOT NULL,
                required_aa_count INTEGER NOT NULL DEFAULT 0,
                required_a_count INTEGER NOT NULL DEFAULT 0,
                required_d_count INTEGER NOT NULL DEFAULT 0,
                required_k_count INTEGER NOT NULL DEFAULT 0,
                patient_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (patient_id) REFERENCES patients(id)
            )
        """
        )

        model_count_columns = [
            ("required_a_count", "INTEGER NOT NULL DEFAULT 0"),
            ("required_d_count", "INTEGER NOT NULL DEFAULT 0"),
            ("required_k_count", "INTEGER NOT NULL DEFAULT 0"),
        ]
        existing_model_columns = self._table_columns(cursor, "model_records")
        model_count_columns_added = any(
            name not in existing_model_columns for name, _ in model_count_columns
        )
        self._ensure_table_columns(cursor, "model_records", model_count_columns)
        if model_count_columns_added:
            cursor.execute(
                """
                UPDATE model_records
                SET required_a_count = required_aa_count
                WHERE required_a_count = 0
                  AND required_d_count = 0
                  AND required_k_count = 0
                """
            )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS model_record_patients (
                model_record_id INTEGER NOT NULL,
                patient_id INTEGER NOT NULL,
                PRIMARY KEY (model_record_id, patient_id),
                FOREIGN KEY (model_record_id) REFERENCES model_records(id) ON DELETE CASCADE,
                FOREIGN KEY (patient_id) REFERENCES patients(id)
            )
        """
        )
        # Перенос ранее сохранённого одиночного значения «Наличие АА».
        cursor.execute(
            """
            INSERT OR IGNORE INTO model_record_patients (model_record_id, patient_id)
            SELECT id, patient_id FROM model_records WHERE patient_id IS NOT NULL
        """
        )

        # Таблица визитов (Encounters)
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS encounters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT,
                patient_id INTEGER NOT NULL,
                doctor_id INTEGER NOT NULL,
                started_at TIMESTAMP NOT NULL,
                finished_at TIMESTAMP,
                reason TEXT,
                status TEXT DEFAULT 'PLANNED',
                treatment_plan_item_id INTEGER,
                document_id INTEGER,
                group_id INTEGER,
                meeting_result TEXT,
                patient_info TEXT,
                meeting_description TEXT,
                information_relevance TEXT,
                information_importance TEXT,
                information_timeliness TEXT,
                information_completeness TEXT,
                information_novelty TEXT,
                information_reliability TEXT,
                patient_tasks TEXT,
                patient_measures TEXT,
                general_measures TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (patient_id) REFERENCES patients(id),
                FOREIGN KEY (doctor_id) REFERENCES users(id),
                FOREIGN KEY (document_id) REFERENCES documents(id),
                FOREIGN KEY (group_id) REFERENCES encounter_groups(id)
            )
        """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS encounter_groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT UNIQUE,
                name TEXT NOT NULL,
                category TEXT DEFAULT 'personal',
                description TEXT,
                created_by_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (created_by_id) REFERENCES users(id)
            )
        """
        )

        # Миграция: добавление новых полей для encounters
        encounter_new_columns = [
            ("uuid", "TEXT"),
            ("document_id", "INTEGER"),
            ("group_id", "INTEGER"),
            ("meeting_result", "TEXT"),
            ("patient_info", "TEXT"),
            ("meeting_description", "TEXT"),
            ("information_relevance", "TEXT"),
            ("information_importance", "TEXT"),
            ("information_timeliness", "TEXT"),
            ("information_completeness", "TEXT"),
            ("information_novelty", "TEXT"),
            ("information_reliability", "TEXT"),
            ("patient_tasks", "TEXT"),
            ("patient_measures", "TEXT"),
            ("general_measures", "TEXT"),
            ("updated_at", "TIMESTAMP"),
        ]
        self._ensure_table_columns(cursor, "encounters", encounter_new_columns)

        required_encounter_columns = {
            "id",
            "uuid",
            "patient_id",
            "doctor_id",
            "started_at",
            "finished_at",
            "reason",
            "status",
            "treatment_plan_item_id",
            *(name for name, _ in encounter_new_columns),
        }
        missing_encounter_columns = sorted(
            required_encounter_columns - self._table_columns(cursor, "encounters")
        )
        if missing_encounter_columns:
            raise RuntimeError(
                "Таблица encounters имеет несовместимую структуру. Отсутствуют поля: "
                + ", ".join(missing_encounter_columns)
            )

        # Таблица информаторов встречи (Encounter Informants)
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS encounter_informants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                encounter_id INTEGER NOT NULL,
                position TEXT,
                full_name TEXT,
                birth_date DATE,
                workplace TEXT,
                info_essence TEXT,
                measures_taken TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (encounter_id) REFERENCES encounters(id)
            )
        """
        )

        # Таблица таблицы КМ (KM Records)
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS km_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT,
                callsign TEXT NOT NULL,
                personal_number TEXT,
                document_number TEXT,
                position TEXT,
                full_name TEXT,
                birth_date DATE,
                workplace TEXT,
                info_essence TEXT,
                measures_taken TEXT,
                encounter_id INTEGER,
                document_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (encounter_id) REFERENCES encounters(id),
                FOREIGN KEY (document_id) REFERENCES documents(id)
            )
        """
        )

        # Таблица заметок
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                encounter_id INTEGER NOT NULL,
                author_id INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                text TEXT NOT NULL,
                FOREIGN KEY (encounter_id) REFERENCES encounters(id),
                FOREIGN KEY (author_id) REFERENCES users(id)
            )
        """
        )

        # Таблица диагнозов
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS diagnoses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                encounter_id INTEGER NOT NULL,
                code TEXT NOT NULL,
                description TEXT NOT NULL,
                FOREIGN KEY (encounter_id) REFERENCES encounters(id)
            )
        """
        )

        # Таблица назначений
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS prescriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                encounter_id INTEGER NOT NULL,
                medication TEXT NOT NULL,
                dosage TEXT NOT NULL,
                frequency TEXT NOT NULL,
                duration_days INTEGER DEFAULT 1,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (encounter_id) REFERENCES encounters(id)
            )
        """
        )

        # Таблица вложений
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS attachments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                encounter_id INTEGER NOT NULL,
                file_path TEXT NOT NULL,
                title TEXT,
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (encounter_id) REFERENCES encounters(id)
            )
        """
        )

        # Таблица пунктов плана лечения
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS treatment_plan_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT,
                patient_id INTEGER NOT NULL,
                order_num INTEGER DEFAULT 1,
                event TEXT NOT NULL,
                due_date DATE,
                is_completed BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (patient_id) REFERENCES patients(id)
            )
        """
        )

        # Миграция: добавление колонки plan_document_id
        self._ensure_table_columns(
            cursor, "treatment_plan_items", [("plan_document_id", "INTEGER"), ("plan_id", "INTEGER")]
        )

        # Таблица взаимодействий
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS patient_interactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id INTEGER NOT NULL,
                user_id INTEGER,
                action TEXT NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (patient_id) REFERENCES patients(id),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """
        )

        # Таблица мероприятий
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                event_type TEXT DEFAULT 'other',
                event_date DATE NOT NULL,
                event_time TIME,
                department TEXT,
                responsible_id INTEGER,
                is_completed BOOLEAN DEFAULT 0,
                year INTEGER,
                meeting_document_id INTEGER,
                report_position_text TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                created_by_id INTEGER,
                FOREIGN KEY (responsible_id) REFERENCES users(id),
                FOREIGN KEY (created_by_id) REFERENCES users(id),
                FOREIGN KEY (meeting_document_id) REFERENCES documents(id)
            )
        """
        )

        # Миграция: добавляем колонку year, если её нет
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS patient_meeting_schedule (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT UNIQUE,
                patient_id INTEGER NOT NULL,
                doctor_id INTEGER NOT NULL,
                meeting_date DATE NOT NULL,
                status TEXT NOT NULL DEFAULT 'PLANNED',
                comment TEXT,
                created_by_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (patient_id) REFERENCES patients(id),
                FOREIGN KEY (doctor_id) REFERENCES users(id),
                FOREIGN KEY (created_by_id) REFERENCES users(id),
                UNIQUE(patient_id, doctor_id, meeting_date)
            )
        """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS document_templates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                formats TEXT NOT NULL DEFAULT 'WORD, EXCEL',
                created_by_id INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (created_by_id) REFERENCES users(id)
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS document_source_fields (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_key TEXT NOT NULL UNIQUE,
                entity_key TEXT NOT NULL DEFAULT '',
                table_name TEXT NOT NULL DEFAULT '',
                column_name TEXT NOT NULL DEFAULT '',
                display_name TEXT NOT NULL,
                value_type TEXT NOT NULL DEFAULT 'text',
                is_manual INTEGER NOT NULL DEFAULT 0,
                enabled INTEGER NOT NULL DEFAULT 1,
                sort_order INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS document_source_relations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                relation_key TEXT NOT NULL UNIQUE,
                parent_entity TEXT NOT NULL,
                child_entity TEXT NOT NULL,
                parent_attribute TEXT NOT NULL,
                child_attribute TEXT NOT NULL,
                display_name TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS document_template_fields (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                template_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                field_type TEXT NOT NULL DEFAULT 'text',
                order_num INTEGER NOT NULL DEFAULT 1,
                required INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (template_id) REFERENCES document_templates(id) ON DELETE CASCADE
            )
            """
        )
        self._ensure_table_columns(
            cursor,
            "document_template_fields",
            [("source_key", "TEXT DEFAULT ''"), ("source_field_id", "INTEGER")],
        )
        self._ensure_table_columns(
            cursor,
            "document_templates",
            [
                ("layout_json", "TEXT DEFAULT ''"),
                ("data_tree_json", "TEXT DEFAULT ''"),
                ("version", "INTEGER NOT NULL DEFAULT 1"),
            ],
        )

        self._ensure_table_columns(
            cursor,
            "events",
            [
                ("year", "INTEGER"),
                ("meeting_document_id", "INTEGER"),
                ("report_position_text", "TEXT"),
            ],
        )

        # Заполняем year из event_date для старых записей
        cursor.execute(
            """
            UPDATE events SET year = CAST(strftime('%Y', event_date) AS INTEGER)
            WHERE year IS NULL
        """
        )

        # Миграция категорий АА: замена first_name/last_name/middle_name на callsign.
        self._migrate_legacy_patients(cursor)

        # Миграция: добавление новых полей для документов категории АА
        new_columns = [
            ("study_case_number", "TEXT DEFAULT ''"),
            ("study_sheet_numbers", "TEXT DEFAULT ''"),
            ("admission_report_number", "TEXT DEFAULT ''"),
            ("admission_report_date", "DATE"),
            ("admission_sanction_date", "DATE"),
            ("arrival_report_number", "TEXT DEFAULT ''"),
            ("arrival_report_date", "DATE"),
            ("arrival_sanction_date", "DATE"),
        ]

        self._ensure_table_columns(cursor, "patients", new_columns)

        # Таблица документов
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT,
                patient_id INTEGER,
                classification TEXT NOT NULL DEFAULT 'NS',
                doc_date DATE NOT NULL,
                author_id INTEGER NOT NULL,
                doc_type TEXT NOT NULL,
                summary TEXT,
                content TEXT,
                location TEXT,
                patient_personal_number TEXT,
                doc_number TEXT,
                encounter_id INTEGER,
                group_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (patient_id) REFERENCES patients(id),
                FOREIGN KEY (author_id) REFERENCES users(id),
                FOREIGN KEY (encounter_id) REFERENCES encounters(id),
                FOREIGN KEY (group_id) REFERENCES encounter_groups(id)
            )
        """
        )

        # Миграция: добавление колонок документов
        doc_new_columns = [
            ("doc_number", "TEXT"),
            ("encounter_id", "INTEGER"),
            ("group_id", "INTEGER"),
            ("template_id", "INTEGER"),
            ("template_values", "TEXT"),
            ("template_version", "INTEGER"),
            ("template_snapshot", "TEXT"),
            ("content", "TEXT"),
        ]
        self._ensure_table_columns(cursor, "documents", doc_new_columns)
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS document_template_values (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                template_field_id INTEGER,
                field_key TEXT NOT NULL DEFAULT '',
                field_label TEXT NOT NULL DEFAULT '',
                value TEXT NOT NULL DEFAULT '',
                source_entity TEXT NOT NULL DEFAULT '',
                source_record_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(document_id, template_field_id),
                FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
                FOREIGN KEY (template_field_id) REFERENCES document_template_fields(id) ON DELETE SET NULL
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT UNIQUE NOT NULL,
                patient_id INTEGER NOT NULL,
                author_id INTEGER NOT NULL,
                plan_type TEXT NOT NULL DEFAULT 'INDIVIDUAL',
                title TEXT NOT NULL,
                description TEXT,
                period_type TEXT NOT NULL DEFAULT 'YEAR',
                period_year INTEGER,
                period_start DATE,
                period_end DATE,
                status TEXT NOT NULL DEFAULT 'DRAFT',
                approved_by_id INTEGER,
                approved_at TIMESTAMP,
                document_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (patient_id) REFERENCES patients(id),
                FOREIGN KEY (author_id) REFERENCES users(id),
                FOREIGN KEY (approved_by_id) REFERENCES users(id),
                FOREIGN KEY (document_id) REFERENCES documents(id)
            )
            """
        )
        self._migrate_plans_from_documents(cursor)
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS event_report_positions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT UNIQUE,
                event_id INTEGER NOT NULL,
                document_id INTEGER,
                text TEXT,
                order_num INTEGER DEFAULT 0,
                created_by_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (event_id) REFERENCES events(id),
                FOREIGN KEY (document_id) REFERENCES documents(id),
                FOREIGN KEY (created_by_id) REFERENCES users(id)
            )
        """
        )

        cursor.execute(
            """
            INSERT INTO event_report_positions
            (uuid, event_id, document_id, text, order_num, created_at, updated_at)
            SELECT lower(hex(randomblob(4))) || '-' || lower(hex(randomblob(2))) || '-4' ||
                   substr(lower(hex(randomblob(2))), 2) || '-' ||
                   substr('89ab', abs(random()) % 4 + 1, 1) ||
                   substr(lower(hex(randomblob(2))), 2) || '-' ||
                   lower(hex(randomblob(6))),
                   e.id,
                   e.meeting_document_id,
                   NULLIF(e.report_position_text, ''),
                   1,
                   COALESCE(e.created_at, CURRENT_TIMESTAMP),
                   CURRENT_TIMESTAMP
            FROM events e
            WHERE (e.meeting_document_id IS NOT NULL OR NULLIF(e.report_position_text, '') IS NOT NULL)
              AND NOT EXISTS (
                  SELECT 1 FROM event_report_positions rp WHERE rp.event_id = e.id
              )
        """
        )

        # Таблица кэша статистики
        sync_columns = {
            "patients": [("uuid", "TEXT"), ("updated_at", "TIMESTAMP")],
            "encounters": [("uuid", "TEXT"), ("updated_at", "TIMESTAMP")],
            "encounter_groups": [("uuid", "TEXT"), ("updated_at", "TIMESTAMP")],
            "documents": [("uuid", "TEXT"), ("updated_at", "TIMESTAMP")],
            "treatment_plan_items": [("uuid", "TEXT")],
            "km_records": [("uuid", "TEXT"), ("updated_at", "TIMESTAMP")],
        }
        for table_name, columns in sync_columns.items():
            self._ensure_table_columns(cursor, table_name, columns)

        for table_name in sync_columns:
            rows = cursor.execute(
                f"SELECT id FROM {table_name} WHERE uuid IS NULL OR uuid = ''"
            ).fetchall()
            for row in rows:
                cursor.execute(
                    f"UPDATE {table_name} SET uuid = ? WHERE id = ?",
                    (str(uuid_lib.uuid4()), row["id"]),
                )

        for table_name in ("patients", "encounters", "encounter_groups", "documents", "km_records"):
            cursor.execute(
                f"""
                UPDATE {table_name}
                SET updated_at = COALESCE(updated_at, CURRENT_TIMESTAMP)
                WHERE updated_at IS NULL OR updated_at = ''
                """
            )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS stats_cache (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                metric TEXT NOT NULL,
                department TEXT NOT NULL DEFAULT '',
                month INTEGER NOT NULL,
                year INTEGER NOT NULL,
                value INTEGER NOT NULL DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(metric, department, month, year)
            )
        """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS import_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                imported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                imported_by_id INTEGER,
                package_author TEXT,
                package_role TEXT,
                package_exported_at TEXT,
                package_path TEXT,
                summary_json TEXT,
                FOREIGN KEY (imported_by_id) REFERENCES users(id)
            )
        """
        )

        self._remove_email_columns(cursor)
        self._connection.commit()

    def _migrate_plans_from_documents(self, cursor):
        """Переносит существующие документы-планы в единую таблицу plans."""
        cursor.execute(
            """
            INSERT INTO plans (
                uuid, patient_id, author_id, plan_type, title, description,
                period_type, period_year, period_start, status, document_id,
                created_at, updated_at
            )
            SELECT
                d.uuid, d.patient_id, d.author_id, 'INDIVIDUAL',
                COALESCE(NULLIF(d.summary, ''), 'План работы'), d.location,
                'YEAR', CAST(strftime('%Y', d.doc_date) AS INTEGER), d.doc_date,
                'ACTIVE', d.id, d.created_at, d.updated_at
            FROM documents d
            WHERE d.doc_type = ?
              AND NOT EXISTS (
                  SELECT 1 FROM plans p WHERE p.document_id = d.id OR p.uuid = d.uuid
              )
            """,
            (DOCUMENT_TYPE_PLAN,),
        )
        cursor.execute(
            """
            UPDATE treatment_plan_items
            SET plan_id = (
                SELECT p.id FROM plans p WHERE p.document_id = treatment_plan_items.plan_document_id
            )
            WHERE plan_id IS NULL AND plan_document_id IS NOT NULL
            """
        )

    def _remove_email_columns(self, cursor):
        """Удаляет устаревшие столбцы email из существующей базы атомарно."""
        tables = [row[0] for row in cursor.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()]
        cursor.execute("SAVEPOINT remove_email_columns")
        try:
            for table in tables:
                table_sql = self._quote_identifier(table)
                columns = cursor.execute(f"PRAGMA table_info({table_sql})").fetchall()
                for column in columns:
                    if column[1].lower() == "email":
                        column_sql = self._quote_identifier(column[1])
                        cursor.execute(f"ALTER TABLE {table_sql} DROP COLUMN {column_sql}")
            cursor.execute("RELEASE SAVEPOINT remove_email_columns")
        except Exception:
            cursor.execute("ROLLBACK TO SAVEPOINT remove_email_columns")
            cursor.execute("RELEASE SAVEPOINT remove_email_columns")
            raise

    def execute(self, query: str, params: tuple = ()) -> sqlite3.Cursor:
        conn = self.connect()
        cursor = conn.cursor()
        cursor.execute(query, params)
        self._last_cursor = cursor  # Сохраняем курсор для lastrowid
        return cursor

    @contextmanager
    def transaction(self):
        """Объединяет несколько модельных операций в одну атомарную транзакцию."""
        connection = self.connect()
        self._transaction_counter += 1
        savepoint = f"pulsar_transaction_{self._transaction_counter}"
        connection.execute(f"SAVEPOINT {savepoint}")
        self._transaction_depth += 1
        try:
            yield connection
        except Exception:
            connection.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
            connection.execute(f"RELEASE SAVEPOINT {savepoint}")
            raise
        else:
            connection.execute(f"RELEASE SAVEPOINT {savepoint}")
        finally:
            self._transaction_depth -= 1

    def commit(self):
        if self._connection and self._transaction_depth == 0:
            self._connection.commit()

    def fetchone(self, query: str, params: tuple = ()) -> Optional[sqlite3.Row]:
        cursor = self.execute(query, params)
        return cursor.fetchone()

    def fetchall(self, query: str, params: tuple = ()) -> List[sqlite3.Row]:
        cursor = self.execute(query, params)
        return cursor.fetchall()

    def lastrowid(self) -> int:
        if self._connection and self._last_cursor:
            return self._last_cursor.lastrowid or 0
        return 0


# Глобальный экземпляр БД
db = Database()


# ============================================================================
# УТИЛИТЫ
# ============================================================================


def hash_password(password: str) -> str:
    """Хеширование пароля с солью"""
    salt = os.urandom(16).hex()
    password_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt.encode(), 100000
    ).hex()
    return f"{salt}${password_hash}"


def verify_password(password: str, password_hash: str) -> bool:
    """Проверка пароля"""
    try:
        salt, stored_hash = password_hash.split("$")
        new_hash = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), salt.encode(), 100000
        ).hex()
        return new_hash == stored_hash
    except:
        return False


def calculate_age(birth_date: date) -> int:
    """Расчёт возраста в полных годах"""
    today = date.today()
    age = today.year - birth_date.year
    if (today.month, today.day) < (birth_date.month, birth_date.day):
        age -= 1
    return age


def is_child(birth_date: date) -> bool:
    """Проверка, является ли категория АА несовершеннолетней"""
    return calculate_age(birth_date) < 18


# ============================================================================
# МОДЕЛИ
# ============================================================================


@dataclass
class User:
    id: Optional[int] = None
    username: str = ""
    first_name: str = ""
    last_name: str = ""
    middle_name: str = ""
    password_hash: str = ""
    role: str = "REG"
    department: Optional[str] = None
    is_active: bool = True
    created_at: Optional[datetime] = None

    # Роли
    ROLE_ADMIN = "ADMIN"
    ROLE_REGISTRAR = "REG"
    ROLE_LEAD = "LEAD"
    ROLE_DOCTOR = "DOC"
    ROLE_NURSE = "NUR"
    ROLE_PHARMACIST = "PHARM"
    ROLE_LAB = "LAB"

    @property
    def full_name(self) -> str:
        parts = [self.last_name, self.first_name, self.middle_name]
        return " ".join(p for p in parts if p).strip()

    @property
    def role_display(self) -> str:
        roles = {
            self.ROLE_ADMIN: "Администратор",
            self.ROLE_REGISTRAR: "Регистратор",
            self.ROLE_LEAD: "Начальник отделения",
            self.ROLE_DOCTOR: "Работник",
            self.ROLE_NURSE: "Делопроизводитель",
            self.ROLE_PHARMACIST: "Провизор",
            self.ROLE_LAB: "Лаборант",
        }
        return roles.get(self.role, self.role)

    @property
    def department_display(self) -> str:
        if not self.department:
            return ""
        return get_department_name(self.department, "")

    def is_clinician(self) -> bool:
        return self.role in (self.ROLE_DOCTOR, self.ROLE_NURSE)

    def save(self):
        """Сохранение пользователя в БД"""
        cursor = db.execute(
            """
            INSERT OR REPLACE INTO users
            (id, username, first_name, last_name, middle_name, password_hash, role, department, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                self.id,
                self.username,
                self.first_name,
                self.last_name,
                self.middle_name,
                self.password_hash,
                self.role,
                self.department,
                self.is_active,
            ),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()

    @classmethod
    def get_by_username(cls, username: str) -> Optional["User"]:
        """Получение пользователя по логину"""
        row = db.fetchone("SELECT * FROM users WHERE username = ?", (username,))
        if row:
            return cls(**dict(row))
        return None

    @classmethod
    def get_by_id(cls, user_id: int) -> Optional["User"]:
        """Получение пользователя по ID"""
        row = db.fetchone("SELECT * FROM users WHERE id = ?", (user_id,))
        if row:
            return cls(**dict(row))
        return None

    @classmethod
    def get_all(cls, include_inactive: bool = False) -> List["User"]:
        """Получение всех пользователей"""
        query = "SELECT * FROM users"
        if not include_inactive:
            query += " WHERE is_active = 1"
        query += " ORDER BY last_name, first_name"
        rows = db.fetchall(query)
        return [cls(**dict(row)) for row in rows]

    @classmethod
    def get_by_role(cls, role: str) -> List["User"]:
        """Получение пользователей по роли"""
        rows = db.fetchall(
            "SELECT * FROM users WHERE role = ? AND is_active = 1 ORDER BY last_name",
            (role,),
        )
        return [cls(**dict(row)) for row in rows]

    @classmethod
    def get_doctors_by_department(cls, department: str) -> List["User"]:
        """Получение работников по отделению"""
        rows = db.fetchall(
            "SELECT * FROM users WHERE role = 'DOC' AND department = ? AND is_active = 1 ORDER BY last_name",
            (department,),
        )
        return [cls(**dict(row)) for row in rows]

    @classmethod
    def authenticate(cls, username: str, password: str) -> Optional["User"]:
        """Аутентификация пользователя"""
        user = cls.get_by_username(username)
        if user and verify_password(password, user.password_hash):
            return user
        return None

    def delete(self):
        """Удаление пользователя"""
        if self.id:
            db.execute("DELETE FROM users WHERE id = ?", (self.id,))
            db.commit()


@dataclass
class Department:
    code: str = ""
    name: str = ""
    is_active: bool = True
    created_at: Optional[datetime] = None

    def save(self):
        db.execute(
            """
            INSERT OR REPLACE INTO departments (code, name, is_active)
            VALUES (?, ?, ?)
        """,
            (self.code, self.name, self.is_active),
        )
        db.commit()

    @classmethod
    def get_all(cls, include_inactive: bool = False) -> List["Department"]:
        query = "SELECT * FROM departments"
        if not include_inactive:
            query += " WHERE is_active = 1"
        query += " ORDER BY name"
        rows = db.fetchall(query)
        return [cls(**dict(row)) for row in rows]

    @classmethod
    def get_choices(cls, include_inactive: bool = False) -> List[tuple[str, str]]:
        return [
            (department.code, department.name)
            for department in cls.get_all(include_inactive)
        ]

    @classmethod
    def get_by_code(cls, code: str) -> Optional["Department"]:
        row = db.fetchone("SELECT * FROM departments WHERE code = ?", (code,))
        if row:
            return cls(**dict(row))
        return None


def get_department_name(department_code: str, default: str = "") -> str:
    if not department_code:
        return default

    department = Department.get_by_code(department_code)
    if department:
        return department.name

    return department_code


def get_department_choices(include_inactive: bool = False) -> List[tuple[str, str]]:
    return Department.get_choices(include_inactive)


@dataclass
class Facility:
    id: Optional[int] = None
    name: str = ""
    type: str = "hospital"
    address: str = ""

    @property
    def type_display(self) -> str:
        type_dict = dict(FACILITY_TYPES)
        return type_dict.get(self.type, self.type)

    def save(self):
        cursor = db.execute(
            """
            INSERT OR REPLACE INTO facilities (id, name, type, address)
            VALUES (?, ?, ?, ?)
        """,
            (self.id, self.name, self.type, self.address),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()

    @classmethod
    def get_all(cls) -> List["Facility"]:
        rows = db.fetchall("SELECT * FROM facilities ORDER BY name")
        return [cls(**dict(row)) for row in rows]

    @classmethod
    def get_by_id(cls, facility_id: int) -> Optional["Facility"]:
        row = db.fetchone("SELECT * FROM facilities WHERE id = ?", (facility_id,))
        if row:
            return cls(**dict(row))
        return None

    def delete(self):
        if self.id:
            db.execute("DELETE FROM facilities WHERE id = ?", (self.id,))
            db.commit()


@dataclass
class Patient:
    id: Optional[int] = None
    uuid: str = ""
    callsign: str = ""
    personal_number: str = ""
    birth_date: date = None
    gender: str = "M"
    patient_type: str = "adult"
    department: str = "therapy"
    doctor_id: Optional[int] = None
    facility_id: Optional[int] = None
    phone: str = ""
    document_id: str = ""
    insurance_number: str = ""
    employer: str = ""
    address: str = ""
    emergency_contact: str = ""
    # Справка об изучении
    study_case_number: str = ""
    study_sheet_numbers: str = ""
    # Рапорт на поступление
    admission_report_number: str = ""
    admission_report_date: Optional[date] = None
    admission_sanction_date: Optional[date] = None
    # Рапорт о поступлении
    arrival_report_number: str = ""
    arrival_report_date: Optional[date] = None
    arrival_sanction_date: Optional[date] = None
    is_active: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def __post_init__(self):
        if self.birth_date is None:
            self.birth_date = date.today()
        if not self.uuid:
            self.uuid = str(uuid_lib.uuid4())
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = self.created_at

    @property
    def full_name(self) -> str:
        """Возвращает позывной как основное имя"""
        return self.callsign

    @property
    def age(self) -> int:
        return calculate_age(self.birth_date)

    @property
    def is_child(self) -> bool:
        return is_child(self.birth_date)

    @property
    def department_display(self) -> str:
        return get_department_name(self.department, self.department)

    @property
    def doctor(self) -> Optional[User]:
        if self.doctor_id:
            return User.get_by_id(self.doctor_id)
        return None

    @property
    def facility(self) -> Optional[Facility]:
        if self.facility_id:
            return Facility.get_by_id(self.facility_id)
        return None

    def save(self):
        if self.doctor_id and self.department:
            doctor = User.get_by_id(self.doctor_id)
            if (
                doctor
                and doctor.role == User.ROLE_DOCTOR
                and doctor.department
                and doctor.department != self.department
            ):
                raise ValueError(
                    "Работник и категория АА должны относиться к одному отделению"
                )
        self.updated_at = datetime.now()
        cursor = db.execute(
            """
            INSERT OR REPLACE INTO patients
            (id, uuid, callsign, personal_number, birth_date, gender, patient_type,
             department, doctor_id, facility_id, phone, document_id, insurance_number,
             employer, address, emergency_contact,
             study_case_number, study_sheet_numbers,
             admission_report_number, admission_report_date, admission_sanction_date,
             arrival_report_number, arrival_report_date, arrival_sanction_date,
             is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                self.id,
                self.uuid,
                self.callsign,
                self.personal_number,
                self.birth_date.isoformat(),
                self.gender,
                self.patient_type,
                self.department,
                self.doctor_id,
                self.facility_id,
                self.phone,
                self.document_id,
                self.insurance_number,
                self.employer,
                self.address,
                self.emergency_contact,
                self.study_case_number,
                self.study_sheet_numbers,
                self.admission_report_number,
                (
                    self.admission_report_date.isoformat()
                    if self.admission_report_date
                    else None
                ),
                (
                    self.admission_sanction_date.isoformat()
                    if self.admission_sanction_date
                    else None
                ),
                self.arrival_report_number,
                (
                    self.arrival_report_date.isoformat()
                    if self.arrival_report_date
                    else None
                ),
                (
                    self.arrival_sanction_date.isoformat()
                    if self.arrival_sanction_date
                    else None
                ),
                self.is_active,
                self.created_at.isoformat() if self.created_at else None,
                self.updated_at.isoformat() if self.updated_at else None,
            ),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()
        if self.id is not None:
            sync_patient_denormalized_fields(self.id)

    @classmethod
    def _from_row(cls, row: dict) -> "Patient":
        """Создание объекта из строки БД с конвертацией дат"""
        data = dict(row)

        # Конвертация всех полей дат
        date_fields = [
            "birth_date",
            "admission_report_date",
            "admission_sanction_date",
            "arrival_report_date",
            "arrival_sanction_date",
        ]

        for field in date_fields:
            if data.get(field) and isinstance(data[field], str):
                try:
                    data[field] = datetime.strptime(data[field], "%Y-%m-%d").date()
                except ValueError:
                    try:
                        data[field] = datetime.strptime(
                            data[field][:10], "%Y-%m-%d"
                        ).date()
                    except ValueError:
                        data[field] = None

        for field in ("created_at", "updated_at"):
            if data.get(field) and isinstance(data[field], str):
                for fmt in [
                    "%Y-%m-%d %H:%M:%S.%f",
                    "%Y-%m-%d %H:%M:%S",
                    "%Y-%m-%dT%H:%M:%S.%f",
                    "%Y-%m-%dT%H:%M:%S",
                ]:
                    try:
                        data[field] = datetime.strptime(data[field], fmt)
                        break
                    except ValueError:
                        continue
        return cls(**data)

    @classmethod
    def get_by_id(cls, patient_id: int) -> Optional["Patient"]:
        row = db.fetchone("SELECT * FROM patients WHERE id = ?", (patient_id,))
        if row:
            return cls._from_row(row)
        return None

    @classmethod
    def get_all(
        cls,
        user: Optional[User] = None,
        include_inactive: bool = False,
        search_query: str = "",
        patient_type: str = "",
        facility_id: int = 0,
    ) -> List["Patient"]:
        """Получение категорий АА с фильтрацией по ролям"""
        query = "SELECT * FROM patients WHERE 1=1"
        params = []

        # Фильтр по активности
        if not include_inactive:
            query += " AND is_active = 1"

        # Тип категории АА
        if patient_type:
            query += " AND patient_type = ?"
            params.append(patient_type)

        # Место размещения
        if facility_id:
            query += " AND facility_id = ?"
            params.append(facility_id)

        # Ограничение по ролям
        if user:
            if user.role == User.ROLE_LEAD:
                query += " AND department = ?"
                params.append(user.department)
            elif user.role == User.ROLE_DOCTOR:
                query += " AND doctor_id = ?"
                params.append(user.id)
            elif user.role == User.ROLE_NURSE:
                query += " AND department = ?"
                params.append(user.department)

        query += " ORDER BY callsign"
        rows = db.fetchall(query, tuple(params))
        return [cls._from_row(row) for row in rows]

    def delete(self):
        """Мягкое удаление (скрытие)"""
        if self.id:
            db.execute(
                "UPDATE patients SET is_active = 0, updated_at = ? WHERE id = ?",
                (datetime.now().isoformat(), self.id),
            )
            db.commit()

    def restore(self):
        """Восстановление"""
        if self.id:
            db.execute(
                "UPDATE patients SET is_active = 1, updated_at = ? WHERE id = ?",
                (datetime.now().isoformat(), self.id),
            )
            db.commit()

    def hard_delete(self):
        """Полное удаление"""
        if self.id:
            db.execute("DELETE FROM patients WHERE id = ?", (self.id,))
            db.commit()


@dataclass
class ModelRecord:
    """Строка таблицы «Модель»."""

    id: Optional[int] = None
    threat: str = ""
    required_aa_count: int = 0
    required_a_count: int = 0
    required_d_count: int = 0
    required_k_count: int = 0
    patient_id: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = self.created_at

    @property
    def patient(self) -> Optional[Patient]:
        if self.patient_id:
            return Patient.get_by_id(self.patient_id)
        return None

    @property
    def callsign(self) -> str:
        return ", ".join(self.callsigns)

    @property
    def patient_ids(self) -> List[int]:
        if not self.id:
            return [self.patient_id] if self.patient_id else []
        rows = db.fetchall(
            """
            SELECT patient_id FROM model_record_patients
            WHERE model_record_id = ? ORDER BY patient_id
            """,
            (self.id,),
        )
        ids = [row["patient_id"] for row in rows]
        if not ids and self.patient_id:
            ids.append(self.patient_id)
        return ids

    @property
    def callsigns(self) -> List[str]:
        if not self.id:
            patient = self.patient
            return [patient.callsign] if patient else []
        rows = db.fetchall(
            """
            SELECT p.callsign
            FROM model_record_patients AS mrp
            JOIN patients AS p ON p.id = mrp.patient_id
            WHERE mrp.model_record_id = ?
            ORDER BY p.callsign
            """,
            (self.id,),
        )
        return [row["callsign"] for row in rows]

    def callsigns_by_type(self, patient_type: str) -> List[str]:
        """Позывные выбранных категорий АА определённого типа."""
        if not self.id:
            patient = self.patient
            if patient and patient.patient_type == patient_type:
                return [patient.callsign]
            return []
        rows = db.fetchall(
            """
            SELECT p.callsign
            FROM model_record_patients AS mrp
            JOIN patients AS p ON p.id = mrp.patient_id
            WHERE mrp.model_record_id = ? AND p.patient_type = ?
            ORDER BY p.callsign
            """,
            (self.id, patient_type),
        )
        return [row["callsign"] for row in rows]

    def set_patients(self, patient_ids: List[int]):
        if not self.id:
            return
        unique_ids = list(dict.fromkeys(int(value) for value in patient_ids if value))
        db.execute(
            "DELETE FROM model_record_patients WHERE model_record_id = ?", (self.id,)
        )
        for patient_id in unique_ids:
            db.execute(
                """
                INSERT INTO model_record_patients (model_record_id, patient_id)
                VALUES (?, ?)
                """,
                (self.id, patient_id),
            )
        # Старое поле сохраняется как совместимый указатель на первый выбор.
        self.patient_id = unique_ids[0] if unique_ids else None
        db.execute(
            "UPDATE model_records SET patient_id = ? WHERE id = ?",
            (self.patient_id, self.id),
        )
        db.commit()

    def save(self):
        self.threat = self.threat.strip()
        self.required_a_count = max(0, int(self.required_a_count or 0))
        self.required_d_count = max(0, int(self.required_d_count or 0))
        self.required_k_count = max(0, int(self.required_k_count or 0))
        self.required_aa_count = (
            self.required_a_count + self.required_d_count + self.required_k_count
        )
        self.updated_at = datetime.now()
        cursor = db.execute(
            """
            INSERT OR REPLACE INTO model_records
            (id, threat, required_aa_count, required_a_count, required_d_count,
             required_k_count, patient_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                self.id,
                self.threat,
                self.required_aa_count,
                self.required_a_count,
                self.required_d_count,
                self.required_k_count,
                self.patient_id,
                self.created_at.isoformat() if self.created_at else None,
                self.updated_at.isoformat(),
            ),
        )
        db.commit()
        if self.id is None:
            self.id = cursor.lastrowid

    @classmethod
    def _from_row(cls, row: dict) -> "ModelRecord":
        data = dict(row)
        for field in ("created_at", "updated_at"):
            value = data.get(field)
            if value and isinstance(value, str):
                try:
                    data[field] = datetime.fromisoformat(value)
                except ValueError:
                    data[field] = None
        return cls(**data)

    @classmethod
    def get_by_id(cls, record_id: int) -> Optional["ModelRecord"]:
        row = db.fetchone("SELECT * FROM model_records WHERE id = ?", (record_id,))
        return cls._from_row(row) if row else None

    @classmethod
    def get_all(cls) -> List["ModelRecord"]:
        rows = db.fetchall("SELECT * FROM model_records ORDER BY id")
        return [cls._from_row(row) for row in rows]

    def delete(self):
        if self.id:
            db.execute(
                "DELETE FROM model_record_patients WHERE model_record_id = ?", (self.id,)
            )
            db.execute("DELETE FROM model_records WHERE id = ?", (self.id,))
            db.commit()


@dataclass
class PatientMeetingSchedule:
    id: Optional[int] = None
    uuid: str = ""
    patient_id: Optional[int] = None
    doctor_id: int = 0
    meeting_date: date = None
    status: str = "PLANNED"
    comment: str = ""
    created_by_id: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    STATUS_PLANNED = "PLANNED"
    STATUS_COMPLETED = "COMPLETED"

    def __post_init__(self):
        if not self.uuid:
            self.uuid = str(uuid_lib.uuid4())
        if self.meeting_date is None:
            self.meeting_date = date.today()
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = self.created_at

    @classmethod
    def _from_row(cls, row: dict) -> "PatientMeetingSchedule":
        data = dict(row)
        if data.get("meeting_date") and isinstance(data["meeting_date"], str):
            data["meeting_date"] = datetime.strptime(
                data["meeting_date"][:10], "%Y-%m-%d"
            ).date()
        for field in ("created_at", "updated_at"):
            if data.get(field) and isinstance(data[field], str):
                for fmt in (
                    "%Y-%m-%d %H:%M:%S.%f",
                    "%Y-%m-%d %H:%M:%S",
                    "%Y-%m-%dT%H:%M:%S.%f",
                    "%Y-%m-%dT%H:%M:%S",
                ):
                    try:
                        data[field] = datetime.strptime(data[field], fmt)
                        break
                    except ValueError:
                        continue
        return cls(**data)

    @classmethod
    def _from_encounter(cls, encounter: "Encounter") -> "PatientMeetingSchedule":
        return cls(
            id=encounter.id,
            uuid=encounter.uuid,
            patient_id=encounter.patient_id,
            doctor_id=encounter.doctor_id,
            meeting_date=encounter.started_at.date(),
            status=(
                cls.STATUS_COMPLETED
                if encounter.status == Encounter.STATUS_FINISHED
                else cls.STATUS_PLANNED
            ),
            created_at=encounter.updated_at,
            updated_at=encounter.updated_at,
        )

    @classmethod
    def get_for_month(
        cls, doctor_id: Optional[int], year: int, month: int
    ) -> dict[tuple[int, date], "PatientMeetingSchedule"]:
        start_date = date(year, month, 1)
        end_date = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
        params = [start_date.isoformat(), end_date.isoformat()]
        doctor_clause = ""
        if doctor_id:
            doctor_clause = "AND e.doctor_id = ?"
        params.extend([Encounter.STATUS_PLANNED, Encounter.STATUS_FINISHED, "Встреча по графику"])
        if doctor_id:
            params.append(doctor_id)
        rows = db.fetchall(
            f"""
            SELECT e.* FROM encounters e
            WHERE date(e.started_at) >= ? AND date(e.started_at) < ?
              AND e.status IN (?, ?)
              AND e.reason = ?
            {doctor_clause}
            ORDER BY e.started_at, e.patient_id, e.doctor_id
            """,
            tuple(params),
        )
        schedule = {}
        for row in rows:
            item = cls._from_encounter(Encounter._from_row(row))
            key = (item.patient_id, item.meeting_date)
            existing = schedule.get(key)
            if (
                existing is None
                or item.status == cls.STATUS_COMPLETED
                and existing.status != cls.STATUS_COMPLETED
            ):
                schedule[key] = item
        return schedule

    @classmethod
    def set_status(
        cls,
        patient_id: int,
        doctor_id: int,
        meeting_date: date,
        status: str,
        created_by_id: Optional[int] = None,
    ):
        encounter_status = (
            Encounter.STATUS_FINISHED
            if status == cls.STATUS_COMPLETED
            else Encounter.STATUS_PLANNED
        )
        row = db.fetchone(
            """
            SELECT id FROM encounters
            WHERE patient_id = ? AND doctor_id = ? AND date(started_at) = ?
              AND reason = ? AND status != 'CANCELLED'
            ORDER BY id DESC LIMIT 1
            """,
            (patient_id, doctor_id, meeting_date.isoformat(), "Встреча по графику"),
        )
        encounter = Encounter.get_by_id(row["id"]) if row else Encounter(
            patient_id=patient_id,
            doctor_id=doctor_id,
            started_at=datetime.combine(meeting_date, datetime.min.time()),
            reason="Встреча по графику",
            status=encounter_status,
        )
        encounter.status = encounter_status
        encounter.started_at = datetime.combine(meeting_date, encounter.started_at.time())
        encounter.save()

    @classmethod
    def clear(cls, patient_id: int, doctor_id: int, meeting_date: date):
        db.execute(
            """
            DELETE FROM encounters
            WHERE patient_id = ? AND doctor_id = ? AND date(started_at) = ?
              AND reason = ?
            """,
            (patient_id, doctor_id, meeting_date.isoformat(), "Встреча по графику"),
        )
        db.commit()

    @classmethod
    def migrate_legacy(cls):
        """Однократно переносит старые отметки расписания в встречи."""
        rows = db.fetchall("SELECT * FROM patient_meeting_schedule")
        for row in rows:
            data = cls._from_row(row)
            existing = db.fetchone(
                """
                SELECT id FROM encounters
                WHERE patient_id = ? AND doctor_id = ? AND date(started_at) = ?
                  AND reason = ?
                LIMIT 1
                """,
                (data.patient_id, data.doctor_id, data.meeting_date.isoformat(), "Встреча по графику"),
            )
            if existing:
                continue
            Encounter(
                uuid=data.uuid,
                patient_id=data.patient_id,
                doctor_id=data.doctor_id,
                started_at=datetime.combine(data.meeting_date, datetime.min.time()),
                reason="Встреча по графику",
                status=(
                    Encounter.STATUS_FINISHED
                    if data.status == cls.STATUS_COMPLETED
                    else Encounter.STATUS_PLANNED
                ),
            ).save()


@dataclass
class EncounterGroup:
    id: Optional[int] = None
    uuid: str = ""
    name: str = ""
    category: str = "personal"
    description: str = ""
    created_by_id: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    CATEGORY_PERSONAL = "personal"
    CATEGORY_EPIDEMIC = "epidemic"
    CATEGORY_OTHER = "other"

    CATEGORY_CHOICES = [
        (CATEGORY_PERSONAL, "Персональное заболевание"),
        (CATEGORY_EPIDEMIC, "Возможная эпидемия"),
        (CATEGORY_OTHER, "Прочее"),
    ]

    def __post_init__(self):
        if not self.uuid:
            self.uuid = str(uuid_lib.uuid4())
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()

    @property
    def category_display(self) -> str:
        return dict(self.CATEGORY_CHOICES).get(self.category, self.category or "—")

    def save(self):
        self.updated_at = datetime.now()
        cursor = db.execute(
            """
            INSERT OR REPLACE INTO encounter_groups
            (id, uuid, name, category, description, created_by_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                self.id,
                self.uuid,
                self.name,
                self.category,
                self.description,
                self.created_by_id,
                self.created_at.isoformat() if self.created_at else None,
                self.updated_at.isoformat() if self.updated_at else None,
            ),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()

    @classmethod
    def _from_row(cls, row: dict) -> "EncounterGroup":
        data = dict(row)
        for field_name in ("created_at", "updated_at"):
            if data.get(field_name) and isinstance(data[field_name], str):
                for fmt in [
                    "%Y-%m-%d %H:%M:%S.%f",
                    "%Y-%m-%d %H:%M:%S",
                    "%Y-%m-%dT%H:%M:%S.%f",
                    "%Y-%m-%dT%H:%M:%S",
                ]:
                    try:
                        data[field_name] = datetime.strptime(data[field_name], fmt)
                        break
                    except ValueError:
                        continue
        return cls(**data)

    @classmethod
    def get_by_id(cls, group_id: int) -> Optional["EncounterGroup"]:
        row = db.fetchone("SELECT * FROM encounter_groups WHERE id = ?", (group_id,))
        if row:
            return cls._from_row(row)
        return None

    @classmethod
    def get_all(cls) -> List["EncounterGroup"]:
        rows = db.fetchall(
            "SELECT * FROM encounter_groups ORDER BY lower(name), created_at DESC"
        )
        return [cls._from_row(row) for row in rows]

    @classmethod
    def create_quick(
        cls,
        name: str,
        category: str = CATEGORY_PERSONAL,
        created_by_id: Optional[int] = None,
    ) -> "EncounterGroup":
        group = cls(
            name=name.strip(),
            category=category or cls.CATEGORY_PERSONAL,
            created_by_id=created_by_id,
        )
        group.save()
        return group

    @classmethod
    def get_summary(cls, user: Optional[User] = None) -> List[dict]:
        query = """
            SELECT
                g.*,
                COUNT(e.id) AS encounters_count,
                MAX(COALESCE(d.doc_date, e.started_at)) AS last_encounter_at,
                GROUP_CONCAT(DISTINCT p.callsign) AS patient_names,
                GROUP_CONCAT(DISTINCT p.personal_number) AS patient_numbers
            FROM encounter_groups g
            LEFT JOIN encounters e ON e.group_id = g.id AND e.status != 'CANCELLED'
            LEFT JOIN patients p ON p.id = e.patient_id
            LEFT JOIN documents d ON d.id = e.document_id
            WHERE 1=1
        """
        params = []

        if user:
            if user.role == User.ROLE_LEAD:
                query += " AND (p.department = ? OR e.id IS NULL)"
                params.append(user.department)
            elif user.role == User.ROLE_DOCTOR:
                query += " AND (e.doctor_id = ? OR e.id IS NULL)"
                params.append(user.id)
            elif user.role == User.ROLE_NURSE:
                query += " AND (p.department = ? OR e.id IS NULL)"
                params.append(user.department)

        query += """
            GROUP BY g.id
            ORDER BY COALESCE(last_encounter_at, g.updated_at) DESC, lower(g.name)
        """
        return [dict(row) for row in db.fetchall(query, tuple(params))]


@dataclass
class Encounter:
    id: Optional[int] = None
    uuid: str = ""
    patient_id: int = 0
    doctor_id: int = 0
    started_at: datetime = None
    finished_at: Optional[datetime] = None
    reason: str = ""
    status: str = "PLANNED"
    treatment_plan_item_id: Optional[int] = None
    document_id: Optional[int] = None  # Связь с документом
    group_id: Optional[int] = None  # Объединяющий признак встречи
    meeting_result: str = ""  # Результат встречи
    patient_info: str = ""  # Информация от категории АА
    meeting_description: str = ""  # Описание встречи
    information_relevance: str = ""  # Относимость информации
    information_importance: str = ""  # Важность информации
    information_timeliness: str = ""  # Своевременность информации
    information_completeness: str = ""  # Полнота информации
    information_novelty: str = ""  # Новизна информации
    information_reliability: str = ""  # Достоверность информации
    patient_tasks: str = ""  # Мероприятия для исполнения категорией АА
    patient_measures: str = ""  # Мероприятия в отношении категории АА
    general_measures: str = ""  # Мероприятия общего формата

    updated_at: Optional[datetime] = None

    STATUS_PLANNED = "PLANNED"
    STATUS_INPROGRESS = "INPROGRESS"
    STATUS_FINISHED = "FINISHED"

    # Типы результатов встречи
    MEETING_RESULT_CHOICES = [
        ("message", "Сообщение от"),
        ("certificate", "Справка о встрече с"),
    ]

    INFORMATION_TIMELINESS_CHOICES = [
        ("TIMELY", "Своевременная"),
        ("DELAYED", "Запоздалая"),
        ("OUTDATED", "Устаревшая"),
    ]
    INFORMATION_COMPLETENESS_CHOICES = [
        ("COMPLETE", "Полная"),
        ("PARTIAL", "Частичная"),
        ("INSUFFICIENT", "Недостаточная"),
    ]
    INFORMATION_NOVELTY_CHOICES = [
        ("NEW", "Новая"),
        ("CLARIFYING", "Уточняющая"),
        ("KNOWN", "Известная"),
        ("REPEATED", "Повторная"),
    ]
    INFORMATION_RELIABILITY_CHOICES = [
        ("RELIABLE", "Достоверная"),
        ("PROBABLY_RELIABLE", "Вероятно достоверная"),
        ("REQUIRES_VERIFICATION", "Требует проверки"),
        ("UNRELIABLE", "Недостоверная"),
    ]

    def __post_init__(self):
        if self.started_at is None:
            self.started_at = datetime.now()
        if not self.uuid:
            self.uuid = str(uuid_lib.uuid4())
        if self.updated_at is None:
            self.updated_at = datetime.now()

    @property
    def status_display(self) -> str:
        statuses = {
            self.STATUS_PLANNED: "Запланирован",
            self.STATUS_INPROGRESS: "В процессе",
            self.STATUS_FINISHED: "Завершен",
        }
        return statuses.get(self.status, self.status)

    @property
    def meeting_result_display(self) -> str:
        choice_dict = dict(self.MEETING_RESULT_CHOICES)
        return choice_dict.get(self.meeting_result, self.meeting_result)

    @property
    def doctor(self) -> Optional[User]:
        return User.get_by_id(self.doctor_id)

    @property
    def patient(self) -> Optional[Patient]:
        return Patient.get_by_id(self.patient_id)

    @property
    def document(self) -> Optional["Document"]:
        if self.document_id:
            return Document.get_by_id(self.document_id)
        return None

    @property
    def group(self) -> Optional[EncounterGroup]:
        if self.group_id:
            return EncounterGroup.get_by_id(self.group_id)
        return None

    def save(self):
        self.updated_at = datetime.now()
        cursor = db.execute(
            """
            INSERT OR REPLACE INTO encounters
            (id, uuid, patient_id, doctor_id, started_at, finished_at, reason, status, treatment_plan_item_id,
             document_id, group_id, meeting_result, patient_info, meeting_description, information_relevance,
             information_importance, information_timeliness, information_completeness,
             information_novelty, information_reliability, patient_tasks, patient_measures,
             general_measures, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                self.id,
                self.uuid,
                self.patient_id,
                self.doctor_id,
                self.started_at.isoformat() if self.started_at else None,
                self.finished_at.isoformat() if self.finished_at else None,
                self.reason,
                self.status,
                self.treatment_plan_item_id,
                self.document_id,
                self.group_id,
                self.meeting_result,
                self.patient_info,
                self.meeting_description,
                self.information_relevance,
                self.information_importance,
                self.information_timeliness,
                self.information_completeness,
                self.information_novelty,
                self.information_reliability,
                self.patient_tasks,
                self.patient_measures,
                self.general_measures,
                self.updated_at.isoformat() if self.updated_at else None,
            ),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()

    @classmethod
    def _from_row(cls, row: dict) -> "Encounter":
        """Создание объекта из строки БД с конвертацией дат"""
        data = dict(row)
        if data.get("started_at") and isinstance(data["started_at"], str):
            # Пробуем разные форматы
            for fmt in [
                "%Y-%m-%d %H:%M:%S.%f",
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S.%f",
                "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d",  # Простой формат даты (без времени)
            ]:
                try:
                    data["started_at"] = datetime.strptime(data["started_at"], fmt)
                    break
                except ValueError:
                    continue
        if data.get("finished_at") and isinstance(data["finished_at"], str):
            for fmt in [
                "%Y-%m-%d %H:%M:%S.%f",
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S.%f",
                "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d",
            ]:
                try:
                    data["finished_at"] = datetime.strptime(data["finished_at"], fmt)
                    break
                except ValueError:
                    continue
        if data.get("updated_at") and isinstance(data["updated_at"], str):
            for fmt in [
                "%Y-%m-%d %H:%M:%S.%f",
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S.%f",
                "%Y-%m-%dT%H:%M:%S",
            ]:
                try:
                    data["updated_at"] = datetime.strptime(data["updated_at"], fmt)
                    break
                except ValueError:
                    continue
        return cls(**data)

    @classmethod
    def get_by_patient(cls, patient_id: int) -> List["Encounter"]:
        rows = db.fetchall(
            "SELECT * FROM encounters WHERE patient_id = ? ORDER BY started_at DESC",
            (patient_id,),
        )
        return [cls._from_row(row) for row in rows]

    @classmethod
    def get_all(
        cls,
        user: Optional[User] = None,
        include_inactive: bool = False,
        start_date: datetime = None,
        end_date: datetime = None,
    ) -> List["Encounter"]:
        """Получение всех визитов с фильтрацией"""
        query = "SELECT * FROM encounters WHERE 1=1"
        params = []

        if not include_inactive:
            query += " AND status != 'CANCELLED'"

        if start_date:
            query += " AND started_at >= ?"
            params.append(start_date.date().isoformat())

        if end_date:
            query += " AND started_at < ?"
            params.append(end_date.date().isoformat())

        # Ограничение по ролям
        if user:
            if user.role == User.ROLE_LEAD:
                # Начальник отделения видит все визиты своего отделения
                query += """ AND patient_id IN (
                    SELECT id FROM patients WHERE department = ?
                )"""
                params.append(user.department)
            elif user.role == User.ROLE_DOCTOR:
                # Работник видит только свои визиты
                query += " AND doctor_id = ?"
                params.append(user.id)
            elif user.role == User.ROLE_NURSE:
                # Делопроизводитель видит визиты своего отделения
                query += """ AND patient_id IN (
                    SELECT id FROM patients WHERE department = ?
                )"""
                params.append(user.department)

        query += " ORDER BY started_at DESC"
        rows = db.fetchall(query, tuple(params))
        return [cls._from_row(row) for row in rows]

    @classmethod
    def get_unique_meetings(
        cls,
        user: Optional[User] = None,
        start_date: datetime = None,
        end_date: datetime = None,
        department: str = "",
    ) -> List[dict]:
        """Получение реальных встреч без дублей технических строк."""
        query = """
            SELECT
                COALESCE(e.document_id, -e.id) AS meeting_key,
                MIN(COALESCE(d.doc_date, e.started_at)) AS started_at,
                MIN(e.patient_id) AS patient_id
            FROM encounters e
            LEFT JOIN patients p ON p.id = e.patient_id
            LEFT JOIN documents d ON d.id = e.document_id
            WHERE e.status != 'CANCELLED'
              AND (e.document_id IS NULL OR d.doc_type = ? OR d.id IS NULL)
        """
        params = [DOCUMENT_TYPE_MEETING]

        if start_date:
            query += " AND date(COALESCE(d.doc_date, e.started_at)) >= date(?)"
            params.append(start_date.date().isoformat())

        if end_date:
            query += " AND date(COALESCE(d.doc_date, e.started_at)) < date(?)"
            params.append(end_date.date().isoformat())

        if department:
            query += " AND p.department = ?"
            params.append(department)

        if user:
            if user.role == User.ROLE_LEAD:
                query += " AND p.department = ?"
                params.append(user.department)
            elif user.role == User.ROLE_DOCTOR:
                query += " AND e.doctor_id = ?"
                params.append(user.id)
            elif user.role == User.ROLE_NURSE:
                query += " AND p.department = ?"
                params.append(user.department)

        query += " GROUP BY COALESCE(e.document_id, -e.id)"
        rows = db.fetchall(query, tuple(params))
        return [dict(row) for row in rows]

    @classmethod
    def get_by_id(cls, encounter_id: int) -> Optional["Encounter"]:
        row = db.fetchone("SELECT * FROM encounters WHERE id = ?", (encounter_id,))
        if row:
            return cls._from_row(row)
        return None

    def close(self):
        """Закрытие визита"""
        self.finished_at = datetime.now()
        self.status = self.STATUS_FINISHED
        self.save()

    def delete(self):
        if self.id:
            db.execute("DELETE FROM encounters WHERE id = ?", (self.id,))
            db.commit()


@dataclass
class Note:
    id: Optional[int] = None
    encounter_id: int = 0
    author_id: int = 0
    text: str = ""
    created_at: Optional[datetime] = None

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()

    @property
    def author(self) -> Optional[User]:
        return User.get_by_id(self.author_id)

    @property
    def encounter(self) -> Optional[Encounter]:
        return Encounter.get_by_id(self.encounter_id)

    def save(self):
        cursor = db.execute(
            """
            INSERT OR REPLACE INTO notes (id, encounter_id, author_id, text, created_at)
            VALUES (?, ?, ?, ?, ?)
        """,
            (
                self.id,
                self.encounter_id,
                self.author_id,
                self.text,
                self.created_at.isoformat() if self.created_at else None,
            ),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()

    @classmethod
    def _from_row(cls, row: dict) -> "Note":
        """Создание объекта из строки БД с конвертацией дат"""
        data = dict(row)
        for field in ("created_at", "updated_at"):
            if data.get(field) and isinstance(data[field], str):
                for fmt in [
                    "%Y-%m-%d %H:%M:%S.%f",
                    "%Y-%m-%d %H:%M:%S",
                    "%Y-%m-%dT%H:%M:%S.%f",
                    "%Y-%m-%dT%H:%M:%S",
                ]:
                    try:
                        data[field] = datetime.strptime(data[field], fmt)
                        break
                    except ValueError:
                        continue
        return cls(**data)

    @classmethod
    def get_by_encounter(cls, encounter_id: int) -> List["Note"]:
        rows = db.fetchall(
            "SELECT * FROM notes WHERE encounter_id = ? ORDER BY created_at DESC",
            (encounter_id,),
        )
        return [cls._from_row(row) for row in rows]

    def delete(self):
        if self.id:
            db.execute("DELETE FROM notes WHERE id = ?", (self.id,))
            db.commit()


@dataclass
class Diagnosis:
    id: Optional[int] = None
    encounter_id: int = 0
    code: str = ""
    description: str = ""

    @property
    def encounter(self) -> Optional[Encounter]:
        return Encounter.get_by_id(self.encounter_id)

    def save(self):
        cursor = db.execute(
            """
            INSERT OR REPLACE INTO diagnoses (id, encounter_id, code, description)
            VALUES (?, ?, ?, ?)
        """,
            (self.id, self.encounter_id, self.code, self.description),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()

    @classmethod
    def get_by_encounter(cls, encounter_id: int) -> List["Diagnosis"]:
        rows = db.fetchall(
            "SELECT * FROM diagnoses WHERE encounter_id = ? ORDER BY id",
            (encounter_id,),
        )
        return [cls(**dict(row)) for row in rows]

    def delete(self):
        if self.id:
            db.execute("DELETE FROM diagnoses WHERE id = ?", (self.id,))
            db.commit()


@dataclass
class Prescription:
    id: Optional[int] = None
    encounter_id: int = 0
    medication: str = ""
    dosage: str = ""
    frequency: str = ""
    duration_days: int = 1
    notes: str = ""
    created_at: Optional[datetime] = None

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()

    @property
    def encounter(self) -> Optional[Encounter]:
        return Encounter.get_by_id(self.encounter_id)

    def save(self):
        cursor = db.execute(
            """
            INSERT OR REPLACE INTO prescriptions 
            (id, encounter_id, medication, dosage, frequency, duration_days, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                self.id,
                self.encounter_id,
                self.medication,
                self.dosage,
                self.frequency,
                self.duration_days,
                self.notes,
                self.created_at.isoformat() if self.created_at else None,
            ),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()

    @classmethod
    def get_by_encounter(cls, encounter_id: int) -> List["Prescription"]:
        rows = db.fetchall(
            "SELECT * FROM prescriptions WHERE encounter_id = ? ORDER BY created_at DESC",
            (encounter_id,),
        )
        return [cls(**dict(row)) for row in rows]

    def delete(self):
        if self.id:
            db.execute("DELETE FROM prescriptions WHERE id = ?", (self.id,))
            db.commit()


@dataclass
class Attachment:
    id: Optional[int] = None
    encounter_id: int = 0
    file_path: str = ""
    title: str = ""
    uploaded_at: Optional[datetime] = None

    def __post_init__(self):
        if self.uploaded_at is None:
            self.uploaded_at = datetime.now()

    @property
    def encounter(self) -> Optional[Encounter]:
        return Encounter.get_by_id(self.encounter_id)

    def save(self):
        cursor = db.execute(
            """
            INSERT OR REPLACE INTO attachments (id, encounter_id, file_path, title, uploaded_at)
            VALUES (?, ?, ?, ?, ?)
        """,
            (
                self.id,
                self.encounter_id,
                self.file_path,
                self.title,
                self.uploaded_at.isoformat() if self.uploaded_at else None,
            ),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()

    @classmethod
    def get_by_encounter(cls, encounter_id: int) -> List["Attachment"]:
        rows = db.fetchall(
            "SELECT * FROM attachments WHERE encounter_id = ? ORDER BY uploaded_at DESC",
            (encounter_id,),
        )
        return [cls(**dict(row)) for row in rows]

    def delete(self):
        if self.id:
            db.execute("DELETE FROM attachments WHERE id = ?", (self.id,))
            db.commit()


@dataclass
class Plan:
    """План работы; пункты плана хранятся в TreatmentPlanItem."""

    id: Optional[int] = None
    uuid: str = ""
    patient_id: int = 0
    author_id: int = 0
    plan_type: str = "INDIVIDUAL"
    title: str = ""
    description: str = ""
    period_type: str = "YEAR"
    period_year: Optional[int] = None
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    status: str = "DRAFT"
    approved_by_id: Optional[int] = None
    approved_at: Optional[datetime] = None
    document_id: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def __post_init__(self):
        if not self.uuid:
            self.uuid = str(uuid_lib.uuid4())
        now = datetime.now()
        if self.created_at is None:
            self.created_at = now
        if self.updated_at is None:
            self.updated_at = now

    def save(self):
        self.updated_at = datetime.now()
        db.execute(
            """
            INSERT OR REPLACE INTO plans
            (id, uuid, patient_id, author_id, plan_type, title, description,
             period_type, period_year, period_start, period_end, status,
             approved_by_id, approved_at, document_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                self.id, self.uuid, self.patient_id, self.author_id,
                self.plan_type, self.title, self.description, self.period_type,
                self.period_year,
                self.period_start.isoformat() if self.period_start else None,
                self.period_end.isoformat() if self.period_end else None,
                self.status, self.approved_by_id,
                self.approved_at.isoformat() if self.approved_at else None,
                self.document_id,
                self.created_at.isoformat() if self.created_at else None,
                self.updated_at.isoformat() if self.updated_at else None,
            ),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()

    @classmethod
    def upsert_from_document(cls, document: "Document"):
        """Синхронизирует старый документ-план с единой таблицей plans."""
        row = db.fetchone("SELECT id FROM plans WHERE document_id = ?", (document.id,))
        plan = cls.get_by_id(row["id"]) if row else cls(
            patient_id=document.patient_id,
            author_id=document.author_id,
            document_id=document.id,
        )
        plan.patient_id = document.patient_id
        plan.author_id = document.author_id
        plan.document_id = document.id
        plan.title = document.summary or "План работы"
        plan.description = document.location or ""
        plan.period_start = document.doc_date
        plan.period_year = document.doc_date.year if document.doc_date else None
        plan.save()

    @classmethod
    def _from_row(cls, row: dict) -> "Plan":
        data = dict(row)
        for field in ("period_start", "period_end"):
            if data.get(field) and isinstance(data[field], str):
                data[field] = date.fromisoformat(data[field][:10])
        for field in ("approved_at", "created_at", "updated_at"):
            if data.get(field) and isinstance(data[field], str):
                data[field] = datetime.fromisoformat(data[field])
        return cls(**data)

    @classmethod
    def get_by_id(cls, plan_id: int) -> Optional["Plan"]:
        row = db.fetchone("SELECT * FROM plans WHERE id = ?", (plan_id,))
        return cls._from_row(row) if row else None

    @classmethod
    def get_by_patient(cls, patient_id: int) -> List["Plan"]:
        rows = db.fetchall(
            "SELECT * FROM plans WHERE patient_id = ? ORDER BY period_start, created_at",
            (patient_id,),
        )
        return [cls._from_row(row) for row in rows]

    def delete(self):
        if self.id:
            db.execute("DELETE FROM plans WHERE id = ?", (self.id,))
            db.commit()


@dataclass
class TreatmentPlanItem:
    id: Optional[int] = None
    uuid: str = ""
    patient_id: int = 0
    plan_id: Optional[int] = None  # FK к единой таблице plans
    plan_document_id: Optional[int] = None  # FK к Document (план работы)
    order_num: int = 1
    event: str = ""
    due_date: Optional[date] = None
    is_completed: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def __post_init__(self):
        now = datetime.now()
        if not self.uuid:
            self.uuid = str(uuid_lib.uuid4())
        if self.created_at is None:
            self.created_at = now
        if self.updated_at is None:
            self.updated_at = now

    @property
    def patient(self) -> Optional[Patient]:
        return Patient.get_by_id(self.patient_id)

    def save(self):
        self.updated_at = datetime.now()
        if self.plan_id is None and self.plan_document_id is not None:
            row = db.fetchone(
                "SELECT id FROM plans WHERE document_id = ?",
                (self.plan_document_id,),
            )
            if row:
                self.plan_id = row["id"]
        cursor = db.execute(
            """
            INSERT OR REPLACE INTO treatment_plan_items
            (id, uuid, patient_id, plan_id, plan_document_id, order_num, event, due_date, is_completed, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                self.id,
                self.uuid,
                self.patient_id,
                self.plan_id,
                self.plan_document_id,
                self.order_num,
                self.event,
                self.due_date.isoformat() if self.due_date else None,
                self.is_completed,
                self.created_at.isoformat() if self.created_at else None,
                self.updated_at.isoformat() if self.updated_at else None,
            ),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()

    @classmethod
    def _from_row(cls, row: dict) -> "TreatmentPlanItem":
        """Создание объекта из строки БД с конвертацией дат"""
        data = dict(row)
        if data.get("due_date") and isinstance(data["due_date"], str):
            try:
                data["due_date"] = datetime.strptime(
                    data["due_date"], "%Y-%m-%d"
                ).date()
            except ValueError:
                data["due_date"] = datetime.strptime(
                    data["due_date"][:10], "%Y-%m-%d"
                ).date()
        if data.get("created_at") and isinstance(data["created_at"], str):
            for fmt in [
                "%Y-%m-%d %H:%M:%S.%f",
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S.%f",
                "%Y-%m-%dT%H:%M:%S",
            ]:
                try:
                    data["created_at"] = datetime.strptime(data["created_at"], fmt)
                    break
                except ValueError:
                    continue
        if data.get("updated_at") and isinstance(data["updated_at"], str):
            for fmt in [
                "%Y-%m-%d %H:%M:%S.%f",
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S.%f",
                "%Y-%m-%dT%H:%M:%S",
            ]:
                try:
                    data["updated_at"] = datetime.strptime(data["updated_at"], fmt)
                    break
                except ValueError:
                    continue
        return cls(**data)

    @classmethod
    def get_by_patient(cls, patient_id: int) -> List["TreatmentPlanItem"]:
        rows = db.fetchall(
            "SELECT * FROM treatment_plan_items WHERE patient_id = ? ORDER BY order_num, created_at",
            (patient_id,),
        )
        return [cls._from_row(row) for row in rows]

    @classmethod
    def get_by_plan(cls, plan_document_id: int) -> List["TreatmentPlanItem"]:
        """Получение пунктов плана по документу-плану"""
        rows = db.fetchall(
            "SELECT * FROM treatment_plan_items WHERE plan_document_id = ? ORDER BY order_num, created_at",
            (plan_document_id,),
        )
        return [cls._from_row(row) for row in rows]

    @property
    def plan_document(self) -> Optional["Document"]:
        """Получение связанного документа-плана"""
        if self.plan_document_id is None:
            return None
        return Document.get_by_id(self.plan_document_id)

    def toggle(self):
        """Переключение статуса выполнения"""
        self.is_completed = not self.is_completed
        self.save()

    def delete(self):
        if self.id:
            db.execute("DELETE FROM treatment_plan_items WHERE id = ?", (self.id,))
            db.commit()


@dataclass
class PatientInteraction:
    id: Optional[int] = None
    patient_id: int = 0
    user_id: Optional[int] = None
    action: str = ""
    description: str = ""
    created_at: Optional[datetime] = None

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()

    @property
    def patient(self) -> Optional[Patient]:
        return Patient.get_by_id(self.patient_id)

    @property
    def user(self) -> Optional[User]:
        return User.get_by_id(self.user_id) if self.user_id else None

    @property
    def action_display(self) -> str:
        action_dict = dict(INTERACTION_ACTIONS)
        return action_dict.get(self.action, self.action)

    def save(self):
        cursor = db.execute(
            """
            INSERT INTO patient_interactions (patient_id, user_id, action, description, created_at)
            VALUES (?, ?, ?, ?, ?)
        """,
            (
                self.patient_id,
                self.user_id,
                self.action,
                self.description,
                self.created_at.isoformat() if self.created_at else None,
            ),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()

    @classmethod
    def get_by_patient(cls, patient_id: int) -> List["PatientInteraction"]:
        rows = db.fetchall(
            "SELECT * FROM patient_interactions WHERE patient_id = ? ORDER BY created_at DESC LIMIT 50",
            (patient_id,),
        )
        return [cls._from_row(row) for row in rows]

    @classmethod
    def _from_row(cls, row: dict) -> "PatientInteraction":
        """Создание объекта из строки БД с конвертацией дат"""
        data = dict(row)
        for field in ("created_at", "updated_at"):
            if data.get(field) and isinstance(data[field], str):
                for fmt in [
                    "%Y-%m-%d %H:%M:%S.%f",
                    "%Y-%m-%d %H:%M:%S",
                    "%Y-%m-%dT%H:%M:%S.%f",
                    "%Y-%m-%dT%H:%M:%S",
                ]:
                    try:
                        data[field] = datetime.strptime(data[field], fmt)
                        break
                    except ValueError:
                        continue
        return cls(**data)


@dataclass
class Document:
    id: Optional[int] = None
    uuid: str = ""
    patient_id: Optional[int] = None
    classification: str = "NS"
    doc_date: Optional[date] = None
    author_id: int = 0
    doc_type: str = ""
    summary: str = ""
    content: str = ""
    location: str = ""
    patient_personal_number: str = ""
    doc_number: Optional[str] = None
    encounter_id: Optional[int] = None  # Связь с встречей
    group_id: Optional[int] = None  # Связь с признаком
    template_id: Optional[int] = None
    template_values: str = ""
    template_version: Optional[int] = None
    template_snapshot: str = ""
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def __post_init__(self):
        if not self.uuid:
            self.uuid = str(uuid_lib.uuid4())
        if self.doc_date is None:
            self.doc_date = date.today()
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = self.created_at

    @property
    def patient(self) -> Optional[Patient]:
        return Patient.get_by_id(self.patient_id)

    @property
    def author(self) -> Optional[User]:
        return User.get_by_id(self.author_id)

    @property
    def encounter(self) -> Optional[Encounter]:
        if self.encounter_id:
            encounter = Encounter.get_by_id(self.encounter_id)
            if encounter and encounter.document_id in (None, self.id):
                return encounter
        # Older/imported records may only have the encounter -> document link.
        if self.id:
            row = db.fetchone(
                "SELECT * FROM encounters WHERE document_id = ? "
                "ORDER BY updated_at DESC, id DESC LIMIT 1", (self.id,)
            )
            if row:
                return Encounter._from_row(row)
        return None

    @property
    def group(self) -> Optional[EncounterGroup]:
        if self.group_id:
            return EncounterGroup.get_by_id(self.group_id)
        return None

    @property
    def classification_display(self) -> str:
        class_dict = dict(DOCUMENT_CLASSIFICATION_CHOICES)
        return class_dict.get(self.classification, self.classification)

    def save(self):
        self.updated_at = datetime.now()
        cursor = db.execute(
            """
            INSERT OR REPLACE INTO documents
            (id, uuid, patient_id, classification, doc_date, author_id, doc_type, summary, content, location, patient_personal_number, doc_number, encounter_id, group_id, template_id, template_values, template_version, template_snapshot, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                self.id,
                self.uuid,
                self.patient_id,
                self.classification,
                self.doc_date.isoformat() if self.doc_date else None,
                self.author_id,
                self.doc_type,
                self.summary,
                self.content,
                self.location,
                self.patient_personal_number,
                self.doc_number,
                self.encounter_id,
                self.group_id,
                self.template_id,
                self.template_values,
                self.template_version,
                self.template_snapshot,
                self.created_at.isoformat() if self.created_at else None,
                self.updated_at.isoformat() if self.updated_at else None,
            ),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()
        if self.doc_type == DOCUMENT_TYPE_PLAN and self.id:
            Plan.upsert_from_document(self)

    def delete(self):
        db.execute("DELETE FROM documents WHERE id = ?", (self.id,))
        db.commit()

    @classmethod
    def _from_row(cls, row: dict) -> "Document":
        """Создание объекта из строки БД с конвертацией дат"""
        data = dict(row)
        if data.get("doc_date") and isinstance(data["doc_date"], str):
            try:
                data["doc_date"] = datetime.strptime(
                    data["doc_date"], "%Y-%m-%d"
                ).date()
            except ValueError:
                data["doc_date"] = datetime.strptime(
                    data["doc_date"][:10], "%Y-%m-%d"
                ).date()
        if data.get("created_at") and isinstance(data["created_at"], str):
            for fmt in [
                "%Y-%m-%d %H:%M:%S.%f",
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S.%f",
                "%Y-%m-%dT%H:%M:%S",
            ]:
                try:
                    data["created_at"] = datetime.strptime(data["created_at"], fmt)
                    break
                except ValueError:
                    continue
        return cls(**data)

    @classmethod
    def get_by_patient(cls, patient_id: int) -> List["Document"]:
        """Получение всех документов категории АА"""
        rows = db.fetchall(
            "SELECT * FROM documents WHERE patient_id = ? ORDER BY doc_date DESC",
            (patient_id,),
        )
        return [cls._from_row(row) for row in rows]

    @classmethod
    def get_all(cls, user: Optional[User] = None) -> List["Document"]:
        """Получение всех документов"""
        query = """
            SELECT d.* FROM documents d
            LEFT JOIN patients p ON p.id = d.patient_id
            LEFT JOIN encounters e ON e.id = d.encounter_id
            WHERE 1=1
        """
        params = []

        if user:
            if user.role not in (
                User.ROLE_ADMIN,
                User.ROLE_REGISTRAR,
                User.ROLE_LEAD,
                User.ROLE_DOCTOR,
                User.ROLE_NURSE,
            ):
                return []
            if user.role in (User.ROLE_LEAD, User.ROLE_NURSE):
                query += " AND p.department = ?"
                params.append(user.department)
            elif user.role == User.ROLE_DOCTOR:
                query += " AND (d.author_id = ? OR p.doctor_id = ? OR e.doctor_id = ?)"
                params.extend([user.id, user.id, user.id])

        query += " ORDER BY d.doc_date DESC, d.created_at DESC, d.id DESC"
        rows = db.fetchall(query, tuple(params))
        return [cls._from_row(row) for row in rows]

    @classmethod
    def get_by_id(cls, doc_id: int) -> Optional["Document"]:
        """Получение документа по ID"""
        row = db.fetchone("SELECT * FROM documents WHERE id = ?", (doc_id,))
        if row:
            return cls._from_row(row)
        return None


@dataclass
class EventReportPosition:
    id: Optional[int] = None
    uuid: str = ""
    event_id: int = 0
    document_id: Optional[int] = None
    text: str = ""
    order_num: int = 0
    created_by_id: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def __post_init__(self):
        now = datetime.now()
        if not self.uuid:
            self.uuid = str(uuid_lib.uuid4())
        if self.created_at is None:
            self.created_at = now
        if self.updated_at is None:
            self.updated_at = now

    @property
    def document(self) -> Optional[Document]:
        return Document.get_by_id(self.document_id) if self.document_id else None

    @property
    def display_text(self) -> str:
        if self.text:
            return self.text
        document = self.document
        if document:
            prefix = "План" if document.doc_type == DOCUMENT_TYPE_PLAN else "Встреча" if document.doc_type == DOCUMENT_TYPE_MEETING else "Документ"
            return f"{prefix} {document.doc_number or f'#{document.id}'}"
        return ""

    def save(self):
        self.updated_at = datetime.now()
        cursor = db.execute(
            """
            INSERT OR REPLACE INTO event_report_positions
            (id, uuid, event_id, document_id, text, order_num, created_by_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                self.id,
                self.uuid,
                self.event_id,
                self.document_id,
                self.text,
                self.order_num,
                self.created_by_id,
                self.created_at.isoformat() if self.created_at else None,
                self.updated_at.isoformat() if self.updated_at else None,
            ),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()

    @classmethod
    def _from_row(cls, row: dict) -> "EventReportPosition":
        data = dict(row)
        for field in ("created_at", "updated_at"):
            if data.get(field) and isinstance(data[field], str):
                for fmt in (
                    "%Y-%m-%d %H:%M:%S.%f",
                    "%Y-%m-%d %H:%M:%S",
                    "%Y-%m-%dT%H:%M:%S.%f",
                    "%Y-%m-%dT%H:%M:%S",
                ):
                    try:
                        data[field] = datetime.strptime(data[field], fmt)
                        break
                    except ValueError:
                        continue
        return cls(**data)

    @classmethod
    def get_by_event(cls, event_id: int) -> List["EventReportPosition"]:
        rows = db.fetchall(
            """
            SELECT * FROM event_report_positions
            WHERE event_id = ?
            ORDER BY order_num, created_at, id
            """,
            (event_id,),
        )
        return [cls._from_row(row) for row in rows]

    @classmethod
    def has_for_event(cls, event_id: int) -> bool:
        row = db.fetchone(
            "SELECT 1 FROM event_report_positions WHERE event_id = ? LIMIT 1",
            (event_id,),
        )
        return row is not None

    @classmethod
    def next_order_num(cls, event_id: int) -> int:
        row = db.fetchone(
            "SELECT COALESCE(MAX(order_num), 0) + 1 AS next_order FROM event_report_positions WHERE event_id = ?",
            (event_id,),
        )
        return int(row["next_order"] if row else 1)

    @classmethod
    def add_document(
        cls, event_id: int, document_id: int, created_by_id: Optional[int] = None
    ) -> "EventReportPosition":
        existing = db.fetchone(
            """
            SELECT * FROM event_report_positions
            WHERE event_id = ? AND document_id = ? AND (text = '' OR text IS NULL)
            """,
            (event_id, document_id),
        )
        if existing:
            return cls._from_row(existing)

        position = cls(
            event_id=event_id,
            document_id=document_id,
            order_num=cls.next_order_num(event_id),
            created_by_id=created_by_id,
        )
        position.save()
        return position

    @classmethod
    def add_text(
        cls, event_id: int, text: str, created_by_id: Optional[int] = None
    ) -> "EventReportPosition":
        position = cls(
            event_id=event_id,
            text=text,
            order_num=cls.next_order_num(event_id),
            created_by_id=created_by_id,
        )
        position.save()
        return position

    @classmethod
    def clear_event(cls, event_id: int):
        db.execute("DELETE FROM event_report_positions WHERE event_id = ?", (event_id,))
        db.commit()


@dataclass
class Event:
    id: Optional[int] = None
    title: str = ""
    description: str = ""
    event_type: str = "other"
    event_date: date = None
    event_time: Optional[datetime] = None
    department: str = ""
    responsible_id: Optional[int] = None
    is_completed: bool = False
    year: int = 0
    meeting_document_id: Optional[int] = None
    report_position_text: str = ""
    created_at: Optional[datetime] = None
    created_by_id: Optional[int] = None

    def __post_init__(self):
        if self.event_date is None:
            self.event_date = date.today()
        if self.year == 0 or self.year is None:
            self.year = self.event_date.year
        if self.created_at is None:
            self.created_at = datetime.now()

    @property
    def event_type_display(self) -> str:
        type_dict = dict(EVENT_TYPES)
        return type_dict.get(self.event_type, self.event_type)

    @property
    def department_display(self) -> str:
        if not self.department:
            return "Общее"
        return get_department_name(self.department, self.department)

    @property
    def responsible(self) -> Optional[User]:
        return User.get_by_id(self.responsible_id) if self.responsible_id else None

    @property
    def created_by(self) -> Optional[User]:
        return User.get_by_id(self.created_by_id) if self.created_by_id else None

    @property
    def meeting_document(self) -> Optional[Document]:
        if not self.meeting_document_id:
            return None
        return Document.get_by_id(self.meeting_document_id)

    @property
    def meeting_document_number(self) -> str:
        document = self.meeting_document
        if not document:
            return ""
        return str(document.doc_number or f"#{document.id}")

    @property
    def report_position_display(self) -> str:
        if self.id:
            positions = EventReportPosition.get_by_event(self.id)
            if positions:
                labels = [position.display_text for position in positions if position.display_text]
                if len(labels) == 1:
                    return labels[0]
                if len(labels) > 1:
                    return f"{len(labels)} позиции: " + "; ".join(labels[:2])
        if self.report_position_text:
            return self.report_position_text
        return self.meeting_document_number

    def save(self, user: Optional[User] = None):
        if user and self.created_by_id is None:
            self.created_by_id = user.id

        # Формы и старые записи могут передать время строкой. Нормализуем
        # значение перед сериализацией, чтобы сохранение не зависело от
        # способа открытия события.
        if isinstance(self.event_time, str):
            value = self.event_time.strip()
            parsed_time = None
            for fmt in ("%H:%M:%S.%f", "%H:%M:%S", "%H:%M"):
                try:
                    parsed_time = datetime.strptime(value, fmt).time()
                    break
                except ValueError:
                    continue
            self.event_time = parsed_time

        cursor = db.execute(
            """
            INSERT OR REPLACE INTO events
            (id, title, description, event_type, event_date, event_time, department,
             responsible_id, is_completed, year, meeting_document_id, report_position_text, created_by_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                self.id,
                self.title,
                self.description,
                self.event_type,
                self.event_date.isoformat() if self.event_date else None,
                self.event_time.isoformat() if self.event_time else None,
                self.department,
                self.responsible_id,
                self.is_completed,
                self.year,
                self.meeting_document_id,
                self.report_position_text,
                self.created_by_id,
            ),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()

    @classmethod
    def _from_row(cls, row: dict) -> "Event":
        """Создание объекта из строки БД с конвертацией дат"""
        data = dict(row)
        if data.get("event_date") and isinstance(data["event_date"], str):
            try:
                data["event_date"] = datetime.strptime(
                    data["event_date"], "%Y-%m-%d"
                ).date()
            except ValueError:
                data["event_date"] = datetime.strptime(
                    data["event_date"][:10], "%Y-%m-%d"
                ).date()
        if data.get("event_time") and isinstance(data["event_time"], str):
            for fmt in ["%H:%M:%S.%f", "%H:%M:%S"]:
                try:
                    data["event_time"] = datetime.strptime(
                        data["event_time"], fmt
                    ).time()
                    break
                except ValueError:
                    continue
        if data.get("created_at") and isinstance(data["created_at"], str):
            for fmt in [
                "%Y-%m-%d %H:%M:%S.%f",
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S.%f",
                "%Y-%m-%dT%H:%M:%S",
            ]:
                try:
                    data["created_at"] = datetime.strptime(data["created_at"], fmt)
                    break
                except ValueError:
                    continue
        return cls(**data)

    @classmethod
    def get_all(
        cls,
        user: Optional[User] = None,
        department: str = "",
        include_completed: bool = True,
        year: int = 0,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> List["Event"]:
        query = "SELECT * FROM events WHERE 1=1"
        params = []

        if year:
            query += " AND year = ?"
            params.append(year)

        if date_from:
            query += " AND event_date >= ?"
            params.append(date_from.isoformat())

        if date_to:
            query += " AND event_date <= ?"
            params.append(date_to.isoformat())

        if not include_completed:
            query += " AND is_completed = 0"

        if department:
            query += " AND (department = ? OR department = '' OR department IS NULL)"
            params.append(department)

        # Ограничение по ролям
        if user and user.role not in (User.ROLE_ADMIN, User.ROLE_REGISTRAR):
            if user.role == User.ROLE_LEAD:
                query += " AND (department = ? OR department = '' OR department IS NULL OR created_by_id = ?)"
                params.extend([user.department, user.id])
            elif user.role in (User.ROLE_DOCTOR, User.ROLE_NURSE):
                query += " AND (department = ? OR department = '' OR department IS NULL OR created_by_id = ?)"
                params.extend([user.department, user.id])

        query += " ORDER BY event_date, event_time"
        rows = db.fetchall(query, tuple(params))
        return [cls._from_row(row) for row in rows]

    @classmethod
    def get_by_id(cls, event_id: int) -> Optional["Event"]:
        row = db.fetchone("SELECT * FROM events WHERE id = ?", (event_id,))
        if row:
            return cls._from_row(row)
        return None

    def toggle(self):
        """Переключение статуса выполнения"""
        self.is_completed = not self.is_completed
        self.save()

    def delete(self):
        if self.id:
            EventReportPosition.clear_event(self.id)
            db.execute("DELETE FROM events WHERE id = ?", (self.id,))
            db.commit()


def sync_patient_denormalized_fields(patient_id: Optional[int] = None):
    """Refresh patient snapshots stored in related tables."""
    params = (patient_id,) if patient_id is not None else ()
    patient_filter = "WHERE patient_id = ?" if patient_id is not None else ""

    db.execute(
        f"""
        UPDATE documents
        SET patient_personal_number = COALESCE(
            (
                SELECT p.personal_number
                FROM patients p
                WHERE p.id = documents.patient_id
            ),
            ''
        )
        {patient_filter}
        """,
        params,
    )

    km_filter = ""
    km_params = ()
    if patient_id is not None:
        km_filter = """
        WHERE EXISTS (
            SELECT 1
            FROM encounters e
            WHERE e.id = km_records.encounter_id
              AND e.patient_id = ?
        )
        OR EXISTS (
            SELECT 1
            FROM documents d
            WHERE d.id = km_records.document_id
              AND d.patient_id = ?
        )
        """
        km_params = (patient_id, patient_id)

    db.execute(
        f"""
        UPDATE km_records
        SET
            callsign = COALESCE(
                (
                    SELECT p.callsign
                    FROM encounters e
                    JOIN patients p ON p.id = e.patient_id
                    WHERE e.id = km_records.encounter_id
                ),
                (
                    SELECT p.callsign
                    FROM documents d
                    JOIN patients p ON p.id = d.patient_id
                    WHERE d.id = km_records.document_id
                ),
                callsign
            ),
            personal_number = COALESCE(
                (
                    SELECT p.personal_number
                    FROM encounters e
                    JOIN patients p ON p.id = e.patient_id
                    WHERE e.id = km_records.encounter_id
                ),
                (
                    SELECT p.personal_number
                    FROM documents d
                    JOIN patients p ON p.id = d.patient_id
                    WHERE d.id = km_records.document_id
                ),
                personal_number,
                ''
            )
        {km_filter}
        """,
        km_params,
    )
    db.commit()


# ============================================================================
# КЭШ СТАТИСТИКИ
# ============================================================================


class StatsCache:
    """Кэш для хранения агрегированной статистики"""

    @staticmethod
    def _key(metric: str, department: str, month: int, year: int) -> tuple:
        return (metric, department or "", month, year)

    @classmethod
    def get(cls, metric: str, department: str, month: int, year: int) -> int | None:
        """Получение значения из кэша"""
        row = db.fetchone(
            "SELECT value FROM stats_cache WHERE metric = ? AND department = ? AND month = ? AND year = ?",
            (metric, department or "", month, year),
        )
        return row["value"] if row else None

    @classmethod
    def set(cls, metric: str, department: str, month: int, year: int, value: int):
        """Сохранение значения в кэш"""
        db.execute(
            """INSERT INTO stats_cache (metric, department, month, year, value, updated_at)
               VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(metric, department, month, year)
               DO UPDATE SET value = ?, updated_at = CURRENT_TIMESTAMP""",
            (metric, department or "", month, year, value, value),
        )
        db.commit()

    @classmethod
    def get_all(cls, department: str, month: int, year: int) -> dict:
        """Получение всей статистики для отделения/месяца"""
        rows = db.fetchall(
            "SELECT metric, value FROM stats_cache WHERE department = ? AND month = ? AND year = ?",
            (department or "", month, year),
        )
        return {row["metric"]: row["value"] for row in rows}

    @classmethod
    def rebuild(cls, department: str = "", month: int = None, year: int = None):
        """Пересчёт кэша для указанных параметров"""
        from datetime import datetime

        current_month = month or datetime.now().month
        current_year = year or datetime.now().year

        # Период для запроса
        from_date = datetime(current_year, current_month, 1)
        if current_month == 12:
            to_date = datetime(current_year + 1, 1, 1)
        else:
            to_date = datetime(current_year, current_month + 1, 1)

        # Получаем категории АА
        all_patients = Patient.get_all(user=None)

        # Фильтруем по отделению если нужно
        if department:
            dept_patients = [p for p in all_patients if p.department == department]
        else:
            dept_patients = all_patients

        # Метрики
        metrics = {
            "patients_total": len(dept_patients),
            "patients_adult": len(
                [p for p in dept_patients if p.patient_type == "adult"]
            ),
            "patients_child": len(
                [p for p in dept_patients if p.patient_type == "child"]
            ),
            "patients_undefined": len(
                [p for p in dept_patients if p.patient_type == "undefined"]
            ),
        }

        metrics["visits"] = len(
            Encounter.get_unique_meetings(
                user=None,
                start_date=from_date,
                end_date=to_date,
                department=department,
            )
        )

        # Сохраняем в кэш
        for metric, value in metrics.items():
            cls.set(metric, department, current_month, current_year, value)

        return metrics

    @classmethod
    def rebuild_all(cls, month: int = None, year: int = None):
        """Пересчёт кэша для всех отделений"""
        # Обновляем для всех без фильтра (пустое department)
        cls.rebuild(department="", month=month, year=year)

        # Обновляем для каждого отделения
        for dept_code, _ in get_department_choices(include_inactive=True):
            cls.rebuild(department=dept_code, month=month, year=year)


@dataclass
class EncounterInformant:
    """Модель информатора встречи"""

    id: Optional[int] = None
    encounter_id: int = 0
    position: str = ""  # Должность
    full_name: str = ""  # ФИО
    birth_date: Optional[date] = None  # Дата рождения
    workplace: str = ""  # Место работы
    info_essence: str = ""  # Суть информации
    measures_taken: str = ""  # Принятые меры
    created_at: Optional[datetime] = None

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()

    @property
    def encounter(self) -> Optional[Encounter]:
        return Encounter.get_by_id(self.encounter_id)

    def save(self):
        cursor = db.execute(
            """
            INSERT OR REPLACE INTO encounter_informants
            (id, encounter_id, position, full_name, birth_date, workplace, info_essence, measures_taken, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                self.id,
                self.encounter_id,
                self.position,
                self.full_name,
                self.birth_date.isoformat() if self.birth_date else None,
                self.workplace,
                self.info_essence,
                self.measures_taken,
                self.created_at.isoformat() if self.created_at else None,
            ),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()

    @classmethod
    def _from_row(cls, row: dict) -> "EncounterInformant":
        """Создание объекта из строки БД с конвертацией дат"""
        data = dict(row)
        if data.get("birth_date") and isinstance(data["birth_date"], str):
            try:
                data["birth_date"] = datetime.strptime(
                    data["birth_date"], "%Y-%m-%d"
                ).date()
            except ValueError:
                data["birth_date"] = datetime.strptime(
                    data["birth_date"][:10], "%Y-%m-%d"
                ).date()
        if data.get("created_at") and isinstance(data["created_at"], str):
            for fmt in [
                "%Y-%m-%d %H:%M:%S.%f",
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S.%f",
                "%Y-%m-%dT%H:%M:%S",
            ]:
                try:
                    data["created_at"] = datetime.strptime(data["created_at"], fmt)
                    break
                except ValueError:
                    continue
        return cls(**data)

    @classmethod
    def get_by_encounter(cls, encounter_id: int) -> List["EncounterInformant"]:
        """Получение всех информаторов для встречи"""
        rows = db.fetchall(
            "SELECT * FROM encounter_informants WHERE encounter_id = ? ORDER BY created_at",
            (encounter_id,),
        )
        return [cls._from_row(row) for row in rows]

    @classmethod
    def get_by_id(cls, informant_id: int) -> Optional["EncounterInformant"]:
        """Получение информатора по ID"""
        row = db.fetchone(
            "SELECT * FROM encounter_informants WHERE id = ?", (informant_id,)
        )
        if row:
            return cls._from_row(row)
        return None

    def delete(self):
        """Удаление информатора"""
        if self.id:
            db.execute("DELETE FROM encounter_informants WHERE id = ?", (self.id,))
            db.commit()


@dataclass
class KmRecord:
    """Модель записи таблицы КМ (Комиссионные Мероприятия)"""

    id: Optional[int] = None
    uuid: str = ""
    callsign: str = ""  # Позывной
    personal_number: str = ""  # Личный номер
    document_number: str = ""  # Номер документа
    position: str = ""  # Должность
    full_name: str = ""  # ФИО
    birth_date: Optional[date] = None  # Дата рождения
    workplace: str = ""  # Место работы
    info_essence: str = ""  # Суть информации
    measures_taken: str = ""  # Принятые меры
    encounter_id: Optional[int] = None  # Связь с встречей
    document_id: Optional[int] = None  # Связь с документом
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def __post_init__(self):
        if not self.uuid:
            self.uuid = str(uuid_lib.uuid4())
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = self.created_at

    @property
    def encounter(self) -> Optional[Encounter]:
        if self.encounter_id:
            return Encounter.get_by_id(self.encounter_id)
        return None

    @property
    def document(self) -> Optional["Document"]:
        if self.document_id:
            return Document.get_by_id(self.document_id)
        return None

    def save(self):
        self.updated_at = datetime.now()
        cursor = db.execute(
            """
            INSERT OR REPLACE INTO km_records
            (id, uuid, callsign, personal_number, document_number, position, full_name, birth_date,
             workplace, info_essence, measures_taken, encounter_id, document_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                self.id,
                self.uuid,
                self.callsign,
                self.personal_number,
                self.document_number,
                self.position,
                self.full_name,
                self.birth_date.isoformat() if self.birth_date else None,
                self.workplace,
                self.info_essence,
                self.measures_taken,
                self.encounter_id,
                self.document_id,
                self.created_at.isoformat() if self.created_at else None,
                self.updated_at.isoformat() if self.updated_at else None,
            ),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()

    @classmethod
    def _from_row(cls, row: dict) -> "KmRecord":
        """Создание объекта из строки БД с конвертацией дат"""
        data = dict(row)
        if data.get("birth_date") and isinstance(data["birth_date"], str):
            try:
                data["birth_date"] = datetime.strptime(
                    data["birth_date"], "%Y-%m-%d"
                ).date()
            except ValueError:
                data["birth_date"] = datetime.strptime(
                    data["birth_date"][:10], "%Y-%m-%d"
                ).date()
        if data.get("created_at") and isinstance(data["created_at"], str):
            for fmt in [
                "%Y-%m-%d %H:%M:%S.%f",
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S.%f",
                "%Y-%m-%dT%H:%M:%S",
            ]:
                try:
                    data["created_at"] = datetime.strptime(data["created_at"], fmt)
                    break
                except ValueError:
                    continue
        return cls(**data)

    @classmethod
    def get_all(cls, user: Optional[User] = None) -> List["KmRecord"]:
        """Получение всех записей КМ"""
        query = """
            SELECT k.* FROM km_records k
            LEFT JOIN encounters e ON e.id = k.encounter_id
            LEFT JOIN documents d ON d.id = k.document_id
            LEFT JOIN patients ep ON ep.id = e.patient_id
            LEFT JOIN patients dp ON dp.id = d.patient_id
            WHERE 1=1
        """
        params = []

        if user:
            if user.role not in (
                User.ROLE_ADMIN,
                User.ROLE_REGISTRAR,
                User.ROLE_LEAD,
                User.ROLE_DOCTOR,
            ):
                return []
            if user.role in (User.ROLE_LEAD, User.ROLE_DOCTOR):
                query += " AND (ep.department = ? OR dp.department = ?)"
                params.extend([user.department, user.department])

        query += " ORDER BY k.created_at DESC"
        rows = db.fetchall(query, tuple(params))
        return [cls._from_row(row) for row in rows]

    @classmethod
    def get_by_id(cls, record_id: int) -> Optional["KmRecord"]:
        """Получение записи по ID"""
        row = db.fetchone("SELECT * FROM km_records WHERE id = ?", (record_id,))
        if row:
            return cls._from_row(row)
        return None

    @classmethod
    def get_by_encounter(cls, encounter_id: int) -> List["KmRecord"]:
        """Получение записей КМ по встрече"""
        rows = db.fetchall(
            "SELECT * FROM km_records WHERE encounter_id = ? ORDER BY created_at",
            (encounter_id,),
        )
        return [cls._from_row(row) for row in rows]

    @classmethod
    def delete_by_encounter(cls, encounter_id: int):
        """Удаление всех записей КМ по встрече"""
        db.execute("DELETE FROM km_records WHERE encounter_id = ?", (encounter_id,))
        db.commit()

    @classmethod
    def get_by_document(cls, document_id: int) -> List["KmRecord"]:
        """Получение записей КМ по документу"""
        rows = db.fetchall(
            "SELECT * FROM km_records WHERE document_id = ? ORDER BY created_at",
            (document_id,),
        )
        return [cls._from_row(row) for row in rows]

    def delete(self):
        """Удаление записи КМ"""
        if self.id:
            db.execute("DELETE FROM km_records WHERE id = ?", (self.id,))
            db.commit()


# ============================================================================
# ИНИЦИАЛИЗАЦИЯ БАЗЫ ДАННЫХ
# ============================================================================


@dataclass
class DocumentTemplate:
    id: Optional[int] = None
    uuid: str = ""
    name: str = ""
    formats: str = "WORD, EXCEL"
    layout_json: str = ""
    data_tree_json: str = ""
    version: int = 1
    created_by_id: int = 0
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def __post_init__(self):
        if not self.uuid:
            self.uuid = str(uuid_lib.uuid4())
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = self.created_at

    def save(self):
        self.updated_at = datetime.now()
        db.execute(
            """
            INSERT OR REPLACE INTO document_templates
            (id, uuid, name, formats, layout_json, data_tree_json, version, created_by_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                self.id,
                self.uuid,
                self.name,
                self.formats,
                self.layout_json,
                self.data_tree_json,
                self.version,
                self.created_by_id,
                self.created_at.isoformat() if self.created_at else None,
                self.updated_at.isoformat() if self.updated_at else None,
            ),
        )
        db.commit()
        if self.id is None:
            self.id = db.lastrowid()

    @classmethod
    def get_all(cls, user: Optional[User] = None) -> List["DocumentTemplate"]:
        query = "SELECT * FROM document_templates"
        params = []
        if user:
            query += " WHERE created_by_id = ?"
            params.append(user.id)
        query += " ORDER BY name COLLATE NOCASE"
        rows = db.fetchall(query, tuple(params))
        return [cls(**dict(row)) for row in rows]

    @classmethod
    def get_by_id(cls, template_id: int) -> Optional["DocumentTemplate"]:
        row = db.fetchone("SELECT * FROM document_templates WHERE id = ?", (template_id,))
        return cls(**dict(row)) if row else None


def init_db(db_path: str = "medcrm.db", password: str = ""):
    """Инициализация БД и создание тестовых данных"""
    global db
    db = Database(db_path, password)
    db.connect()
    # Конструктор документов временно отключён: не оставляем его шаблоны
    # и служебные таблицы в рабочей базе.
    for _table in (
        "document_template_values",
        "document_template_fields",
        "document_templates",
        "document_source_relations",
        "document_source_fields",
    ):
        db.execute(f"DROP TABLE IF EXISTS {_table}")
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS document_builder_templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uuid TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            document_type TEXT NOT NULL DEFAULT 'certificate',
            subject_type TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT 'AA',
            owner_id INTEGER NOT NULL,
            fields_json TEXT NOT NULL DEFAULT '[]',
            layout_json TEXT NOT NULL DEFAULT '{}',
            version INTEGER NOT NULL DEFAULT 1,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE RESTRICT
        )
        """
    )
    db.execute(
        "CREATE INDEX IF NOT EXISTS idx_document_builder_templates_owner "
        "ON document_builder_templates(owner_id, is_active)"
    )
    columns = {row[1] for row in db.fetchall("PRAGMA table_info(document_builder_templates)")}
    if "document_type" not in columns:
        db.execute(
            "ALTER TABLE document_builder_templates "
            "ADD COLUMN document_type TEXT NOT NULL DEFAULT 'certificate'"
        )
    if "subject_type" not in columns:
        db.execute(
            "ALTER TABLE document_builder_templates "
            "ADD COLUMN subject_type TEXT NOT NULL DEFAULT ''"
        )
    # Старые шаблоны сохраняют смысл типа после перехода на постоянные коды.
    for label, code in (("Справка", "certificate"), ("Отчёт", "report"), ("Форма", "form")):
        db.execute(
            "UPDATE document_builder_templates SET document_type = ? WHERE document_type = ?",
            (code, label),
        )
    db.commit()
    sync_patient_denormalized_fields()
    PatientMeetingSchedule.migrate_legacy()

    # Проверка наличия пользователей
    users_count = db.fetchone("SELECT COUNT(*) as cnt FROM users")["cnt"]
    if users_count == 0:
        create_test_data()


def create_test_data():
    """Создание тестовых данных"""

    # Создаём пользователей
    users_data = [
        (
            "admin",
            "Админ",
            "Админов",
            User.ROLE_ADMIN,
            None,
            "admin123",
        ),
        (
            "reg1",
            "Регистратор",
            "Регистраторов",
            User.ROLE_REGISTRAR,
            None,
            "reg123",
        ),
        (
            "lead1",
            "Начальник",
            "Отделенков",
            User.ROLE_LEAD,
            "cardiology",
            "lead123",
        ),
        (
            "doc1",
            "Доктор",
            "Врачев",
            User.ROLE_DOCTOR,
            "cardiology",
            "doc123",
        ),
        (
            "doc2",
            "Иван",
            "Петров",
            User.ROLE_DOCTOR,
            "therapy",
            "doc123",
        ),
        (
            "nur1",
            "Делопроизводитель",
            "Сестринкина",
            User.ROLE_NURSE,
            "cardiology",
            "nur123",
        ),
        (
            "nur2",
            "Анна",
            "Иванова",
            User.ROLE_NURSE,
            "therapy",
            "nur123",
        ),
    ]

    for username, first_name, last_name, role, dept, password in users_data:
        user = User(
            username=username,
            first_name=first_name,
            last_name=last_name,
            role=role,
            department=dept,
            password_hash=hash_password(password),
            is_active=True,
        )
        user.save()

    # Создаём места размещения
    facilities_data = [
        ("Городская больница №1", "hospital", "ул. Ленина, 1"),
        ("Областной госпиталь", "hospital", "пр. Мира, 10"),
        ("Санаторий 'Здоровье'", "sanatorium", "пос. Лесной"),
        ("Дневной стационар", "daycare", "ул. Больничная, 5"),
    ]

    for name, ftype, address in facilities_data:
        facility = Facility(name=name, type=ftype, address=address)
        facility.save()

    # Создаём тестовые категории АА
    patients_data = [
        (
            "Иван",
            "Иванов",
            "Иванович",
            "1980-05-15",
            "M",
            "adult",
            "cardiology",
            3,
            1,
            "+79001234567",
        ),
        (
            "Петр",
            "Петров",
            "Петрович",
            "1975-08-20",
            "M",
            "adult",
            "cardiology",
            3,
            1,
            "+79001234568",
        ),
        (
            "Анна",
            "Сидорова",
            "Анновна",
            "1990-03-10",
            "F",
            "adult",
            "therapy",
            4,
            2,
            "+79001234569",
        ),
        (
            "Мария",
            "Смирнова",
            "",
            "2015-12-01",
            "F",
            "child",
            "cardiology",
            3,
            None,
            "+79001234570",
        ),
        (
            "Алексей",
            "Кузнецов",
            "Алексеевич",
            "1960-01-25",
            "M",
            "adult",
            "neurology",
            None,
            3,
            "+79001234571",
        ),
        (
            "Ольга",
            "Попова",
            "Сергеевна",
            "1985-07-30",
            "F",
            "adult",
            "psychiatry",
            None,
            4,
            "+79001234572",
        ),
    ]

    doctors_by_department = {
        doctor.department: doctor.id
        for doctor in User.get_by_role(User.ROLE_DOCTOR)
        if doctor.department
    }
    for fn, ln, mn, bd, gender, ptype, dept, doc_id, fac_id, phone in patients_data:
        callsign = " ".join(part for part in (ln, fn, mn) if part).strip()
        patient = Patient(
            callsign=callsign,
            birth_date=datetime.strptime(bd, "%Y-%m-%d").date(),
            gender=gender,
            patient_type=ptype,
            department=dept,
            # Тестовые данные не должны зависеть от последовательности ID
            # пользователей: назначаем работника по отделению.
            doctor_id=doctors_by_department.get(dept) if doc_id is not None else None,
            facility_id=fac_id,
            phone=phone,
        )
        patient.save()

    # Создаём визиты
    patients = Patient.get_all()
    doctors = User.get_by_role(User.ROLE_DOCTOR)

    if patients and doctors:
        for i, patient in enumerate(patients[:3]):
            doctor = doctors[i % len(doctors)]
            encounter = Encounter(
                patient_id=patient.id,
                doctor_id=doctor.id,
                started_at=datetime.now(),
                reason="Плановый осмотр",
                status=(
                    Encounter.STATUS_INPROGRESS if i == 0 else Encounter.STATUS_FINISHED
                ),
            )
            encounter.save()

            # Добавляем заметку
            if encounter.id:
                note = Note(
                    encounter_id=encounter.id,
                    author_id=doctor.id,
                    text="Жалоб нет. Состояние удовлетворительное.",
                )
                note.save()

                # Добавляем назначение
                if i == 0:
                    rx = Prescription(
                        encounter_id=encounter.id,
                        medication="Аспирин",
                        dosage="100мг",
                        frequency="1 раз в день",
                        duration_days=10,
                        notes="После еды",
                    )
                    rx.save()

    # Создаём пункты плана лечения
    if patients:
        for patient in patients[:2]:
            plan_item = TreatmentPlanItem(
                patient_id=patient.id,
                event="ЭКГ мониторинг",
                due_date=date.today(),
                is_completed=False,
            )
            plan_item.save()

            plan_item2 = TreatmentPlanItem(
                patient_id=patient.id,
                event="Консультация кардиолога",
                due_date=date.today(),
                is_completed=True,
            )
            plan_item2.save()

    # Создаём мероприятия
    events_data = [
        (
            "Совещание отделения",
            "Обсуждение текущих вопросов",
            "meeting",
            "cardiology",
            3,
        ),
        ("Обучение персонала", "Курсы повышения квалификации", "training", None, None),
        (
            "Проверка документации",
            "Ежеквартальная проверка",
            "inspection",
            "therapy",
            4,
        ),
    ]

    admin = User.get_by_username("admin")
    admin_id = admin.id if admin else None

    for title, desc, etype, dept, resp_id in events_data:
        event = Event(
            title=title,
            description=desc,
            event_type=etype,
            event_date=date.today(),
            department=dept,
            responsible_id=resp_id,
            created_by_id=admin_id,
        )
        event.save()
