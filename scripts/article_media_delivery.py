"""Verify that a mixed article keeps its attachments from upload to send and edit."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from retained_audio_on_device import PORT, peel_stages
from validate_local_copy_delivery import execute, run
from validate_quick_format import block

CORE = 'submodules/TelegramCore/Sources/'
CONTENT = CORE + 'PendingMessages/PendingMessageUploadedContent.swift'
UPLOADER = CORE + 'PendingMessages/UploadMediaToCloud.swift'
MEDIA_PREUPLOAD = CORE + 'State/MessageMediaPreuploadManager+Media.swift'
BYTE_PREUPLOAD = CORE + 'State/MessageMediaPreuploadManager.swift'
OUTBOX = CORE + 'State/PendingMessageManager.swift'
EDITOR = 'submodules/TelegramUI/Components/RichTextAttachmentScreen/Sources/RichTextAttachmentScreen.swift'
PATCH = PORT / 'article-media-delivery.patch'


def checked_plan():
    plan = json.loads(PATCH.with_suffix('.json').read_text())
    base = json.loads((PORT / 'profile-birthday-format.json').read_text())
    assert plan['upstream_pin'] == base['upstream_pin'] and plan['base_tree'] == base['native_tree']
    assert set(plan['inputs']) == set(plan['outputs']) == {CONTENT, UPLOADER, MEDIA_PREUPLOAD, BYTE_PREUPLOAD, OUTBOX, EDITOR}
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == plan['patch_sha256']
    return plan


def peel(source, env, paths):
    return peel_stages(source, env, paths, [(checked_plan(), PATCH)])


def previous_bytes(source, path, data):
    plan = checked_plan()
    if path not in plan['outputs']:
        return data
    digest = hashlib.sha256(data).hexdigest()
    if digest == plan['inputs'][path]:
        return data
    assert digest == plan['outputs'][path], path
    with tempfile.TemporaryDirectory(prefix='before-article-media-') as name:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(name) / 'index'))
        blob = subprocess.check_output(['git', 'hash-object', '-w', '--stdin'], input=data, cwd=source, env=env).decode().strip()
        run(['git', 'update-index', '--add', '--cacheinfo', '100644', blob, path], cwd=source, env=env)
        return peel(source, env, [path])[path]


def validate(source, swiftc, work):
    for path, digest in checked_plan()['outputs'].items():
        assert hashlib.sha256((source / path).read_bytes()).hexdigest() == digest, path
        run([swiftc, '-frontend', '-parse', source / path])

    content = (source / CONTENT).read_text()
    uploader = (source / UPLOADER).read_text()
    media_preupload = (source / MEDIA_PREUPLOAD).read_text()
    byte_preupload = (source / BYTE_PREUPLOAD).read_text()
    editor = (source / EDITOR).read_text()
    outbox = (source / OUTBOX).read_text()
    edit = (source / CORE / 'PendingMessages/RequestEditMessage.swift').read_text()

    assert 'copyResourceData(' in block(editor, 'private func applyPreuploadState(')
    assert 'moveResourceData(' not in block(editor, 'private func applyPreuploadState(')
    assert 'self.mediaRegistry.join(' in block(media_preupload, 'func mediaSignal(')
    force_branch = block(media_preupload, 'if forceReupload')
    assert 'self.mediaProducer(' in force_branch and 'forceReupload: true' in force_branch
    assert 'mediaRegistry' not in force_branch
    assert 'forceReupload: forceReupload' in block(media_preupload, 'private func mediaProducer(')
    assert 'forceRefresh: forceReupload' in block(uploader, 'private func uploadImageToCloud(')
    for marker in ('private func uploadImageToCloud(', 'func uploadFileToCloud('):
        body = block(uploader, marker)
        assert 'messageMediaPreuploadManager.upload(' in body and 'forceReupload: forceReupload' in body
    assert 'if !forceReupload, case let .resource(resource)' in byte_preupload
    assert 'forceReupload: forceReupload' in next(line for line in byte_preupload.splitlines() if 'subscriber.putNext(context.upload(' in line)
    assert 'if !forceReupload, let uploaded' in block(content, 'func richMessageContentToUpload(')
    assert 'forceReupload: forceReupload' in block(content, 'func richMessageContentToUpload(')
    assert 'uploadedRichMessage(' in block(edit, 'private func requestEditMessageInternal(')
    assert 'forceReupload: true' in block(edit, 'func requestEditMessage(')
    assert 'switch sendContent {' in outbox
    assert 'richMessage: apiRichMessage)' in outbox

    outbox_route, = (line.strip() for line in outbox.splitlines() if line.strip().startswith('let sendContent ='))
    fixture = (Path(__file__).with_name('tests') / 'NagramiXArticleMediaDelivery.swift').read_text()
    code = fixture.replace('// OUTBOX_ROUTE', outbox_route).replace('// ASSEMBLY', '\n\n'.join(
        block(content, marker) for marker in ('enum UploadedRichMedia', 'func assembleInputRichMessage(')
    ))
    for result in execute(swiftc, work, 'ArticleMediaDelivery', code):
        print(result['mode'], result['output'], flush=True)
