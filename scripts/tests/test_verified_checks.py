"""Проверка результатов отдельного запуска Actions без сети."""
import hashlib
import io
import json
from pathlib import Path
import sys
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verified_checks import verify


class VerifiedChecksTests(unittest.TestCase):
    def setUp(self):
        self.expected = dict(repository='Mr-EFES/NagramiX', sha='a' * 40, upstream='b' * 40,
                             xcode='Xcode 27.1\nBuild version 27A9275', iphoneos_sdk='27.1',
                             swift='Swift 6.4', extended=False, share=True)
        repo = {'full_name': self.expected['repository']}
        owner = {'login': 'Mr-EFES'}
        self.run = dict(id=1001, workflow_id=101, path='.github/workflows/build-unsigned-ipa.yml',
                        event='workflow_dispatch', head_branch='main', head_sha=self.expected['sha'],
                        actor=owner, triggering_actor=owner, repository=repo, head_repository=repo,
                        run_attempt=1, status='completed', conclusion='success')
        names = ['preflight', 'apple_sdk_checks', 'source_checks (foundation)',
                 'source_checks (wide_channel_post_consistency)', 'source_checks (recording_start_recovery)',
                 'source_checks (file_caption_wire_spacing)', 'build', 'Проверить IPA для публикации Mr_EFES']
        self.jobs = [dict(id=20 + i, run_id=1001, run_attempt=1, name=name, status='completed', head_sha='a' * 40,
                          conclusion='success' if i < 6 else 'skipped', started_at='2026-12-01T10:00:00Z',
                          completed_at='2026-12-01T10:15:00Z') for i, name in enumerate(names)]
        self.jobs[1]['steps'] = [dict(name=name, status='completed', conclusion='success') for name in
                                 ('Зафиксировать проверенные исходники SDK', 'Сохранить результат проверок SDK')]
        self.artifact = dict(id=31, name='nagramix-checked-sdk-1', expired=False,
                             created_at='2026-12-01T10:14:00Z',
                             workflow_run=dict(id=1001, head_sha=self.expected['sha']))
        self.responses = {
            'workflows/build-unsigned-ipa.yml': {'id': 101},
            'runs/1001': self.run,
            'runs/1001/jobs?filter=latest&per_page=100': dict(total_count=len(self.jobs), jobs=self.jobs),
            'runs/1001/artifacts?per_page=100': dict(total_count=1, artifacts=[self.artifact]),
        }
        self.pack()

    def pack(self, extra=False, **changes):
        receipt = dict(self.expected, run_id='1001', attempt=1, native_tree='c' * 40)
        receipt.update(changes)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as archive:
            archive.writestr('verified-sdk.json', json.dumps(receipt))
            if extra:
                archive.writestr('unexpected.txt', 'extra')
        data = buffer.getvalue()
        self.artifact.update(size_in_bytes=len(data), digest='sha256:' + hashlib.sha256(data).hexdigest())
        self.responses['artifacts/31/zip'] = data

    def check(self):
        return verify('1001', self.expected, self.responses.__getitem__)

    def test_success_and_retry_of_only_one_source_job(self):
        self.assertEqual(self.check(), 'c' * 40)
        self.run['run_attempt'] = 2
        self.jobs[3]['run_attempt'] = 2
        self.assertEqual(self.check(), 'c' * 40)

    def test_untrusted_run_or_incomplete_checks(self):
        for item, key, value in (
            (self.run, 'head_sha', 'd' * 40), (self.run, 'head_branch', 'other'),
            (self.run, 'head_repository', {'full_name': 'other/NagramiX'}),
            (self.run, 'triggering_actor', {'login': 'other'}), (self.run, 'workflow_id', 102),
            (self.run, 'event', 'push'), (self.run, 'conclusion', 'failure'),
            (self.jobs[2], 'head_sha', 'd' * 40), (self.jobs[3], 'run_id', 1002),
            (self.jobs[0], 'conclusion', 'skipped'), (self.jobs[3], 'conclusion', 'failure'),
            (self.jobs[4], 'name', self.jobs[5]['name']), (self.jobs[6], 'conclusion', 'success'),
            (self.jobs[1]['steps'][1], 'conclusion', 'skipped'),
            (self.artifact, 'expired', True), (self.artifact, 'digest', 'sha256:' + '0' * 64),
            (self.artifact, 'created_at', '2026-12-01T10:16:00Z'),
            (self.artifact['workflow_run'], 'id', 1002),
        ):
            with self.subTest(key=key, value=value):
                old = item[key]
                item[key] = value
                try:
                    with self.assertRaises(ValueError):
                        self.check()
                finally:
                    item[key] = old

    def test_receipt_must_match_even_with_valid_archive_digest(self):
        for key, value in dict(sha='d' * 40, upstream='e' * 40, xcode='Xcode 26', swift='Swift 6.3',
                               iphoneos_sdk='26.0', extended=True, share=False, run_id='1002',
                               attempt=2, native_tree='invalid', extra=True).items():
            with self.subTest(key=key):
                self.pack(**{key: value})
                with self.assertRaises(ValueError):
                    self.check()


if __name__ == '__main__':
    unittest.main()
