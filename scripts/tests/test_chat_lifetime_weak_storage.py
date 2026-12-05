import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validate_telegram_13_5_chat_messages import check_lifetime_weak_storage


class LifetimeWeakStorageTests(unittest.TestCase):
    def test_original_264_local_weak_probe_is_rejected(self):
        with self.assertRaisesRegex(AssertionError, 'Local weak lifetime probe'):
            check_lifetime_weak_storage('func main() { weak var weakOwner = owner }')

    def test_object_stored_weak_probe_is_accepted(self):
        self.assertEqual(check_lifetime_weak_storage('final class Holder { weak var value: Owner? }'), 1)

    def test_weak_local_inside_member_function_is_rejected(self):
        with self.assertRaisesRegex(AssertionError, 'Local weak lifetime probe'):
            check_lifetime_weak_storage('final class Holder { func run() { weak var value = owner } }')

    def test_weak_words_in_comments_and_literals_are_ignored(self):
        self.assertEqual(check_lifetime_weak_storage('/* weak var value = owner */ let text = "weak var weakOwner = owner"'), 0)
