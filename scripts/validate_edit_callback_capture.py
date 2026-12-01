#!/usr/bin/env python3
"""Check the edit alert and both nested callbacks with the captures from TelegramUI."""
import argparse
from pathlib import Path
import tempfile

from validate_local_copy_delivery import execute, run
from validate_quick_format import block
from validate_release_095_apple_preflight import canonical_projection
from validate_upstream_13_2_release import OVERLAY, checked_plan, digest, guard_checks

STAGE = 'edit_callback_capture'
EDIT = 'submodules/TelegramUI/Sources/Chat/ChatControllerLoadDisplayNode.swift'
CHAT = 'submodules/TelegramUI/Sources/ChatController.swift'


def validate(source, swiftc, work):
    plan = checked_plan(STAGE)
    for name, expected in {**plan['guards'], **plan['outputs']}.items():
        assert digest(source / name) == expected, name
    print('Guard checks:', len(guard_checks(source, STAGE, plan, work / 'guards')), flush=True)
    before = (OVERLAY / plan['previous'][EDIT]).read_text()
    after = (source / EDIT).read_text()
    old = 'presentVoiceMessageDiscardAlert(action: {\n                    if let message = strongSelf.chatDisplayNode.historyNode.messageInCurrentHistoryView(messageId)'
    new = old.replace('action: {', 'action: { [strongSelf] in')
    assert before.count(old) == 1 and before.replace(old, new) == after
    validate_callbacks(source, swiftc, work)


def validate_callbacks(source, swiftc, work):
    after = (source / EDIT).read_text()
    assert 'action: @escaping () -> Void' in block((source / CHAT).read_text(), '    func presentVoiceMessageDiscardAlert(')
    edit = block(after, '        let setupEditMessage:')
    # Use the actual capture lists in the Swift lifetime probe. A missing capture in a grandparent
    # closure is diagnosed by the iPhoneOS compiler even if the leaf closures pass a syntax check.
    captures = [
        ('SETUP', '-> Void = { ', ' messageId, completion in'),
        ('ALERT', 'presentVoiceMessageDiscardAlert(action: { ', ' in'),
        ('OPEN', 'let open: (EngineRawMessage) -> Void = { ', ' message in'),
        ('FULL', '.startStrict(next: { ', ' full in'),
    ]
    fixture = (Path(__file__).with_name('tests') / 'NagramiXEditCallbackCapture.swift').read_text()
    for marker, start, end in captures:
        line, = [line for line in edit.splitlines() if start in line and line.endswith(end)]
        capture = line.split(start, 1)[1][:-len(end)]
        assert capture == {'SETUP': '[weak self]', 'ALERT': '[strongSelf]',
                           'OPEN': '[weak strongSelf]', 'FULL': '[weak strongSelf]'}[marker]
        assert fixture.count('/* ' + marker + ' */') == 1
        fixture = fixture.replace('/* ' + marker + ' */', capture)
    run([swiftc, '-frontend', '-parse', source / EDIT])
    for result in execute(swiftc, work, 'EditCallbackCapture', fixture):
        print(result['mode'], result['output'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--canonical', action='store_true')
    mode.add_argument('--source', type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='edit-callback-capture-') as tmp:
        work = Path(tmp)
        source = args.source
        if args.canonical:
            source = work / 'source'
            canonical_projection(source, STAGE)
        validate(source, args.swiftc, work)
