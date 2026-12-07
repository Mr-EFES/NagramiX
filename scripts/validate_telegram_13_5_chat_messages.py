#!/usr/bin/env python3
"""Check exported chat helpers, reset types and asynchronous capture ownership.

UIKit and the whole ChatController initializer still require the Apple SDK.
The export probe crosses a real Swift module boundary, using the production
privacy sources; its Message value is a bounded permission-result adapter.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap

from validate_local_copy_delivery import execute
from validate_quick_format import block
from swift_member_code import code_view
from chat_interaction_arguments import reverse_arguments
from full_244_parity import reverse_parity, checked_plan as parity_plan
from deleted_media_interactions import checked_plan as deleted_plan
from voice_file_export import checked_plan as voice_plan
from unified_attachment_replacement import previous_bytes as before_attachment_replacement

ROOT = Path(__file__).resolve().parents[1]
COPY = 'submodules/TelegramCore/Sources/Utils/NagramiXContentCopy.swift'
CHAT = 'submodules/TelegramUI/Sources/ChatController.swift'
NODE = 'submodules/TelegramUI/Sources/ChatControllerNode.swift'
SELECTION = 'sdk-text-selection-typing'


def reverse_selection(source, env):
    port = ROOT / 'ios/upstream_13_5'
    plan = json.loads((port / (SELECTION + '.json')).read_text())
    patch = port / (SELECTION + '.patch')
    assert hashlib.sha256(patch.read_bytes()).hexdigest() == plan['patch_sha256']
    run(['git', 'apply', '--cached', '--reverse', '--whitespace=nowarn', patch], cwd=source, env=env)
    before = subprocess.check_output(['git', 'show', ':' + CHAT], cwd=source, env=env)
    assert hashlib.sha256(before).hexdigest() == plan['inputs'][CHAT]
    return before.decode()


def run(command, **kwargs):
    result = subprocess.run(list(map(str, command)), capture_output=True, text=True, **kwargs)
    assert result.returncode == 0, result.stdout + result.stderr
    return result


def check_lifetime_weak_storage(code):
    """Keep probe weak references in stored properties, as required on Apple Swift.

    This is a narrow fixture contract, not a general Swift parser or SDK check.
    A local weak variable can acquire a new warnings-as-errors diagnostic even
    while the older Linux compiler accepts it.
    """
    view = code_view(code)
    types = {match.end() - 1 for match in re.finditer(r'\b(?:class|struct|enum)\s+(?!func\b)\w+[^{}]*\{', view)}
    scope = []
    fields = 0
    for token in re.finditer(r'[{}]|\bweak\s+(?:var|let)\s+\w+', view):
        value = token.group()
        if value == '{': scope.append(token.start())
        elif value == '}':
            assert scope, 'Unbalanced lifetime fixture'
            scope.pop()
        else:
            assert scope and scope[-1] in types, 'Local weak lifetime probe must use an object stored property: ' + value
            fields += 1
    assert not scope, 'Unbalanced lifetime fixture'
    return fields


def export_checks(source, swiftc, folder):
    helper = block((source / COPY).read_text(), 'public func nagramiXAllowsProtectedContentExport(')
    aliases = (source / 'submodules/TelegramCore/Sources/TelegramEngine/Utils/EnginePostboxCoding.swift').read_text()
    alias, = [line for line in aliases.splitlines() if line.startswith('public typealias EngineRawMessage =')]
    chat = (source / CHAT).read_text()
    call = re.search(r'nagramiXAllowsProtectedContentExport\(message\)', chat).group(0)
    settings = source / 'submodules/NagramiXMediaSettings/Sources'
    settings_files = [settings / name for name in ('NagramiXPrivacySettings.swift', 'NagramiXReadModeSettings.swift', 'NagramiXGhostSettings.swift')]
    core = 'import NagramiXMediaSettings\npublic struct Message { public let nagramiXAllowsContentCopy: Bool; public init(_ allowed: Bool) { self.nagramiXAllowsContentCopy = allowed } }\n' + alias + '\n'
    ui = '''import Foundation
import NagramiXMediaSettings
import TelegramCore
@main struct ExportProbe {
 static func main() {
  for free in [false,true] {
   NagramiXPrivacySettings.update { $0[.screenshotBypass] = free }
   for allowed in [false,true] {
    let message = EngineRawMessage(allowed)
    precondition(ACTUAL_CALL == (free && allowed))
   }
  }
  UserDefaults.standard.removeObject(forKey: "nagramix.privacy.individual.v2")
  print("public export helper: 4 permission combinations passed")
 }
}
'''.replace('ACTUAL_CALL', call)
    results = []
    extension = '.dylib' if sys.platform == 'darwin' else '.so'
    for mode, flags in [('debug', []), ('optimized', ['-O'])]:
        build = folder / mode
        build.mkdir()
        common = [swiftc, '-swift-version', '5', '-parse-as-library', '-warnings-as-errors', '-module-cache-path', build / 'cache', *flags]
        run([*common, '-emit-library', '-emit-module', '-module-name', 'NagramiXMediaSettings', *settings_files,
             '-emit-module-path', build / 'NagramiXMediaSettings.swiftmodule', '-o', build / ('libNagramiXMediaSettings' + extension)])
        core_file = build / 'Core.swift'
        core_file.write_text(core + helper)
        run([*common, '-I', build, '-L', build, '-lNagramiXMediaSettings', '-emit-library', '-emit-module', '-module-name', 'TelegramCore', core_file,
             '-emit-module-path', build / 'TelegramCore.swiftmodule', '-o', build / ('libTelegramCore' + extension)])
        ui_file = build / 'Export.swift'
        ui_file.write_text(ui)
        run([*common, '-I', build, '-L', build, '-lTelegramCore', '-lNagramiXMediaSettings', '-Xlinker', '-rpath', '-Xlinker', build, ui_file, '-o', build / 'probe'])
        result = run([build / 'probe'], env=dict(os.environ, XDG_CONFIG_HOME=str(build / 'preferences')))
        results.append({'mode': mode, 'output': result.stdout.strip()})
        for label, declaration in [('missing', ''), ('internal', helper.replace('public func ', 'func ', 1))]:
            rejected = build / label
            rejected.mkdir()
            core_file.write_text(core + declaration)
            run([*common, '-I', build, '-emit-module', '-module-name', 'TelegramCore', core_file,
                 '-emit-module-path', rejected / 'TelegramCore.swiftmodule'])
            result = subprocess.run(list(map(str, [*common, '-I', rejected, '-I', build, '-typecheck', ui_file])), capture_output=True, text=True)
            assert result.returncode != 0 and 'nagramiXAllowsProtectedContentExport' in result.stderr, result.stderr
            results.append({'mode': mode, 'export_counterexample_rejected': label})
    return results


def reset_and_capture_fixture(source, plan):
    chat = (source / CHAT).read_text()
    clear = block(chat, 'let clearReply: (ChatPresentationInterfaceState) -> ChatPresentationInterfaceState =')
    # CI need not contain the intermediate tree computed on the author's host.
    # Reconstruct the verified input blobs from the actual current index.
    with tempfile.TemporaryDirectory(prefix='chat-input-index-') as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / 'index'))
        tree = subprocess.check_output(['git', 'write-tree'], cwd=source).decode().strip()
        run(['git', 'read-tree', tree], cwd=source, env=env)
        reverse_parity(source, env, paths=set(plan['inputs']) & parity_plan()['inputs'].keys())
        reverse_arguments(source, env)
        reverse_selection(source, env)
        run(['git', 'apply', '--cached', '--reverse', '--whitespace=nowarn',
             ROOT / 'ios/upstream_13_5/sdk-chat-message-compatibility.patch'], cwd=source, env=env)
        previous_sources = {}
        for path, digest in plan['inputs'].items():
            data = subprocess.check_output(['git', 'show', ':' + path], cwd=source, env=env)
            assert hashlib.sha256(data).hexdigest() == digest, path
            previous_sources[path] = data.decode()
    previous = previous_sources[CHAT]
    old_line, = [line for line in previous.splitlines() if 'withUpdatedReplyMessageSubject(nil).withUpdatedSendMessageEffect(nil).withUpdatedPostSuggestionState(nil)' in line
                 and 'completion: completion)' in line and 'interactive: true' in line]
    old = block(old_line, '{ $0.updatedInterfaceState(')
    state = (source / 'submodules/ChatInterfaceState/Sources/ChatInterfaceState.swift').read_text()
    names = ('withUpdatedReplyMessageSubject', 'withUpdatedSendMessageEffect', 'withUpdatedPostSuggestionState')
    signatures = {name: next(line.strip().removeprefix('public ') for line in state.splitlines() if 'public func ' + name + '(' in line) for name in names}
    declaration, = [line.strip() for line in (source / 'submodules/TelegramUI/Components/ChatControllerInteraction/Sources/ChatControllerInteraction.swift').read_text().splitlines() if 'public var nagramiXEditMessageOnDoubleTap:' in line]
    assert ': (EngineRawMessage) -> Bool' in declaration
    assert 'controllerInteraction.nagramiXEditMessageOnDoubleTap = { [weak self] (message: EngineRawMessage) -> Bool in' in chat
    assert 'let controllerInteraction: ChatControllerInteraction = ChatControllerInteraction(' in chat
    node = (source / NODE).read_text()
    finish = block(node, 'let finishNativeSend: () -> Void =')
    old_node = previous_sources[NODE]
    before = block(old_node, 'let finishNativeSend: () -> Void =')
    assert before.replace('= {', '= { [self] in', 1) == finish
    assert 'self.setupSendActionOnViewUpdate({ [weak self] in' in finish
    code = STATE_CAPTURE.replace('// CLEAR_REPLY', clear).replace('// OLD_RESET', old)
    for name, signature in signatures.items():
        code = code.replace('// ' + name, signature)
    code = code.replace('// FINISH_HEADER', finish.splitlines()[0])
    return code


def selection_fixture(source):
    chat = (source / CHAT).read_text()
    with tempfile.TemporaryDirectory(prefix='selection-input-index-') as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / 'index'))
        tree = subprocess.check_output(['git', 'write-tree'], cwd=source).decode().strip()
        run(['git', 'read-tree', tree], cwd=source, env=env)
        chat = reverse_arguments(source, env)
        previous = reverse_selection(source, env)
    marker = 'performTextSelectionAction: { [weak self] message, canCopy, text, entities, action in'
    old = block(previous, marker)
    prefix = marker + '\n            guard let self else {\n                return\n            }\n'
    assert old.startswith(prefix)
    method = block(chat, '    private func nagramiXPerformTextSelectionAction(')
    old_body = textwrap.dedent(old[len(prefix):-1]).strip('\n')
    new_body = textwrap.dedent(method.split('\n', 1)[1].rsplit('\n', 1)[0]).strip('\n')
    assert old_body == new_body, 'Text selection action body changed during extraction'
    route = block(chat, marker)
    assert route == marker + '\n            self?.nagramiXPerformTextSelectionAction(message: message, canCopy: canCopy, text: text, entities: entities, action: action)\n        }'
    anchor = '    func updateChatPresentationInterfaceState(animated: Bool = true,'
    expected = previous.replace(old, route, 1).replace(anchor, method + '\n    \n' + anchor, 1)
    assert expected == chat, 'Unexpected native changes outside the extracted handler'
    interaction = (source / 'submodules/TelegramUI/Components/ChatControllerInteraction/Sources/ChatControllerInteraction.swift').read_text()
    declaration, = [line.strip() for line in interaction.splitlines() if 'public let performTextSelectionAction:' in line]
    callback_type = declaration.split(': ', 1)[1]
    assert callback_type == '(EngineRawMessage?, Bool, NSAttributedString, [MessageTextEntity]?, TextSelectionAction) -> Void'
    alias, = [line for line in (source / 'submodules/TelegramCore/Sources/TelegramEngine/Utils/EnginePostboxCoding.swift').read_text().splitlines() if line.startswith('public typealias EngineRawMessage =')]
    action = block((source / 'submodules/TextSelectionNode/Sources/TextSelectionNode.swift').read_text(), 'public enum TextSelectionAction: Equatable')
    call, = [line.strip() for line in method.splitlines() if 'interactive: true, clearReply, completion: completion)' in line]
    state = (source / 'submodules/ChatInterfaceState/Sources/ChatInterfaceState.swift').read_text()
    code = SELECTION_BOUNDARY
    for name in ('withUpdatedReplyMessageSubject', 'withUpdatedSendMessageEffect', 'withUpdatedPostSuggestionState'):
        signature = next(line.strip().removeprefix('public ') for line in state.splitlines() if 'public func ' + name + '(' in line)
        code = code.replace('// ' + name, signature)
    replacements = {
        'ACTION': action, 'MESSAGE_ALIAS': alias, 'CALLBACK_TYPE': callback_type,
        'METHOD_HEADER': method.splitlines()[0], 'ROUTE': route.removeprefix('performTextSelectionAction: '),
        'CLEAR': block(method, 'let clearReply: (ChatPresentationInterfaceState) -> ChatPresentationInterfaceState ='),
        'CALL': call,
        'ANIMATED_UPDATE': update_method(chat, anchor),
        'TRANSITION_UPDATE': update_method(chat, '    func updateChatPresentationInterfaceState(transition: ContainedViewLayoutTransition,'),
    }
    for marker, value in replacements.items():
        code = code.replace('// ' + marker, value)
    return code


def update_method(chat, marker):
    """Default closure arguments precede the method's opening body brace."""
    assert chat.count(marker) == 1
    start = chat.index(marker)
    newline = chat.index('\n', start)
    brace = chat.rfind('{', start, newline)
    assert chat[brace:newline] == '{'
    depth = 1
    for end in range(newline + 1, len(chat)):
        if chat[end] == '{': depth += 1
        elif chat[end] == '}': depth -= 1
        if depth == 0:
            return chat[start:end + 1]
    raise AssertionError(marker)


