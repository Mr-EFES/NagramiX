import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chat_interaction_arguments import (CALL, argument_expression, call_arguments,
    fields, parameter_types, syntax_view, transform)


class InteractionArgumentTests(unittest.TestCase):
    def interaction(self):
        return '''public final class ChatControllerInteraction {
 public enum Source { struct NotDirect {} }
 public init(
  openMessage: @escaping(Int, Source) -> Bool,
  nested: @escaping (Int, @escaping () -> Void) -> Void,
  values: [String: Pair<Int, String>] = [:]
 ) {}
}'''

    def test_complete_literals_and_nested_comments_are_opaque(self):
        text = 'x: #"\\#(f(1,2)) }, y: 1"#, y: { /* outer /* , } */ */ f(1,2) }'
        self.assertEqual([field.split(':',1)[0] for field in fields(text)], ['x','y'])
        self.assertEqual(len(syntax_view(text)), len(text))

    def test_nested_generic_commas_and_escaping(self):
        _, kinds = parameter_types(self.interaction())
        self.assertEqual(kinds, {
            'openMessage': '(Int, ChatControllerInteraction.Source) -> Bool',
            'nested': '(Int, @escaping () -> Void) -> Void',
            'values': '[String: Pair<Int, String>]',
        })

    def test_exact_expressions_and_evaluation_order(self):
        chat = 'prefix\n  ' + CALL + 'openMessage: { [weak owner] a, b in owner?.go(a,b) ?? false }, nested: { _, done in done() }, values: makeValues())\nsuffix'
        result = transform(chat, self.interaction())
        self.assertTrue(result.startswith('prefix\n  let '))
        self.assertTrue(result.endswith('\nsuffix'))
        for label, expression in call_arguments(chat)[2]:
            self.assertEqual(argument_expression(result, label), expression)
        self.assertLess(result.index('let nagramiXInteractionOpenMessage:'), result.index('let nagramiXInteractionValues:'))
        self.assertIn('values: nagramiXInteractionValues', result)

    def test_changed_order_is_rejected(self):
        with self.assertRaisesRegex(AssertionError, 'order'):
            transform(CALL + 'values: [:], openMessage: { _, _ in true }, nested: { _, _ in })', self.interaction())

    def test_repeated_transform_is_rejected(self):
        chat = CALL + 'openMessage: { _, _ in true }, nested: { _, _ in }, values: [:])'
        with self.assertRaisesRegex(AssertionError, 'already'):
            transform(transform(chat,self.interaction()),self.interaction())

    def test_unknown_and_duplicate_labels_are_rejected(self):
        with self.assertRaises(AssertionError):
            transform(CALL + 'missing: 1)',self.interaction())
        with self.assertRaises(AssertionError):
            call_arguments(CALL + 'openMessage: 1, openMessage: 2)')

    def test_unbalanced_source_is_rejected(self):
        with self.assertRaises(AssertionError):
            call_arguments(CALL + 'openMessage: {]')

    def test_default_closure_body_is_not_initializer_body(self):
        text = self.interaction().replace('= [:]', '= { makeValues() }()')
        self.assertEqual(parameter_types(text)[1]['values'], '[String: Pair<Int, String>]')


if __name__ == '__main__':
    unittest.main()
