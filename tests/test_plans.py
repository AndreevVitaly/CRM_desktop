import tempfile
import unittest
from datetime import date
from pathlib import Path

from models import db_models as models
from ui.document_templates_page import ensure_document_source_catalog, save_document_template_values


class PlansTableTests(unittest.TestCase):
    def setUp(self):
        if models.Database._connection is not None:
            models.Database._connection.close()
        models.Database._connection = None
        models.Database._instance = None
        self.db_path = Path(tempfile.mktemp(suffix=".sqlite"))
        models.init_db(str(self.db_path), "")
        self.user = models.User(username="plan_user", password_hash="x", role="admin")
        self.user.save()
        self.patient = models.Patient(callsign="Планов", personal_number="TEST-PLAN")
        self.patient.save()

    def tearDown(self):
        if models.Database._connection is not None:
            models.Database._connection.close()
        models.Database._connection = None
        models.Database._instance = None

    def test_plan_round_trip(self):
        columns = {row[1] for row in models.db.fetchall("PRAGMA table_info(plans)")}
        self.assertTrue({"patient_id", "author_id", "plan_type", "title", "status"}.issubset(columns))

        plan = models.Plan(
            patient_id=self.patient.id,
            author_id=self.user.id,
            plan_type="ANNUAL",
            title="План на 2026 год",
            period_year=2026,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 12, 31),
            status="ACTIVE",
        )
        plan.save()

        loaded = models.Plan.get_by_id(plan.id)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.title, "План на 2026 год")
        self.assertEqual(loaded.period_start, date(2026, 1, 1))
        self.assertEqual(loaded.status, "ACTIVE")

    def test_template_fields_are_linked_to_catalog_and_saved_as_values(self):
        ensure_document_source_catalog()
        source = models.db.fetchone(
            "SELECT id FROM document_source_fields WHERE source_key = ?",
            ("patient.callsign",),
        )
        self.assertIsNotNone(source)
        template = models.DocumentTemplate(name="Test", created_by_id=self.user.id)
        template.save()
        models.db.execute(
            "INSERT INTO document_template_fields (template_id, name, source_key, source_field_id) VALUES (?, ?, ?, ?)",
            (template.id, "Позывной", "patient.callsign", source["id"]),
        )
        field_id = models.db.lastrowid()
        document = models.Document(
            patient_id=self.patient.id,
            author_id=self.user.id,
            doc_type=f"template:{template.id}",
            template_id=template.id,
            template_version=template.version,
        )
        document.save()
        values = {str(field_id): "Проверочный позывной", "__source_records__": {"patient": self.patient.id}}
        fields = [(field_id, "Позывной", "patient.callsign", "source")]
        save_document_template_values(document.id, fields, values)

        saved = models.db.fetchone(
            "SELECT field_key, field_label, value, source_entity, source_record_id FROM document_template_values WHERE document_id = ?",
            (document.id,),
        )
        self.assertEqual(saved["field_key"], "patient.callsign")
        self.assertEqual(saved["field_label"], "Позывной")
        self.assertEqual(saved["value"], "Проверочный позывной")
        self.assertEqual(saved["source_entity"], "patient")
        self.assertEqual(saved["source_record_id"], self.patient.id)


if __name__ == "__main__":
    unittest.main()
