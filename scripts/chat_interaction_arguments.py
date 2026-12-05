"""Read the real interaction signature and separate its argument expressions.

This is a deliberately bounded Swift source reader, not a Swift type checker.
Comments and complete literals (including interpolations) are opaque to syntax.
The compiler still checks the resulting production callback bodies with UIKit.
"""
import hashlib
import json
import re
import subprocess
from pathlib import Path

from localization_literals import _comment_end, quoted
from swift_member_code import TOKENS

CHAT = 'submodules/TelegramUI/Sources/ChatController.swift'
INTERACTION = 'submodules/TelegramUI/Components/ChatControllerInteraction/Sources/ChatControllerInteraction.swift'
STAGE = 'sdk-interaction-arguments-typing'
CALL = 'let controllerInteraction: ChatControllerInteraction = ChatControllerInteraction('
PREFIX = 'nagramiXInteraction'


def syntax_view(text):
    result = list(text)
    cursor = 0
    while match := TOKENS.search(text, cursor):
        start = match.start()
        end = _comment_end(text, start)
        if end is None:
            end, _ = quoted(text, start)
        result[start:end] = ['\n' if c == '\n' else ' ' for c in text[start:end]]
        cursor = end
    return ''.join(result)


def closing(view, opening):
    pairs = {'(': ')', '[': ']', '{': '}'}
    assert view[opening] in pairs
    stack = []
    for index in range(opening, len(view)):
        char = view[index]
        if char in pairs:
            stack.append(pairs[char])
        elif char in ')]}':
            assert stack and char == stack.pop(), 'Unbalanced Swift delimiters'
            if not stack:
                return index
    raise AssertionError('Unclosed Swift delimiter')


def fields(text, types=False):
    """Split labels at top-level commas; angle brackets occur only in types."""
    view = syntax_view(text)
    start = index = 0
    angles = 0
    result = []
    while index < len(view):
        char = view[index]
        if char in '([{':
            index = closing(view, index) + 1
            continue
        if types and char == '<': angles += 1
        if types and char == '>' and (index == 0 or view[index - 1] != '-'):
            angles -= 1
            assert angles >= 0
        if char == ',' and angles == 0:
            result.append(text[start:index].strip())
            start = index + 1
        index += 1
    assert angles == 0
    if text[start:].strip(): result.append(text[start:].strip())
    return result


def labelled(text):
    match = re.match(r'\s*(\w+)\s*:', syntax_view(text))
    assert match, 'Expected a single Swift argument label'
    return match[1], text[match.end():].strip()


def call_arguments(chat):
    assert chat.count(CALL) == 1
    opening = chat.index(CALL) + len(CALL) - 1
    end = closing(syntax_view(chat), opening)
    arguments = [labelled(value) for value in fields(chat[opening + 1:end])]
    assert len({label for label, _ in arguments}) == len(arguments)
    return opening, end, arguments


def parameter_types(interaction):
    view = syntax_view(interaction)
    match, = list(re.finditer(r'public init\(\s*openMessage:', view))
    opening = match.start() + len('public init')
    end = closing(view, opening)
    header = interaction[opening + 1:end]
    # Qualify names declared directly inside ChatControllerInteraction, not
    # descendants of its nested enums/structs.
    class_start = view.index('{', view.index('public final class ChatControllerInteraction'))
    nested = []
    for match in re.finditer(r'\b(?:enum|struct|class|typealias)\s+(\w+)', view[class_start + 1:opening]):
        position = class_start + 1 + match.start()
        prefix = view[class_start:position]
        if prefix.count('{') - prefix.count('}') == 1:
            nested.append(match[1])
    result = {}
    for value in fields(header, types=True):
        label, kind = labelled(value)
        kind = re.sub(r'^@escaping\s*', '', kind.split(' = ', 1)[0])
        for name in nested:
            kind = re.sub(r'(?<![\w.])' + re.escape(name) + r'\b', 'ChatControllerInteraction.' + name, kind)
        assert label not in result
        result[label] = kind
    return header, result


def binding_name(label):
    return PREFIX + label[0].upper() + label[1:]


def transform(chat, interaction):
    opening, end, arguments = call_arguments(chat)
    _, kinds = parameter_types(interaction)
    assert PREFIX not in chat, 'Interaction arguments already separated'
    start = opening - len(CALL) + 1
    line_start = chat.rfind('\n', 0, start) + 1
    indent = chat[line_start:start]
    assert indent.strip() == ''
    labels = [label for label, _ in arguments]
    assert labels == [label for label in kinds if label in labels], 'Argument order differs from initializer declaration'
    declarations = []
    for label, expression in arguments:
        assert label in kinds, 'Unknown interaction argument: ' + label
        declarations.append('let ' + binding_name(label) + ': ' + kinds[label] + ' = ' + expression)
    constructor = CALL + '\n' + ',\n'.join(indent + '    ' + label + ': ' + binding_name(label) for label in labels) + '\n' + indent + ')'
    replacement = ('\n' + indent).join(declarations + [constructor])
    return chat[:start] + replacement + chat[end + 1:]


def argument_expression(chat, label):
    """Read the actual expression from inline or explicitly typed source."""
    _, _, arguments = call_arguments(chat)
    values = dict(arguments)
    expression = values[label]
    if expression != binding_name(label):
        return expression
    marker = 'let ' + binding_name(label) + ':'
    assert chat.count(marker) == 1
    start = chat.index(marker)
    following = re.search(r'\n[ \t]*let (?:' + PREFIX + r'\w+|controllerInteraction):', chat[start + len(marker):])
    assert following
    declaration = chat[start:start + len(marker) + following.start()]
    return declaration.split(' = ', 1)[1].strip()


def reverse_arguments(source, env):
    from full_244_parity import reverse_parity
    reverse_parity(source, env, paths=[CHAT], already_reversed=True)
    port = Path(__file__).resolve().parents[1] / 'ios/upstream_13_5'
    plan = json.loads((port / (STAGE + '.json')).read_text())
    patch = port / (STAGE + '.patch')
    assert hashlib.sha256(patch.read_bytes()).hexdigest() == plan['patch_sha256']
    def git(*args):
        return subprocess.check_output(['git', *map(str, args)], cwd=source, env=env)
    assert hashlib.sha256(git('show', ':' + CHAT)).hexdigest() == plan['outputs'][CHAT]
    git('apply', '--cached', '--reverse', '--whitespace=nowarn', patch)
    before = git('show', ':' + CHAT)
    assert hashlib.sha256(before).hexdigest() == plan['inputs'][CHAT]
    return before.decode()