SELECTION_BOUNDARY = r'''
import Foundation
// ACTION
public struct Message: Equatable { let id: Int }
// MESSAGE_ALIAS
struct MessageTextEntity: Equatable { let id: Int }
enum Curve: Equatable { case spring }
enum ContainedViewLayoutTransition: Equatable { case immediate; case animated(duration: Double, curve: Curve) }
struct ChatInterfaceState: Equatable {
 typealias ReplyMessageSubject = Int
 typealias PostSuggestionState = Int
 var replyMessageSubject: ReplyMessageSubject?
 var sendMessageEffect: Int64?
 var postSuggestionState: PostSuggestionState?
 var preservedDraft: Int
 // withUpdatedReplyMessageSubject
  var copy=self; copy.replyMessageSubject=replyMessageSubject; return copy
 }
 // withUpdatedSendMessageEffect
  var copy=self; copy.sendMessageEffect=sendMessageEffect; return copy
 }
 // withUpdatedPostSuggestionState
  var copy=self; copy.postSuggestionState=postSuggestionState; return copy
 }
}
struct ChatPresentationInterfaceState: Equatable {
 var interfaceState: ChatInterfaceState
 var preservedThread: Int
 func updatedInterfaceState(_ f:(ChatInterfaceState)->ChatInterfaceState)->ChatPresentationInterfaceState {
  var copy=self; copy.interfaceState=f(copy.interfaceState); return copy
 }
}
typealias SelectionCallback = // CALLBACK_TYPE
final class SelectionOwnerHolder { weak var value: SelectionOwner? }
final class SelectionOwner {
 var record: SelectionCallback = { _,_,_,_,_ in }
 var state=ChatPresentationInterfaceState(interfaceState:ChatInterfaceState(replyMessageSubject:1,sendMessageEffect:2,postSuggestionState:3,preservedDraft:77),preservedThread:88)
 var applied: ContainedViewLayoutTransition?
 // METHOD_HEADER
  self.record(message,canCopy,text,entities,action)
 }
 func makeHandler()->SelectionCallback {
  let callback: SelectionCallback = // ROUTE
  return callback
 }
 func clear(completion: @escaping (ContainedViewLayoutTransition?) -> Void) {
  // CLEAR
  // CALL
 }
 // ANIMATED_UPDATE
 // TRANSITION_UPDATE
}
func updateChatPresentationInterfaceStateImpl(selfController: SelectionOwner, transition: ContainedViewLayoutTransition, interactive: Bool, force: Bool, saveInterfaceState: Bool, _ f:(ChatPresentationInterfaceState)->ChatPresentationInterfaceState, completion:@escaping(ContainedViewLayoutTransition)->Void) {
 precondition(interactive && !force && !saveInterfaceState)
 selfController.state=f(selfController.state);selfController.applied=transition;completion(transition)
}
var checks=0
func check(_ value:@autoclosure()->Bool,_ label:String){checks += 1;if !value(){print("FAIL "+label);exit(91)}}
@main struct SelectionBoundaryTests {
 static func main() {
  var owner:SelectionOwner?=SelectionOwner()
  let holder=SelectionOwnerHolder();holder.value=owner
  let handler=owner!.makeHandler()
  var calls=0
  for message in [EngineRawMessage?.none,EngineRawMessage(id:42)] {for canCopy in [false,true] {for entities in [[MessageTextEntity]?.none,[MessageTextEntity(id:9)]] {
   for action in [TextSelectionAction.copy,.share,.lookup,.speak,.translate,.quote(range:1..<3)] {
    let text=NSAttributedString(string:"selected 😀 text")
    owner!.record={received,allowed,attributed,receivedEntities,receivedAction in
     calls += 1
     check(received==message && allowed==canCopy && attributed==text && receivedEntities==entities && receivedAction==action,"all five action arguments preserved")
    }
    handler(message,canCopy,text,entities,action)
   }
  }}}
  check(calls==48,"six actions routed in all input combinations")
  var completionCalls=0
  owner!.clear { transition in
   completionCalls += 1
   check(transition == .animated(duration:0.4,curve:.spring),"nonoptional native transition passed to optional completion")
  }
  let state=owner!.state
  check(state.interfaceState.replyMessageSubject==nil && state.interfaceState.sendMessageEffect==nil && state.interfaceState.postSuggestionState==nil,"actual clear caller clears all reply state")
  check(state.interfaceState.preservedDraft==77 && state.preservedThread==88,"clear caller preserves draft and thread")
  check(completionCalls==1,"context completion delivered once")
  owner=nil
  check(holder.value==nil,"stored text selection callback keeps weak ownership")
  handler(nil,true,NSAttributedString(string:"late"),nil,.copy)
  check(calls==48,"late selection after release has no effect")
  print("text selection caller/route checks: \(checks)")
 }
}
'''


