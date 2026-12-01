#!/usr/bin/env python3
"""Check media visibility across Swift modules and exercise the final caption edit path."""
import argparse
from pathlib import Path
import subprocess
import tempfile

import validate_attachment_caption_preservation as captions
from validate_local_copy_delivery import execute, run
from validate_quick_format import block
from validate_release_095_apple_preflight import canonical_projection
from validate_upstream_13_2_release import OVERLAY, checked_plan, digest, guard_checks

STAGE = 'caption_edit_compile'
ALIASES = 'submodules/TelegramCore/Sources/TelegramEngine/Utils/EnginePostboxCoding.swift'
PANEL = 'submodules/ChatPresentationInterfaceState/Sources/ChatPanelInterfaceInteraction.swift'
HELPERS = ('private func nagramiXContentIncludingAttachment(', 'private func nagramiXEditableCaptionMedia(')


def check_media_scope(swiftc, work, alias, before, after):
    # Model only module visibility here. The runtime fixture below executes both actual helpers.
    flags = [swiftc, '-swift-version', '5', '-warnings-as-errors', '-I', work,
             '-module-cache-path', work / 'cache']
    for module, declarations in [('Postbox', 'public protocol Media: AnyObject {}'),
                                 ('TelegramCore', 'import Postbox\n' + alias)]:
        path = work / (module + '.swift')
        path.write_text(declarations + '\n')
        run([*flags, '-emit-module', '-module-name', module, path,
             '-emit-module-path', work / (module + '.swiftmodule')])

    probe = work / 'CaptionSignatures.swift'
    for source in (before, after):
        imports = [line for line in source.splitlines() if line in ('import Postbox', 'import TelegramCore')]
        signatures = [block(source, marker).split('{', 1)[0] + '{ fatalError() }' for marker in HELPERS]
        probe.write_text('\n'.join([*imports, 'struct ChatInputContent {}', 'struct RichTextMessageAttribute {}', *signatures]))
        command = [*flags, '-typecheck', probe]
        if source == before:
            result = subprocess.run(command, capture_output=True, text=True)
            assert result.returncode != 0 and result.stderr.count("error: cannot find type 'Media' in scope") >= 2, result.stderr
        else:
            run(command)


def validate(source, swiftc, work):
    plan = checked_plan(STAGE)
    for name, expected in {**plan['guards'], **plan['outputs']}.items():
        assert digest(source / name) == expected, name
    print('Guard checks:', len(guard_checks(source, STAGE, plan, work / 'guards')), flush=True)
    before = (OVERLAY / plan['previous'][captions.EDIT]).read_text()
    after = (source / captions.EDIT).read_text()
    alias = 'public typealias EngineRawMedia = Media'
    assert alias in (source / ALIASES).read_text().splitlines()
    assert 'import Postbox' not in after
    panel = (source / PANEL).read_text()
    for label, local in [('setupEditMessage', 'setupEditMessage'), ('editMessage', 'submitEditedMessage')]:
        prefix = '    public let ' + label + ': '
        signature, = [line[len(prefix):] for line in panel.splitlines() if line.startswith(prefix)]
        declaration = '        let ' + local + ': ' + signature + ' = {'
        old_body = block(before, '}, ' + label + ': {').partition('{')[2]
        assert block(after, declaration).partition('{')[2] == old_body, label
        assert after.count('}, ' + label + ': ' + local + ',') == 1, label
    run([swiftc, '-frontend', '-parse', source / captions.EDIT])
    check_media_scope(swiftc, work, alias, before, after)
    originals = captions.PreviousFiles(source, checked_plan(captions.STAGE))
    code = alias.removeprefix('public ') + '\n' + captions.fixture(source, originals, False)
    for result in execute(swiftc, work, 'CaptionEditing', code):
        print(result['mode'], result['output'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--canonical', action='store_true')
    mode.add_argument('--source', type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='caption-edit-compile-') as tmp:
        work = Path(tmp)
        source = args.source
        if args.canonical:
            source = work / 'source'
            canonical_projection(source, STAGE)
        validate(source, args.swiftc, work)
