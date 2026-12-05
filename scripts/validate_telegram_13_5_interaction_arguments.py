#!/usr/bin/env python3
"""Check all interaction argument types/order and the production peer route.

The signature probe uses distinct bounded nominal types for UIKit/domain IO.
It checks the actual complete initializer contract, not its UIKit callback bodies.
The peer probe executes the actual callback with its actual method signature.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from chat_interaction_arguments import (CHAT, INTERACTION, STAGE, CALL, PREFIX,
    argument_expression, binding_name, call_arguments, fields, parameter_types,
    reverse_arguments, syntax_view, transform)
from validate_local_copy_delivery import execute
from validate_quick_format import block
from validate_telegram_13_5_chat_messages import check_lifetime_weak_storage
from full_244_parity import reverse_parity

ROOT = Path(__file__).resolve().parents[1]


def function_parts(kind):
    match = re.fullmatch(r'\((.*)\)\s*->\s*(.+)', kind, re.S)
    assert match, kind
    return fields(match[1], types=True), match[2]


def value(kind):
    kind = kind.strip().removeprefix('@escaping ').strip()
    if kind.endswith('?'): return 'nil'
    if kind.startswith('['): return '[]'
    if kind == 'Void': return '()'
    if kind == 'Bool': return 'false'
    if kind == 'String': return '""'
    if kind == 'NSAttributedString': return 'NSAttributedString(string: "")'
    if kind in {'Int', 'Int32', 'Int64', 'UInt32', 'CGFloat', 'Double'}: return '0'
    if '->' in kind:
        inputs, output = function_parts(kind)
        return '{ ' + (', '.join('_' for _ in inputs) + ' in ' if inputs else '') + 'return ' + value(output) + ' }'
    return kind + '()'


def signature_fixture(interaction, labels):
    header, kinds = parameter_types(interaction)
    assert list(kinds) == labels
    builtins = {'String','Bool','Int','Int32','Int64','UInt32','CGFloat','Double','Void','Any','Data','CGRect','CGPoint','NSAttributedString'}
    tree = {}
    for kind in kinds.values():
        for name in re.findall(r'\b[A-Z]\w*(?:\.\w+)*', kind):
            if name in builtins: continue
            node = tree
            for component in name.split('.'):
                node = node.setdefault(component, {})
    nested = tree.pop('ChatControllerInteraction')
    def nominal(name, children):
        generic = '<Value>' if name == 'Promise' else ''
        return 'struct ' + name + generic + ' {\n' + '\n'.join(nominal(n,c) for n,c in children.items()) + '\n}'
    code = 'import Foundation\n' + '\n'.join(nominal(n,c) for n,c in tree.items())
    code += '\nfinal class ChatControllerInteraction {\n' + '\n'.join(nominal(n,c) for n,c in nested.items())
    code += '\nlet slots: [Any]\ninit(' + header + ') { slots = [' + ','.join(label + ' as Any' for label in labels) + '] }\n}\n'
    code += 'var evaluations: [String] = []\nvar callbacks: [String] = []\n'
    for label, kind in kinds.items():
        if '->' in kind:
            core = kind[1:-2] if kind.endswith(')?') else kind
            inputs, output = function_parts(core)
            expression = '{ ' + (', '.join('_' for _ in inputs) + ' in ' if inputs else '')
            expression += 'callbacks.append("' + label + '"); return ' + value(output) + ' }'
        else:
            expression = value(kind)
        code += 'func make' + label + '() -> ' + kind + ' { evaluations.append("' + label + '"); return ' + expression + ' }\n'
    code += '''func require(_ condition: Bool, _ message: String) {
 if !condition { print(message); exit(91) }
}
func exercise(_ interaction: ChatControllerInteraction) {
'''
    for index, (label, kind) in enumerate(kinds.items()):
        if '->' in kind:
            core = kind[1:-2] if kind.endswith(')?') else kind
            inputs, _ = function_parts(core)
            call = '(interaction.slots[' + str(index) + '] as! (' + kind + '))'
            if kind.endswith(')?'): call += '!'
            code += ' _ = ' + call + '(' + ','.join(value(p) for p in inputs) + ')\n'
    callback_labels = [label for label, kind in kinds.items() if '->' in kind]
    code += ' require(callbacks == ' + json.dumps(callback_labels) + ', "callback wiring preserved")\n}\n'
    factories = ',\n'.join(label + ': make' + label + '()' for label in labels)
    direct = CALL + factories + ')'
    # Run exactly the same production transformation on typed factory arguments.
    typed = transform(direct, interaction)
    code += '@main struct SignatureProbe { static func main() {\n'
    for candidate in [direct, typed]:
        code += 'do { evaluations = []; callbacks = [];\n' + candidate + '\n'
        code += 'require(evaluations == ' + json.dumps(labels) + ', "argument evaluation order preserved")\n'
        code += 'exercise(controllerInteraction)\n}\n'
    code += 'print("134 argument types/order; 130 callback positions in direct and separated calls passed")\n} }\n'
    return code


def peer_fixture(source, chat):
    interaction = (source / INTERACTION).read_text()
    source_enum = block(interaction, 'public enum OpenPeerSource {').removeprefix('public ')
    _, kinds = parameter_types(interaction)
    route = argument_expression(chat, 'openPeer')
    method_source = (source / 'submodules/TelegramUI/Sources/Chat/ChatControllerOpenPeer.swift').read_text()
    signature, = [line.strip() for line in method_source.splitlines() if line.strip().startswith('func openPeer(peer:')]
    assert signature.endswith(' {')
    return PEER.replace('// SOURCE_ENUM', source_enum).replace('// ROUTE_TYPE', kinds['openPeer']).replace('// ROUTE', route).replace('// METHOD', signature)


def import_contract(source, chat, interaction):
    imports = lambda text: set(re.findall(r'^import (\w+)', text, re.M))
    missing = imports(interaction) - imports(chat)
    # All remaining imports are implementation-only dependencies of Interaction.
    # Inspect their real declarations rather than adding speculative UI imports.
    assert missing == {'AnimationCache', 'MultiAnimationRenderer'}
    _, kinds = parameter_types(interaction)
    names = set(re.findall(r'\b[A-Z]\w*', ' '.join(kinds.values())))
    for module in missing:
        roots = list(source.glob('submodules/**/' + module + '/Sources'))
        assert roots, module
        declared = set()
        for root in roots:
            for file in root.rglob('*.swift'):
                declared.update(re.findall(r'\b(?:struct|class|enum|protocol|typealias)\s+(\w+)', syntax_view(file.read_text())))
        assert not names & declared, (module, names & declared)
    return {'implementation_only_imports': sorted(missing), 'signature_type_overlap': []}


def parser_contract(swiftc, folder, chat, labels):
    """Have Swift independently parse the complete new declaration block."""
    opening, end, _ = call_arguments(chat)
    start = chat.index('let ' + PREFIX)
    file = folder / 'ProductionArgumentSyntax.swift'
    file.write_text('func productionArgumentSyntax() {\n' + chat[start:end + 1] + '\n}\n')
    result = subprocess.run([str(swiftc), '-frontend', '-dump-parse', str(file)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr[-2000:]
    names = re.findall(r'pattern_named[^\n]*"(' + PREFIX + r'\w+)"', result.stdout)
    assert names == [binding_name(label) for label in labels], 'Swift parsed different declarations/order'
    parsed = re.findall(r'\(argument_list labels="([^"]+)"', result.stdout)
    assert ':'.join(labels) + ':' in parsed, 'Swift parsed different initializer labels'
    return {'swift_parser_declarations_in_order': len(names), 'syntax_only': True}


PEER = '''import Foundation
struct EnginePeer { typealias Id = Int; let id: Id }
enum EngineMessage { typealias Id = Int }
typealias MessageId = EngineMessage.Id
struct MessageReference { let id: MessageId }
enum ChatControllerInteractionNavigateToPeer: Equatable { case info, chat }
struct EnginePeerStoryStats { let totalCount: Int }
class ASDisplayNode {}
final class ChatMessageAvatarHeaderNodeImpl: ASDisplayNode {}
enum ReplyMarkupButtonAction { struct PeerTypes {} }
enum ChatControllerInteraction { // SOURCE_ENUM
}
struct Event: Equatable { let peer: Int; let navigation: ChatControllerInteractionNavigateToPeer; let message: Int?; let reaction: Int?; let expand: Bool }
var events: [Event] = []
var stories: [Int] = []
final class Owner {
 @inline(never) func makeRoute() -> // ROUTE_TYPE
 { return // ROUTE
 }
 // METHOD
  events.append(Event(peer: peer!.id, navigation: navigation, message: fromMessage?.id, reaction: fromReactionMessageId, expand: expandAvatar))
 }
 func openStories(peerId: Int, avatarHeaderNode: ChatMessageAvatarHeaderNodeImpl, avatarNode: ASDisplayNode?) { stories.append(peerId) }
}
final class Holder { weak var value: Owner? }
func require(_ condition: Bool, _ message: String) { if !condition { print(message); exit(91) } }
@main struct PeerProbe { static func main() {
 let owner = Owner()
 let route = owner.makeRoute()
 let peer = EnginePeer(id: 7)
 let message = MessageReference(id: 29)
 var count = 0
 for navigation: ChatControllerInteractionNavigateToPeer in [.info, .chat] {
  for reference: MessageReference? in [nil, message] {
   let cases: [(ChatControllerInteraction.OpenPeerSource, Bool, Bool, Bool)] = [
    (.default, false, false, false), (.reaction, false, false, true),
    (.groupParticipant(storyStats: nil, avatarHeaderNode: nil), true, false, false),
    (.groupParticipant(storyStats: EnginePeerStoryStats(totalCount: 0), avatarHeaderNode: ChatMessageAvatarHeaderNodeImpl()), true, false, false),
    (.groupParticipant(storyStats: EnginePeerStoryStats(totalCount: 2), avatarHeaderNode: ASDisplayNode()), true, false, false),
    (.groupParticipant(storyStats: EnginePeerStoryStats(totalCount: 2), avatarHeaderNode: ChatMessageAvatarHeaderNodeImpl()), false, true, false)
   ]
   for (source, expand, opensStory, reaction) in cases {
    events = []; stories = []; route(peer, navigation, reference, source)
    require(stories == (opensStory ? [7] : []), "story route and avatar type preserved")
    let expected = Event(peer: 7, navigation: navigation, message: reference?.id, reaction: reaction ? reference?.id : nil, expand: expand)
    require(events == (opensStory ? [] : [expected]), "peer navigation/reaction/expansion preserved")
    count += 2
   }
  }
 }
 let holder = Holder()
 var released: Owner? = Owner(); holder.value = released
 let weakRoute = released!.makeRoute(); released = nil
 withExtendedLifetime(weakRoute) {
  require(holder.value == nil, "peer callback retains weak ownership")
  events = []; stories = []; weakRoute(peer, .info, message, .default)
  require(events.isEmpty && stories.isEmpty, "released peer callback is inert")
 }
 print("peer route: \\(count + 2) checks passed")
} }
'''


def validate(source, swiftc):
    source = source.resolve(strict=True)
    chat = (source / CHAT).read_text()
    final_chat = chat
    interaction = (source / INTERACTION).read_text()
    with tempfile.TemporaryDirectory(prefix='interaction-arguments-') as tmp:
        folder = Path(tmp)
        env = dict(os.environ, GIT_INDEX_FILE=str(folder / 'index'))
        tree = subprocess.check_output(['git', 'write-tree'], cwd=source).decode().strip()
        subprocess.run(['git', 'read-tree', tree], cwd=source, env=env, check=True)
        # Preserve the exact whole-file proof of the earlier typing transform.
        # Final parity changes are separately frozen and tested at their boundary.
        chat = reverse_parity(source, env, paths=[CHAT])[CHAT].decode()
        previous = reverse_arguments(source, env)
        assert transform(previous, interaction) == chat, 'Unexpected changed expression/body/type/capture/order'
        labels = [label for label, _ in call_arguments(previous)[2]]
        assert len(labels) == 134
        for label, expression in call_arguments(previous)[2]:
            assert argument_expression(chat, label) == expression, label
        imports = import_contract(source, chat, interaction)
        parsed = parser_contract(swiftc, folder, final_chat, labels)
        signature = signature_fixture(interaction, labels)
        signature_runs = execute(swiftc, folder, 'InteractionSignature', signature)
        wrong_wiring = signature.replace('shareAccountContact: ' + binding_name('shareAccountContact'), 'shareAccountContact: SWAPPED_CALLBACK')
        wrong_wiring = wrong_wiring.replace('shareCurrentLocation: ' + binding_name('shareCurrentLocation'), 'shareCurrentLocation: ' + binding_name('shareAccountContact'))
        wrong_wiring = wrong_wiring.replace('SWAPPED_CALLBACK', binding_name('shareCurrentLocation'))
        assert wrong_wiring != signature
        signature_runs += execute(swiftc, folder, 'CrossedPeerCallbacks', wrong_wiring, 'callback wiring preserved')
        first, = [line for line in signature.splitlines() if line.startswith('let ' + binding_name('openPeer') + ':')]
        second, = [line for line in signature.splitlines() if line.startswith('let ' + binding_name('openPeerMention') + ':')]
        wrong_order = signature.replace(first + '\n' + second, second + '\n' + first)
        assert wrong_order != signature
        signature_runs += execute(swiftc, folder, 'WrongEvaluationOrder', wrong_order, 'argument evaluation order preserved')
        peer = peer_fixture(source, final_chat)
        weak_fields = check_lifetime_weak_storage(peer)
        peer_runs = execute(swiftc, folder, 'PeerRoute', peer)
        for name, before, after, diagnostic in [
            ('LostPeerReaction', 'fromReactionMessageId = fromMessage?.id', 'fromReactionMessageId = nil', 'peer navigation/reaction/expansion preserved'),
            ('StrongPeerOwner', '{ [weak self] peer, navigation, fromMessage, source in', '{ [self] peer, navigation, fromMessage, source in', 'peer callback retains weak ownership')]:
            rejected = peer.replace(before, after)
            if name == 'StrongPeerOwner': rejected = rejected.replace('self?.', 'self.')
            assert rejected != peer
            peer_runs += execute(swiftc, folder, name, rejected, diagnostic)
    report = {'arguments': len(labels), 'expressions_bodies_captures_and_order': 'exact; whole-file reconstruction',
              'imports': imports, 'swift_parser': parsed,
              'signature_and_order': signature_runs, 'actual_peer_route': peer_runs, 'weak_stored_fields': weak_fields,
              'boundary': 'Actual complete initializer signature and transformed call with unique nominal IO types; actual openPeer callback/enum/callee signature with bounded peer/story/UI adapters. Whole production UIKit callbacks/Apple typechecking and iPhone remain separate.'}
    print('interaction argument typing', json.dumps(report), flush=True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True, type=Path)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
