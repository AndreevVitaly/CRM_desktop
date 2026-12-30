import sqlite3
import unittest
import uuid
from pathlib import Path

from models.db_models import Database


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class DatabaseMigrationTests(unittest.TestCase):
    def setUp(self):
        self.db_path = PROJECT_ROOT / f".test_patient_migration_{uuid.uuid4().hex}.db"

    def tearDown(self):
        instance = Database._instance
        if instance is not None and getattr(instance, "_connection", None) is not None:
            try:
                instance._connection.close()
            except Exception:
                pass
            instance._connection = None
        self.db_path.unlink(missing_ok=True)

    def _create_legacy_table(self, birth_date_not_null=True):
        connection = sqlite3.connect(self.db_path)
        nullability = "NOT NULL" if birth_date_not_null else ""
        connection.execute(
            f"""
            CREATE TABLE patients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                first_name TEXT NOT NULL,
                last_name TEXT NOT NULL,
                middle_name TEXT,
                birth_date DATE {nullability},
                gender TEXT(1),
                patient_type TEXT DEFAULT 'adult',
                department TEXT,
                doctor_id INTEGER,
                facility_id INTEGER,
                phone TEXT,
                email TEXT,
                document_id TEXT,
                insurance_number TEXT,
                employer TEXT,
                callsign TEXT,
                address TEXT,
                emergency_contact TEXT,
                is_active BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        return connection

    def test_migrates_legacy_document_templates_for_constructor_registry(self):
        connection = sqlite3.connect(self.db_path)
        connection.execute(
            """CREATE TABLE document_templates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                formats TEXT NOT NULL DEFAULT 'WORD, EXCEL',
                created_by_id INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        connection.commit()
        connection.close()

        database = Database(str(self.db_path), "")
        connection = database.connect()
        template_columns = {row[1] for row in connection.execute("PRAGMA table_info(document_templates)")}
        field_columns = {row[1] for row in connection.execute("PRAGMA table_info(document_template_fields)")}
        document_columns = {row[1] for row in connection.execute("PRAGMA table_info(documents)")}
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}

        self.assertTrue({"layout_json", "data_tree_json", "version"}.issubset(template_columns))
        self.assertTrue({"source_key", "source_field_id"}.issubset(field_columns))
        self.assertTrue({"template_version", "template_snapshot"}.issubset(document_columns))
        self.assertTrue({"document_source_fields", "document_source_relations", "document_template_values"}.issubset(tables))

    def test_migrates_legacy_patients_and_is_idempotent(self):
        connection = self._create_legacy_table()
        connection.execute(
            """
            INSERT INTO patients
            (first_name, last_name, middle_name, birth_date, patient_type)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("Иван", "Иванов", "Иванович", "1980-01-02", "adult"),
        )
        connection.commit()
        connection.close()

        database = Database(str(self.db_path), "")
        migrated = database.connect()
        columns = {
            row[1] for row in migrated.execute("PRAGMA table_info(patients)").fetchall()
        }

        self.assertNotIn("first_name", columns)
        self.assertNotIn("email", columns)
        self.assertNotIn("birth_date", columns)
        self.assertNotIn("gender", columns)
        self.assertTrue({"uuid", "callsign", "personal_number", "updated_at"} <= columns)
        row = migrated.execute(
            "SELECT callsign, updated_at FROM patients"
        ).fetchone()
        self.assertEqual(row[0], "Иванов Иван Иванович")
        self.assertTrue(row[1])
        self.assertEqual(
            migrated.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE name='patients_new'"
            ).fetchone()[0],
            0,
        )

        database._create_tables()
        self.assertEqual(
            migrated.execute("SELECT COUNT(*) FROM patients").fetchone()[0], 1
        )

    def test_migrates_legacy_patients_with_null_birth_date(self):
        connection = self._create_legacy_table(birth_date_not_null=False)
        connection.execute(
            """
            INSERT INTO patients (first_name, last_name, birth_date)
            VALUES ('Иван', 'Иванов', NULL)
            """
        )
        connection.commit()
        connection.close()

        database = Database(str(self.db_path), "")
        migrated = database.connect()
        try:
            columns = {
                row[1]
                for row in migrated.execute("PRAGMA table_info(patients)").fetchall()
            }
            self.assertNotIn("birth_date", columns)
            self.assertEqual(
                migrated.execute("SELECT COUNT(*) FROM patients").fetchone()[0], 1
            )
            self.assertEqual(
                migrated.execute(
                    "SELECT COUNT(*) FROM sqlite_master WHERE name='patients_new'"
                ).fetchone()[0],
                0,
            )
        finally:
            migrated.close()
            database._connection = None

    def test_removes_birth_date_from_existing_patient_table(self):
        database = Database(str(self.db_path), "")
        connection = database.connect()
        connection.execute("ALTER TABLE patients ADD COLUMN birth_date DATE")
        connection.execute("ALTER TABLE patients ADD COLUMN gender TEXT")
        connection.execute(
            "INSERT INTO patients (callsign, birth_date, gender) VALUES ('TEST', '1980-01-02', 'M')"
        )
        connection.commit()
        connection.close()
        database._connection = None

        migrated = database.connect()
        columns = {row[1] for row in migrated.execute("PRAGMA table_info(patients)")}
        self.assertNotIn("birth_date", columns)
        self.assertNotIn("gender", columns)
        self.assertEqual(
            migrated.execute("SELECT callsign FROM patients").fetchone()[0], "TEST"
        )

    def test_adds_all_columns_required_to_save_legacy_encounter(self):
        connection = sqlite3.connect(self.db_path)
        connection.execute(
            """
            CREATE TABLE encounters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id INTEGER NOT NULL,
                doctor_id INTEGER NOT NULL,
                started_at TIMESTAMP NOT NULL,
                finished_at TIMESTAMP,
                reason TEXT,
                status TEXT DEFAULT 'PLANNED',
                treatment_plan_item_id INTEGER
            )
            """
        )
        connection.commit()
        connection.close()

        database = Database(str(self.db_path), "")
        migrated = database.connect()
        columns = {
            row[1]
            for row in migrated.execute("PRAGMA table_info(encounters)").fetchall()
        }
        required = {
            "id",
            "uuid",
            "patient_id",
            "doctor_id",
            "started_at",
            "finished_at",
            "reason",
            "status",
            "treatment_plan_item_id",
            "document_id",
            "group_id",
            "meeting_result",
            "patient_info",
            "meeting_description",
            "information_relevance",
            "information_importance",
            "information_timeliness",
            "information_completeness",
            "information_novelty",
            "information_reliability",
            "patient_tasks",
            "patient_measures",
            "general_measures",
            "updated_at",
        }
        self.assertTrue(required <= columns)

    def test_removes_email_from_existing_plain_and_encrypted_databases(self):
        from utils.sync_exchange import _apply_users

        for password in ('', 'migration-test-password'):
            with self.subTest(encrypted=bool(password)):
                database = Database(str(self.db_path), password)
                connection = database.connect()
                connection.execute('ALTER TABLE users ADD COLUMN email TEXT')
                connection.execute('ALTER TABLE patients ADD COLUMN email TEXT')
                user_id = connection.execute(
                    "INSERT INTO users (username, password_hash, role, email) "
                    "VALUES ('test', 'saved-hash', 'DOCTOR', 'old@example.com')"
                ).lastrowid
                patient_id = connection.execute(
                    "INSERT INTO patients (callsign, doctor_id, phone, email) "
                    "VALUES ('TEST', ?, '12345', 'patient@example.com')",
                    (user_id,),
                ).lastrowid
                connection.commit()
                connection.close()
                database._connection = None

                migrated = database.connect()
                for table in ('users', 'patients'):
                    columns = {r[1] for r in migrated.execute(f'PRAGMA table_info({table})')}
                    self.assertNotIn('email', columns)
                self.assertEqual(tuple(migrated.execute(
                    'SELECT username, password_hash FROM users WHERE id = ?', (user_id,)
                ).fetchone()), ('test', 'saved-hash'))
                self.assertEqual(tuple(migrated.execute(
                    'SELECT callsign, doctor_id, phone FROM patients WHERE id = ?', (patient_id,)
                ).fetchone()), ('TEST', user_id, '12345'))
                summary = _apply_users([{'username': 'old-package', 'email': 'ignored@example.com'}])
                self.assertEqual(summary['new'], 1)
                database.commit()
                database._create_tables()  # Migration may safely run again.
                self.assertEqual(migrated.execute('PRAGMA foreign_key_check').fetchall(), [])
                migrated.close()
                database._connection = None
                self.db_path.unlink()

    def test_email_migration_rolls_back_all_tables_on_failure(self):
        connection = sqlite3.connect(self.db_path)
        connection.execute('CREATE TABLE first_table (id INTEGER PRIMARY KEY, email TEXT)')
        connection.execute('CREATE TABLE second_table (id INTEGER PRIMARY KEY, email TEXT)')
        connection.execute("INSERT INTO first_table VALUES (1, 'preserved@example.com')")
        connection.commit()

        class FailingCursor:
            def execute(self, statement, parameters=()):
                if statement.startswith('ALTER TABLE "second_table"'):
                    raise sqlite3.OperationalError('simulated migration failure')
                return connection.execute(statement, parameters)

        database = Database(str(self.db_path), '')
        with self.assertRaisesRegex(sqlite3.OperationalError, 'simulated migration failure'):
            database._remove_email_columns(FailingCursor())
        self.assertEqual(connection.execute('SELECT email FROM first_table').fetchone()[0],
                         'preserved@example.com')
        connection.close()

    def test_column_migration_surfaces_real_sqlite_error_and_rolls_back(self):
        connection = sqlite3.connect(self.db_path)
        connection.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY)")

        class FailingCursor:
            def __init__(self, wrapped):
                self.wrapped = wrapped

            def execute(self, statement, parameters=()):
                if statement.startswith("ALTER TABLE sample"):
                    raise sqlite3.OperationalError("simulated disk I/O error")
                return self.wrapped.execute(statement, parameters)

        database = Database(str(self.db_path), "")
        cursor = FailingCursor(connection.cursor())
        with self.assertRaisesRegex(
            RuntimeError,
            r"sample.*new_field.*simulated disk I/O error",
        ):
            database._ensure_table_columns(
                cursor, "sample", [("new_field", "TEXT")]
            )

        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(sample)").fetchall()
        }
        self.assertNotIn("new_field", columns)
        connection.close()


if __name__ == "__main__":
    unittest.main()