STATE_CAPTURE = r'''
import Foundation
struct ChatInterfaceState: Equatable {
 typealias ReplyMessageSubject = Int
 typealias PostSuggestionState = Int
 var replyMessageSubject: ReplyMessageSubject?
 var sendMessageEffect: Int64?
 var postSuggestionState: PostSuggestionState?
 var preservedDraft: Int
 // withUpdatedReplyMessageSubject
  var copy=self; copy.replyMessageSubject=replyMessageSubject; return copy
 }
 // withUpdatedSendMessageEffect
  var copy=self; copy.sendMessageEffect=sendMessageEffect; return copy
 }
 // withUpdatedPostSuggestionState
  var copy=self; copy.postSuggestionState=postSuggestionState; return copy
 }
}
struct ChatPresentationInterfaceState: Equatable {
 var interfaceState: ChatInterfaceState
 var preservedThread: Int
 func updatedInterfaceState(_ f:(ChatInterfaceState)->ChatInterfaceState)->ChatPresentationInterfaceState {
  var copy=self; copy.interfaceState=f(copy.interfaceState); return copy
 }
}
func resetReply(_ state:ChatPresentationInterfaceState)->ChatPresentationInterfaceState {
 // CLEAR_REPLY
 return clearReply(state)
}
final class Lifetime { var completed=0; var released=0; var viewUpdate:(()->Void)? }
final class OwnerHolder { weak var value:Owner? }
final class Owner {
 let lifetime:Lifetime
 init(_ lifetime:Lifetime) {self.lifetime=lifetime}
 deinit {lifetime.released += 1}
 func setupSendActionOnViewUpdate(_ action:@escaping()->Void,_ id:Int64?) {lifetime.viewUpdate=action}
 func makeFinish()->()->Void {
  let completion={ [lifetime = self.lifetime] in lifetime.completed += 1 }
  let usedCorrelationId:Int64?=42
  // FINISH_HEADER
   self.setupSendActionOnViewUpdate({ [weak self] in
    guard let self else{return}
    self.lifetime.completed += 100
   },usedCorrelationId)
   completion()
  }
  return finishNativeSend
 }
}
var checks=0
func check(_ value:@autoclosure()->Bool,_ label:String){checks += 1;if !value(){print("FAIL "+label);exit(91)}}
@main struct ChatMessageCompatibilityTests {
 static func main() {
  let oldReset:(ChatPresentationInterfaceState)->ChatPresentationInterfaceState = // OLD_RESET
  for reply in [nil,1] {for effect in [Int64?.none,Int64(2)] {for suggestion in [nil,3] {for draft in [-4,0,9] {
   let state=ChatPresentationInterfaceState(interfaceState:ChatInterfaceState(replyMessageSubject:reply,sendMessageEffect:effect,postSuggestionState:suggestion,preservedDraft:draft),preservedThread:88)
   let after=resetReply(state)
   check(after==oldReset(state),"reset matches native chained result")
   check(after.interfaceState.replyMessageSubject==nil && after.interfaceState.sendMessageEffect==nil && after.interfaceState.postSuggestionState==nil,"all reply-related state cleared")
   check(after.interfaceState.preservedDraft==draft && after.preservedThread==88,"unrelated draft/thread state preserved")
  }}}}
  let lifetime=Lifetime();let holder=OwnerHolder();var owner:Owner?=Owner(lifetime);holder.value=owner
  var ready:(()->Void)?=owner?.makeFinish();owner=nil
  check(holder.value != nil,"pending ready callback retains owner")
  ready?();ready=nil
  check(lifetime.completed==1,"native send completion runs once")
  check(holder.value==nil && lifetime.released==1,"view update callback retains owner weakly")
  lifetime.viewUpdate?()
  check(lifetime.completed==1,"late layout callback is safe after owner release")
  print("chat reset/capture checks: \(checks)")
 }
}
'''


