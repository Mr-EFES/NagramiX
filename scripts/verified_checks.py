"""Reuse a completed six-check run only for a matching, manually requested test IPA."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile


WORKFLOW = 'build-unsigned-ipa.yml'
CHECKS = {
    'apple_sdk_checks', 'preflight', 'source_checks (foundation)',
    'source_checks (file_caption_wire_spacing)', 'source_checks (recording_start_recovery)',
    'source_checks (wide_channel_post_consistency)',
}
SKIPPED = {'build', 'Проверить IPA для публикации Mr_EFES'}
PREFIX = 'nagramix-checked-sdk-'
FILE = 'verified-sdk.json'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def verify(run_id, expected, api):
    require(re.fullmatch(r'[1-9][0-9]{0,19}', run_id), 'Invalid checks run ID')
    path = 'runs/' + run_id
    run = api(path)
    require(run['id'] == int(run_id) and run['event'] == 'workflow_dispatch'
            and run['status'] == 'completed' and run['conclusion'] == 'success'
            and run['head_branch'] == 'main' and run['head_sha'] == expected['sha']
            and run['repository']['full_name'] == run['head_repository']['full_name'] == expected['repository']
            and run['actor']['login'] == run['triggering_actor']['login'] == 'Mr-EFES'
            and run['path'] == '.github/workflows/' + WORKFLOW
            and run['workflow_id'] == api('workflows/' + WORKFLOW)['id'], 'Incompatible checks run')

    # Never substitute an older success for a failed or incomplete retry.
    page = api(path + '/jobs?filter=latest&per_page=100')
    jobs = {job['name']: job for job in page['jobs']}
    require(page['total_count'] == len(page['jobs']) == len(jobs) and jobs.keys() == CHECKS | SKIPPED,
            'Incomplete or ambiguous checks run')
    for name, job in jobs.items():
        require(job['run_id'] == run['id'] and job['status'] == 'completed' and job['head_sha'] == expected['sha']
                and job['conclusion'] == ('success' if name in CHECKS else 'skipped'), name)
    sdk = jobs['apple_sdk_checks']
    passed = {step['name'] for step in sdk['steps']
              if step['status'] == 'completed' and step['conclusion'] == 'success'}
    require({'Зафиксировать проверенные исходники SDK', 'Сохранить результат проверок SDK'} <= passed,
            'Missing SDK verification')

    # A retry of another job preserves the successful SDK job's original timestamps.
    # Pick only the receipt produced while that specific SDK job was running.
    page = api(path + '/artifacts?per_page=100')
    candidates = [item for item in page['artifacts'] if item['name'].startswith(PREFIX)
                  and sdk['started_at'] <= item['created_at'] <= sdk['completed_at']]
    require(page['total_count'] == len(page['artifacts']) and len(candidates) == 1, 'Expected one SDK receipt')
    artifact = candidates[0]
    attempt = int(artifact['name'][len(PREFIX):])
    require(1 <= attempt <= run['run_attempt'] and not artifact['expired']
            and artifact['workflow_run']['id'] == run['id']
            and artifact['workflow_run']['head_sha'] == expected['sha']
            and 0 < artifact['size_in_bytes'] <= 65536, 'Invalid SDK artifact')
    data = api(f"artifacts/{artifact['id']}/zip")
    require(len(data) == artifact['size_in_bytes']
            and 'sha256:' + hashlib.sha256(data).hexdigest() == artifact['digest'], 'Invalid SDK digest')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        require(archive.namelist() == [FILE] and archive.getinfo(FILE).file_size <= 16384, 'Invalid SDK archive')
        receipt = json.loads(archive.read(FILE))
    tree = receipt.pop('native_tree', '')
    require(re.fullmatch('[0-9a-f]{40}', tree)
            and receipt == dict(expected, run_id=run_id, attempt=attempt), 'Different sources, SDK or check options')
    return tree


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def main(mode):
    env = os.environ
    require(env['GITHUB_REF'] == 'refs/heads/main' and env['GITHUB_REPOSITORY'] == 'Mr-EFES/NagramiX'
            and env['GITHUB_ACTOR'] == env['GITHUB_TRIGGERING_ACTOR'] == 'Mr-EFES', 'Unexpected owner or branch')
    report = json.loads((Path(env['RUNNER_TEMP']) / 'build-environment.json').read_text())['native_environment']
    expected = dict(repository=env['GITHUB_REPOSITORY'], sha=env['GITHUB_SHA'],
                    upstream=command('git', '-C', 'Telegram-iOS', 'rev-parse', 'HEAD'),
                    xcode=report['xcode'], iphoneos_sdk=report['iphoneos_sdk'],
                    swift=command('xcrun', 'swiftc', '--version'),
                    extended=json.loads(env['EXTENDED_TESTS']), share=json.loads(env['SHARE_EXTENSION']))
    if mode == 'record':
        receipt = dict(expected, run_id=env['GITHUB_RUN_ID'], attempt=int(env['GITHUB_RUN_ATTEMPT']),
                       native_tree=env['VERIFIED_NATIVE_TREE'])
        (Path(env['RUNNER_TEMP']) / FILE).write_text(json.dumps(receipt, sort_keys=True))
    elif mode == 'verify':
        def api(endpoint):
            data = subprocess.check_output(['gh', 'api', f"repos/{expected['repository']}/actions/{endpoint}"])
            return data if endpoint.endswith('/zip') else json.loads(data)

        print(verify(env['CHECKS_RUN_ID'], expected, api))
    else:
        raise ValueError(mode)


if __name__ == '__main__':
    main(sys.argv[1])
