"""Регрессии ранней проверки сборочных входов без подмены Apple-компиляции."""
import sys,tempfile,unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import validate_build_inputs as checks


class BuildInputsTests(unittest.TestCase):
    def setUp(self):self.workflow=(checks.ROOT/'.github/workflows/build-unsigned-ipa.yml').read_text()
    def test_current_workflow(self):self.assertGreater(len(checks.workflow_contract(self.workflow)),30)
    def test_push_duplicate_refused(self):
        with self.assertRaises(SystemExit):checks.workflow_contract(self.workflow.replace('on:\n','on:\n  push:\n',1))
    def test_concurrency_cancellation_refused(self):
        with self.assertRaises(SystemExit):checks.workflow_contract(self.workflow+'\nconcurrency:\n  cancel-in-progress: true\n')
    def test_simulator_refused(self):
        with self.assertRaises(SystemExit):checks.workflow_contract(self.workflow.replace('--configuration=release_arm64','--configuration=debug_sim_arm64'))
    def test_changed_signing_mode_refused(self):
        with self.assertRaises(SystemExit):checks.workflow_contract(self.workflow.replace('--team NAGRAMIX0','--team OTHERTEAM'))
    def test_sdk_checks_cannot_enter_package_jobs(self):
        for job in ('build', 'release'):
            head, tail = self.workflow.split(f'\n  {job}:\n', 1)
            for mode in ('sdk_checks_only', 'all_checks_only'):
                modified = tail.replace(f'!inputs.{mode} && ', '', 1)
                self.assertNotEqual(tail, modified)
                with self.subTest(job=job, mode=mode), self.assertRaises(SystemExit):
                    checks.workflow_contract(head + f'\n  {job}:\n' + modified)

    def test_six_checks_must_be_independent(self):
        for job in ('preflight', 'source_checks', 'apple_sdk_checks'):
            prefix = f'  {job}:\n'
            head, tail = self.workflow.split(prefix, 1)
            with self.subTest(job=job, missing='all_checks_only'), self.assertRaises(SystemExit):
                checks.workflow_contract(head + prefix + tail.replace('inputs.all_checks_only || ', '', 1))
            for dependency in ('apple_sdk_checks', 'preflight', 'source_checks'):
                if dependency == job:
                    continue
                modified = self.workflow.replace(prefix, prefix + f'    needs: {dependency}\n', 1)
                with self.subTest(job=job, dependency=dependency), self.assertRaises(SystemExit):
                    checks.workflow_contract(modified)
        for before, after in (('max-parallel: 4', 'max-parallel: 1'),
                              ('fail-fast: false', 'fail-fast: true'),
                              (', file_caption_wire_spacing]', ']')):
            with self.subTest(before=before), self.assertRaises(SystemExit):
                checks.workflow_contract(self.workflow.replace(before, after, 1))

    def test_sdk_checks_must_gate_packaging(self):
        for original, replacement in (
            ("needs.source_checks.result == 'success'", "needs.source_checks.result != 'failure'"),
            ("needs.apple_sdk_checks.result == 'skipped'", "true"),
            ("inputs.checks_run_id != '' && !inputs.publish_release", "inputs.checks_run_id != ''"),
            ("inputs.checks_run_id == '' && inputs.publish_release", "inputs.publish_release"),
            ("inputs.artifact_run_id != '' || inputs.publish_release", "inputs.publish_release"),
            ("          exit 1\n\n      - &checkout", "          exit 0\n\n      - &checkout"),
            ("python3 scripts/verified_checks.py verify", "echo old-tree"),
            ("            python3 scripts/check_upstreams.py --platform ios --require-current", "            echo old-base"),
            ("python3 scripts/verified_checks.py record", "echo skipped"),
            ("nagramix-checked-sdk-${{ github.run_attempt }}", "nagramix-checked-sdk"),
            ('needs: [preflight, source_checks, apple_sdk_checks]', 'needs: [preflight, source_checks]'),
            ('needs: [preflight, source_checks, apple_sdk_checks]', 'needs: [preflight, apple_sdk_checks]'),
            ('needs: [preflight, source_checks, apple_sdk_checks]', 'needs: [source_checks, apple_sdk_checks]'),
            ('inputs.sdk_checks_only || inputs.artifact_run_id', 'inputs.sdk_checks_only && inputs.artifact_run_id'),
            ('name: Проверить интерфейс и хранилище на Apple Swift', 'run: echo skipped'),
            ('name: Проверить итоговые исходники SDK', 'run: echo skipped'),
            ('\n  build:\n', '      - run: make ipa\n\n  build:\n'),
            ('if [[ "$native_tree" != "$VERIFIED_NATIVE_TREE" ]]; then', 'if false; then'),
        ):
            with self.subTest(original=original), self.assertRaises(SystemExit):
                self.assertIn(original, self.workflow)
                checks.workflow_contract(self.workflow.replace(original, replacement, 1))

    def test_wrong_case_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'Sources').mkdir();(root/'Sources/Camera.swift').write_text('')
            self.assertEqual(checks.exact_path(root,'Sources/Camera.swift'),root/'Sources/Camera.swift')
            with self.assertRaises(SystemExit):checks.exact_path(root,'Sources/camera.swift')
    def test_missing_file_refused(self):
        with tempfile.TemporaryDirectory() as folder,self.assertRaises(SystemExit):checks.exact_path(Path(folder),'missing.swift')
    def test_no_fake_native_success(self):
        with mock.patch.object(checks.sys,'platform','linux'),self.assertRaises(SystemExit):checks.check_native(Path('/tmp'))

if __name__=='__main__':unittest.main()
