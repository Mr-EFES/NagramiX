#!/usr/bin/env python3
"""Check the real author selection and menu routing on a deterministic UI boundary."""
import argparse
from pathlib import Path
import tempfile

from late_source_stages import LATE_SOURCE_STAGES, verified_prefix
from validate_local_copy_delivery import run
from validate_quick_format import block
from validate_upstream_13_2_release import checked_plan

STAGE = 'author_selection_transition'
UI = 'submodules/TelegramUI/Sources/'
LOAD = UI + 'Chat/ChatControllerLoadDisplayNode.swift'
MENUS = UI + 'ChatInterfaceStateContextMenus.swift'
CONTROLLER = UI + 'ChatController.swift'
INTERFACE = 'submodules/ChatPresentationInterfaceState/Sources/ChatPanelInterfaceInteraction.swift'
DISPOSABLES = 'submodules/SSignalKit/SwiftSignalKit/Source/Disposable.swift'


def fixture(source: Path, *, shared_menu: bool = False, archived_menu: bool = False) -> str:
    load = (source / LOAD).read_text()
    menus = (source / MENUS).read_text()
    routing = (source / INTERFACE).read_text()
    callback_type = next(
        line.split(': ', 1)[1] for line in routing.splitlines() if 'public let selectMessagesByAuthor:' in line
    )
    controller = (source / CONTROLLER).read_text()
    assert 'self.nagramiXCancelAuthorSelection()' in block(controller, '    override public func viewDidDisappear(')
    assert 'self.nagramiXCancelAuthorSelection()' in block(load, '    func reloadChatLocation(')
    ordinary = block(load, 'beginMessageSelection: { [weak self]')
    assert ('nagramiXPostSelectionIds(messageIds)' in ordinary) == (not shared_menu)
    assert 'nagramiXCommitMessageSelection(messageIds, completion: completion)' in ordinary

    declarations = (source / DISPOSABLES).read_text()
    disposables = '\n'.join(block(declarations, name) for name in (
        'public protocol Disposable:', 'public final class ActionDisposable', 'public final class MetaDisposable',
        'public final class DisposableSet',
    ))
    start = load.index('private final class NagramiXAuthorSelectionPresentation')
    end = load.index('    func reloadChatLocation(', start)
    wiring = block(load, 'selectMessagesByAuthor: { [weak self]').removeprefix('selectMessagesByAuthor: ')
    occurrences = menus.split('text: chatPresentationInterfaceState.strings.nagramiXSelectFromAuthor')
    assert not archived_menu or shared_menu
    assert len(occurrences) == (3 if archived_menu or not shared_menu else 2)
    if archived_menu:
        archived = block(menus, 'if archivedAttribute != nil && !nagramiXTemporaryActions {')
        assert archived.count('text: chatPresentationInterfaceState.strings.nagramiXSelectFromAuthor') == 1
        assert 'selectMessagesByAuthor(authorId, action)' in archived
    if shared_menu:
        entry = block(menus, 'if !isPinnedMessages, !isReplyThreadHead, data.canSelect {')
        assert 'NagramiXTabSettings.current.showSelectByAuthor, let authorId = message.author?.id' in entry
        assert 'nagramiXCanProcessOrdinaryMessage(message)' not in entry
        assert 'chat.context.engine.messages.nagramiXLocalMessages(localIds)' in load
    actions = [block(text, 'action: { action in').removeprefix('action: ') for text in (
        part.split('})))', 1)[0] + '}' for part in occurrences[1:]
    )]
    # Exercise the actual live route and the restored local archived route.
    # shared_menu selects the 13.5 public/local-message producer boundary.
    presentation = load[start:end] + f'''
    func checkAuthorFlow(_ authorId: EnginePeer.Id, _ action: ContextMenuActionItem.Action, archived: Bool = false) {{
        let callback: {callback_type} = {wiring}
        guard let selectMessagesByAuthor = callback else {{ return }}
        let route: (ContextMenuActionItem.Action) -> Void
        if archived {{ route = {actions[-1]} }} else {{ route = {actions[0]} }}
        route(action)
    }}
}}
'''
    test = (Path(__file__).with_name('tests') / 'NagramiXAuthorSelectionTransition.swift').read_text()
    if shared_menu:
        producer = (source / 'submodules/TelegramCore/Sources/TelegramEngine/Messages/NagramiXLocalMessageData.swift').read_text()
        actual = block(producer, '    func nagramiXLocalMessages(')
        test = test.replace('// ACTUAL_LOCAL_MESSAGES_BODY', actual.split('{', 1)[1].rsplit('}', 1)[0])
    return test.replace('// ACTUAL_AUTHOR_PRESENTATION', disposables + '\n' + presentation, 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True, type=Path)
    args = parser.parse_args()

    plan = checked_plan(STAGE)
    assert verified_prefix(args.source) == LATE_SOURCE_STAGES.index(STAGE) + 1
    for name in plan['inputs']:
        run([args.swiftc, '-frontend', '-parse', args.source / name], timeout=60)

    check_transitions(args.source, args.swiftc)


def check_transitions(tree: Path, swiftc: Path, *, shared_menu: bool = False, archived_menu: bool = False) -> None:
    with tempfile.TemporaryDirectory(prefix='author-selection-transition-') as folder:
        work = Path(folder)
        source = work / 'AuthorSelection.swift'
        source.write_text(fixture(tree, shared_menu=shared_menu, archived_menu=archived_menu))
        platform_flags = ['-D', 'NAGRAMIX_135'] if shared_menu else []
        for mode, flags in [('debug', []), ('optimized', ['-O'])]:
            binary = work / f'author-selection-{mode}'
            run([swiftc, *platform_flags, '-swift-version', '5', '-warnings-as-errors', '-parse-as-library',
                 '-module-cache-path', work / 'cache', *flags, source, '-o', binary], timeout=90)
            result = run([binary], timeout=30)
            print(f'{mode}: {result.stdout.strip()}', flush=True)


if __name__ == '__main__':
    main()
