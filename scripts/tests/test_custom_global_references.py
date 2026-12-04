import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from validate_custom_member_references import audit, STRINGS, RESOLVER


class CustomGlobalReferencesTests(unittest.TestCase):
    def sources(self, extra):
        return {STRINGS: '', RESOLVER: '', **extra}

    def test_missing_export_helper_is_rejected(self):
        source = self.sources({'ChatController.swift': 'let allowed = nagramiXAllowsProtectedContentExport(message)'})
        with self.assertRaisesRegex(ValueError, 'nagramiXAllowsProtectedContentExport'):
            audit(source, full=True)

    def test_exported_helper_in_another_file_resolves(self):
        source = self.sources({
            'ChatController.swift': 'let allowed = nagramiXAllowsProtectedContentExport(message)',
            'NagramiXContentCopy.swift': 'public func nagramiXAllowsProtectedContentExport(_ message: EngineRawMessage) -> Bool { true }',
        })
        self.assertTrue(audit(source, full=True)['full_custom_name_audit'])

    def test_comments_and_literal_text_are_not_function_calls(self):
        source = self.sources({'ChatController.swift': '// nagramiXMissingComment()\nlet text = "nagramiXMissingLiteral()"'})
        self.assertTrue(audit(source, full=True)['full_custom_name_audit'])


if __name__ == '__main__':
    unittest.main()
