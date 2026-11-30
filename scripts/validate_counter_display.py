#!/usr/bin/env python3
"""Check exact/compact counters, live subscribers and generated native plural accessors."""
import argparse
from pathlib import Path
import re
import sys
import tempfile

import native_string_references as native
from validate_local_copy_delivery import execute, run
from validate_quick_format import block
from validate_release_095_apple_preflight import canonical_projection
from validate_upstream_13_2_release import OVERLAY, checked_plan, digest, guard_checks

STAGE = 'counter_display'
TEST = Path(__file__).parent / 'tests/NagramiXCounterDisplay.swift'


def formatters(files):
    numeric = files['NumericFormat.swift']
    return '\n'.join([
        files['NagramiXNumberSettings.swift'],
        numeric[numeric.index('private let nagramiXCounterUnits:'):numeric.index('public func compactNumericCountString(')],
        block(numeric, 'public func compactNumericCountString('),
        block(files['DefaultPresentationStrings.swift'], 'public func countString('),
        block(files['DefaultPresentationStrings.swift'], 'func nagramiXCounterStrings(')
    ])


def check_generated(source, files, swiftc, work):
    _, header = native.generate(source, work)
    implementation = (work / 'PresentationStrings.m').read_text()
    declarations = {}
    for symbol, member in re.findall(r'(_L\w+)\([^\n]*?_self, int32_t value\) __attribute__\(\(__swift_name__\("_PresentationStrings\.(\w+)\(self:_:\)', header.read_text()):
        declarations[member] = symbol
    bodies = dict(re.findall(r'NSString \* _Nonnull (_L\w+)\(_PresentationStrings \* _Nonnull _self, int32_t value\) \{\s*(return getPluralizedIndirect\([^;]+;)', implementation))
    probes = ['Conversation_StatusSubscribers', 'Conversation_StatusMembers', 'Conversation_StatusOnline',
              'Conversation_StatusBotSubscribers', 'Story_Footer_Views', 'Stats_MessageViews',
              'MessagePoll_VotedCount', 'Chat_ContextReactionCount', 'SharedMedia_CommonGroupCount',
              'GroupInfo_ParticipantCount', 'SharedMedia_SimilarBot_Users']
    for member in probes:
        assert '_self.displayCountFormatter(value)' in bodies[declarations[member]], member
    for member in ['MessageTimer_Seconds', 'Time_AfterHours', 'SendStarReactions_TextSentStars']:
        assert bodies[declarations[member]].endswith(', value, nil);'), member
    assert 'getPluralizationSuffix(strings.lc, value)' in implementation
    assert 'getPluralizationSuffix(0x656e, value)' in implementation
    assert 'displayValue ?: formatNumberWithGroupingSeparator(strings.groupingSeparator, value)' in implementation
    print('Generated subscriber, member, view, vote and reaction accessors preserve raw plural selection')
    if sys.platform == 'darwin':
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path']).stdout.strip()
        (work / 'module.modulemap').write_text('module ActualNativeStrings { header "PresentationStrings.h" export * }\n')
        bridge = work / 'actual-bridge.swift'
        bridge.write_text('import ActualNativeStrings\npublic typealias PresentationStrings = _PresentationStrings\n'
                          'public extension PresentationStrings { typealias Component = _PresentationStringsComponent }\n'
                          + formatters(files) + '\nfunc probe(_ strings: PresentationStrings) -> String { strings.Conversation_StatusSubscribers(8574) }\n')
        run([swiftc, '-swift-version', '5', '-typecheck', '-warnings-as-errors', '-sdk', sdk,
             '-target', 'arm64-apple-ios15.0', '-I', work, '-module-cache-path', work / 'cache-ios', bridge])


def validate(source, swiftc, work):
    plan = checked_plan(STAGE)
    files = {}
    for name, expected in {**plan['guards'], **plan['outputs']}.items():
        assert digest(source / name) == expected, name
        files[Path(name).name] = (source / name).read_text()
        if name in plan['outputs'] and name.endswith('.swift'):
            run([swiftc, '-frontend', '-parse', source / name])
    print('Guard checks:', len(guard_checks(source, STAGE, plan, work / 'guards')), flush=True)
    check_generated(source, files, swiftc, work)

    assert 'nagramiXNumberRoundingSignal(), NagramiXFontManager.settingsSignal()' in files['PresentationData.swift']
    assert 'stringsValue = PresentationStrings(' not in files['PresentationData.swift']
    assert 'combineLatest(context.account.viewTracker.peerView(peerId, updateData: false), context.sharedContext.presentationData)' in files['PeerInfoData.swift']
    assert 'countText: countString(Int64(component.count))' in files['ReactionButtonListComponent.swift']
    assert 'let params = Params(size: size, viewCountText: viewCountText,' in files['PeerInfoStoryPaneNode.swift']
    assert 'let stringsChanged = strongSelf.itemGridBinding.strings !== presentationData.strings' in files['PeerInfoStoryPaneNode.swift']
    assert 'self.badgeStrings !== strings' in files['ChatListFilterTabContainerNode.swift']
    assert 'NagramiXNumberSettings.setRoundingEnabled(value)' in files['NagramiXSettingsController.swift']
    numeric_path = next(name for name in plan['inputs'] if name.endswith('/NumericFormat.swift'))
    original = (OVERLAY / plan['previous'][numeric_path]).read_text()
    previous_formatter = block(original, 'public func compactNumericCountString(').replace('func compactNumericCountString(', 'func previousCompactCount(')
    boundary = '''
final class PresentationStrings {
    struct Component {}
    var displayCountFormatter: ((Int32) -> String)?
    init(primaryComponent: Component, secondaryComponent: Component?, groupingSeparator: String) {}
}
'''
    for result in execute(swiftc, work, 'CounterDisplay', boundary + formatters(files) + '\n' + previous_formatter + '\n' + TEST.read_text()):
        print(result['mode'], result['output'], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--source', type=Path)
    mode.add_argument('--canonical', action='store_true')
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='counter-display-') as folder:
        work = Path(folder)
        source = args.source
        if args.canonical:
            source = work / 'source'
            canonical_projection(source, STAGE)
        validate(source, args.swiftc, work)


if __name__ == '__main__':
    main()
