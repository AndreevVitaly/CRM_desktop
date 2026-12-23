import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from docx import Document as WordDocument
from openpyxl import load_workbook

from ui.document_templates_page import configured_template_relations, generate_template_file


class DocumentTemplateGenerationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.template = SimpleNamespace(
            name="Проверочный шаблон",
            layout_json=json.dumps([
                {"kind": "heading", "text": "Сведения"},
                {"kind": "field", "field_id": 2},
                {"kind": "text", "text": "Подготовлено системой"},
                {"kind": "field", "field_id": 1},
            ], ensure_ascii=False),
        )
        self.fields = [
            (1, "Позывной", "custom.text", "source"),
            (2, "Личный номер", "custom.text", "source"),
        ]
        self.values = {"__field_values__": {"1": "Сокол", "2": "12345"}}

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_word_output_follows_saved_layout(self):
        path = Path(self.temp_dir.name) / "result.docx"
        generate_template_file(self.template, self.fields, self.values, str(path))

        paragraphs = [paragraph.text for paragraph in WordDocument(path).paragraphs]
        self.assertEqual(paragraphs, [
            "Проверочный шаблон",
            "Сведения",
            "Личный номер: 12345",
            "Подготовлено системой",
            "Позывной: Сокол",
        ])

    def test_excel_output_follows_saved_layout(self):
        path = Path(self.temp_dir.name) / "result.xlsx"
        generate_template_file(self.template, self.fields, self.values, str(path))

        rows = list(load_workbook(path, data_only=True).active.values)
        self.assertEqual(rows, [
            ("Сведения", None),
            ("Личный номер", "12345"),
            ("Подготовлено системой", None),
            ("Позывной", "Сокол"),
        ])

    def test_unconfigured_tree_keeps_legacy_relation_behavior(self):
        relations = [
            {"relation_key": "patient_encounter"},
            {"relation_key": "plan_item"},
        ]
        selected, configured = configured_template_relations(
            SimpleNamespace(data_tree_json=""), relations
        )
        self.assertFalse(configured)
        self.assertEqual(selected, relations)

    def test_configured_tree_limits_relations_to_selected_branches(self):
        relations = [
            {"relation_key": "patient_encounter"},
            {"relation_key": "patient_plan"},
        ]
        tree = json.dumps({"configured": True, "relations": ["patient_plan"]})
        selected, configured = configured_template_relations(
            SimpleNamespace(data_tree_json=tree), relations
        )
        self.assertTrue(configured)
        self.assertEqual(selected, [relations[1]])


if __name__ == "__main__":
    unittest.main()
