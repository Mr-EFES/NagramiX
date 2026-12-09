"""Read the verified №281 inputs of the retained transcription follow-up."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1] / 'ios/upstream_13_5'
PATCH = PORT / 'retained-audio-on-device.patch'
CLOSED_CHANNEL_PATCH = PORT / 'closed-channel-repost.patch'
ROUND_VIDEO_PATCH = PORT / 'round-video-transcription.patch'


def checked_plan():
    plan = json.loads(PATCH.with_suffix('.json').read_text())
    base = json.loads((PORT / 'attachment-replacement-controller-api.json').read_text())
    assert plan['upstream_pin'] == base['upstream_pin'] and plan['base_tree'] == base['native_tree']
    assert plan['inputs'] and plan['inputs'].keys() == plan['outputs'].keys()
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def checked_closed_channel_plan(retained_audio):
    plan = json.loads(CLOSED_CHANNEL_PATCH.with_suffix('.json').read_text())
    assert plan['upstream_pin'] == retained_audio['upstream_pin'] and plan['base_tree'] == retained_audio['native_tree']
    assert plan['inputs'] and plan['inputs'].keys() == plan['outputs'].keys()
    assert all(retained_audio['outputs'][path] == digest for path, digest in plan['inputs'].items())
    assert hashlib.sha256(CLOSED_CHANNEL_PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def checked_round_video_plan():
    plan = json.loads(ROUND_VIDEO_PATCH.with_suffix('.json').read_text())
    base = json.loads((PORT / 'settings-v2-nagramix-position.json').read_text())
    assert plan['upstream_pin'] == base['upstream_pin'] and plan['base_tree'] == base['native_tree']
    assert plan['inputs'] and plan['inputs'].keys() == plan['outputs'].keys()
    assert hashlib.sha256(ROUND_VIDEO_PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def peel(source, env, paths):
    retained_audio = checked_plan()
    closed_channel = checked_closed_channel_plan(retained_audio)

    def git(*args):
        return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)

    previous = {}
    requested = set(paths)
    for plan, patch in ((checked_round_video_plan(), ROUND_VIDEO_PATCH),
                        (closed_channel, CLOSED_CHANNEL_PATCH), (retained_audio, PATCH)):
        selected = [path for path in sorted(requested & plan['outputs'].keys())
                    if git('ls-files', '--', path)
                    and hashlib.sha256(git('show', ':' + path)).hexdigest() == plan['outputs'][path]]
        if selected:
            git('apply', '--cached', '--reverse', '--whitespace=nowarn',
                *['--include=' + path for path in selected], patch)
        for path in selected:
            data = git('show', ':' + path)
            assert hashlib.sha256(data).hexdigest() == plan['inputs'][path], path
            previous[path] = data
    return previous


def previous_bytes(source, path):
    data = (source / path).read_bytes()
    plan = checked_plan()
    closed_channel = checked_closed_channel_plan(plan)
    round_video = checked_round_video_plan()
    if hashlib.sha256(data).hexdigest() not in (round_video['outputs'].get(path), closed_channel['outputs'].get(path), plan['outputs'].get(path)):
        return data
    with tempfile.TemporaryDirectory(prefix='before-retained-audio-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        command = ['git', '-C', str(source)]
        blob = subprocess.check_output([*command, 'hash-object', '-w', '--stdin'], input=data, env=env).decode().strip()
        subprocess.run([*command, 'update-index', '--add', '--cacheinfo', '100644', blob, path], env=env, check=True)
        return peel(source, env, [path])[path]