def validate(source, swiftc):
    source = source.resolve(strict=True)
    port = ROOT / 'ios/upstream_13_5'
    plan = json.loads((port / 'sdk-chat-message-compatibility.json').read_text())
    selection_plan = json.loads((port / (SELECTION + '.json')).read_text())
    interaction_plan = json.loads((port / 'sdk-interaction-arguments-typing.json').read_text())
    assert hashlib.sha256((port / 'sdk-chat-message-compatibility.patch').read_bytes()).hexdigest() == plan['patch_sha256']
    assert selection_plan['inputs'] == {path: plan['outputs'][path] for path in selection_plan['inputs']}
    for path, digest in plan['outputs'].items():
        digest = selection_plan['outputs'].get(path, digest)
        digest = interaction_plan['outputs'].get(path, digest)
        digest = parity_plan()['outputs'].get(path, digest)
        digest = deleted_plan()['outputs'].get(path, digest)
        digest = voice_plan()['outputs'].get(path, digest)
        assert hashlib.sha256(before_attachment_replacement(source, path)).hexdigest() == digest, path
    with tempfile.TemporaryDirectory(prefix='chat-sdk-compatibility-') as tmp:
        folder = Path(tmp)
        exports = export_checks(source, swiftc, folder)
        code = reset_and_capture_fixture(source, plan)
        minimal = folder / 'minimal-source'
        minimal.mkdir()
        run(['git', 'init', '-q', minimal])
        for path in plan['outputs']:
            target = minimal / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / path, target)
        run(['git', 'add', '--', *plan['outputs']], cwd=minimal)
        for path in ['submodules/ChatInterfaceState/Sources/ChatInterfaceState.swift',
                     'submodules/TelegramUI/Components/ChatControllerInteraction/Sources/ChatControllerInteraction.swift',
                     'submodules/TelegramCore/Sources/TelegramEngine/Utils/EnginePostboxCoding.swift',
                     'submodules/TextSelectionNode/Sources/TextSelectionNode.swift']:
            target = minimal / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.symlink_to(source / path)
        absent = subprocess.run(['git', 'cat-file', '-e', plan['previous_native_tree']], cwd=minimal, capture_output=True)
        assert absent.returncode != 0, 'Fixture unexpectedly contains the intermediate tree'
        assert reset_and_capture_fixture(minimal, plan) == code
        state_weak_fields = check_lifetime_weak_storage(code)
        runs = execute(swiftc, folder, 'ChatStateCapture', code)
        reset_lost = code.replace('withoutReply.withUpdatedSendMessageEffect(nil)', 'withoutReply')
        assert reset_lost != code
        runs += execute(swiftc, folder, 'LostResetEffect', reset_lost, 'reset matches native chained result')
        owner_lost = code.replace('let finishNativeSend: () -> Void = { [self] in',
                                  'let finishNativeSend: () -> Void = { [weak self] in guard let self else { return }')
        assert owner_lost != code
        runs += execute(swiftc, folder, 'LostPendingOwner', owner_lost, 'pending ready callback retains owner')
        selection = selection_fixture(source)
        assert selection_fixture(minimal) == selection
        selection_weak_fields = check_lifetime_weak_storage(selection)
        selection_runs = execute(swiftc, folder, 'SelectionBoundary', selection)
        for label, old, new, diagnostic in (
            ('LostCanCopy', 'canCopy: canCopy, text: text', 'canCopy: true, text: text', 'all five action arguments preserved'),
            ('StrongSelectionOwner', '{ [weak self] message, canCopy, text, entities, action in\n            self?', '{ [self] message, canCopy, text, entities, action in\n            self', 'stored text selection callback keeps weak ownership'),
            ('LostSelectionCompletion', 'clearReply, completion: completion)', 'clearReply)', 'context completion delivered once'),
        ):
            rejected = selection.replace(old, new)
            assert rejected != selection, label
            selection_runs += execute(swiftc, folder, label, rejected, diagnostic)
    report = {'exports': exports, 'state_and_ownership': runs,
              'text_selection_caller_and_route': selection_runs,
              'lifetime_weak_storage': {'state_fields': state_weak_fields, 'selection_fields': selection_weak_fields, 'local_weak_variables': 0},
              'extracted_selection_body': 'all 116 source lines unchanged except indentation; whole-file reconstruction checked',
              'fresh_index_without_intermediate_tree': 'passed; verified input blobs reconstructed privately',
              'double_tap_parameter': 'EngineRawMessage -> Bool; actual declaration checked',
              'native_finish_body': 'unchanged except explicit strong capture',
              'boundary': 'Real export/privacy source, reset closure and caller, update overloads, action enum, alias and weak route; bounded Message/Postbox/UIKit state and lifetime adapters. Whole UIKit initializer and Apple SDK remain required; Apple timeout is not reproduced on Linux.'}
    print('chat message SDK compatibility', json.dumps(report, ensure_ascii=False), flush=True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True, type=Path)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
