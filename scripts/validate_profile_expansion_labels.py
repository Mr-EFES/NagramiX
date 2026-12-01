#!/usr/bin/env python3
"""Reproduce build240's symbolicated profile range trap and test real label choreography."""
import argparse
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile

from validate_local_copy_delivery import execute,run
from validate_quick_format import block
from validate_release_095_apple_preflight import canonical_projection
from validate_upstream_13_2_release import OVERLAY,checked_plan,digest,guard_checks
from validate_pip_swipe_handoff import clean

STAGE='profile_expansion_labels'
BASE='submodules/TelegramUI/Components/NavigationExpansionTransition/Sources/'
RENDERER=BASE+'NavigationExpansionRendererImpl.swift'
TEST=Path(__file__).with_name('tests')/'NagramiXProfileExpansionLabels.swift'


def fixture(source, renderer=None, *, native_13_5=False):
    text=renderer or (source/RENDERER).read_text()
    start=text.index('        var labels: [ExpansionLabelGeometry] = []')
    end=text.index('        var geometry = ExpansionGeometry(',start)
    geometry=text[start:end]
    if native_13_5:
        start = text.index('        let sourceLabelParent: UIView', end)
        end = text.index('        // In front of the avatar:', start)
    else:
        start=text.index('        for (index, label) in sourceLoan.labels.enumerated() {',end)
        end=text.index('        for view in destinationLoan.appearingViews',start)
    hosts=text[start:end]
    animation=text[text.index('    public func animate('):] if '    public func animate(' in text else text[text.index('        // The labels.'):]
    assert 'let labels = frames.map { $0.labels[index] }' in animation
    fixture=TEST.read_text().replace('// PRODUCTION_LABEL_HOST',clean(block(text,'    private final class LabelHost {')))
    fixture=fixture.replace('// PRODUCTION_CORNER_RADII',block((source/'submodules/Display/Source/CALayerCornerRadii.swift').read_text(),'public struct CornerRadii:'))
    fixture=fixture.replace('// PRODUCTION_GEOMETRY_LOOPS',geometry).replace('// PRODUCTION_HOST_LOOPS',hosts)
    fixture=fixture.replace('// PRODUCTION_FRAME_LOOKUP','let labels = frames.map { $0.labels[index] }')
    for label,name in [('GEOMETRY','ExpansionGeometry.swift'),('CURVE','ExpansionCurve.swift'),('CHOREOGRAPHY','ExpansionChoreography.swift')]:
        core=(source/(BASE+name)).read_text().replace('import UIKit','').replace('import Display','')
        fixture=fixture.replace('// PRODUCTION_'+label,core)
    return fixture


def validate_native_13_5(source, swiftc, work):
    # Verify the official files used by the probe before extracting their Swift code.
    blobs = {
        RENDERER: 'c5bc973f76495e02f4efa8e39c77fd8cfd1967d5',
        BASE + 'ExpansionChoreography.swift': '97a870a445da4a7323e527a0033206325fb000c9',
        BASE + 'ExpansionGeometry.swift': '2479fb42653cabea73e4c8468d1e5a833b934e7c',
        BASE + 'ExpansionCurve.swift': 'e7cae32586e84c5d98af342d551c84315a3a9629',
        BASE + 'NavigationExpansionProviding.swift': '82fdaacb168047cedec3aaf72b79ab56a06e8b73',
        'submodules/Display/Source/CALayerCornerRadii.swift': 'b16df2993262b8518072d31faa0a3d84d69b913e',
    }
    for path, expected in blobs.items():
        file = source / path
        data = file.read_bytes()
        header = f'blob {len(data)}\0'.encode()
        if hashlib.sha1(header + data).hexdigest() != expected:
            raise ValueError(f'Unexpected Telegram 13.5 source: {path}')
        run([swiftc, '-frontend', '-parse', file])
    for result in execute(swiftc, work, 'NativeProfileLabels', fixture(source, native_13_5=True)):
        print(result['mode'], result['output'], flush=True)


def validate(source,swiftc,work):
    plan=checked_plan(STAGE)
    for name,value in {**plan['outputs'],**plan['guards']}.items():assert digest(source/name)==value,name
    for name,value in plan['native_guards'].items():
        data=(source/name).read_bytes()
        assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==value,name
    for name in {**plan['outputs'],**plan['guards']}:
        if name.endswith('.swift'):run([swiftc,'-frontend','-parse',source/name])
    print('Guard checks:',len(guard_checks(source,STAGE,plan,work/'guards')),flush=True)
    for result in execute(swiftc,work,'ProfileLabels',fixture(source)):print(result['mode'],result['output'],flush=True)
    previous=(OVERLAY/plan['previous'][RENDERER]).read_text()
    current=(source/RENDERER).read_text()
    for marker in ['    public func end(', '    private func apply(']:
        assert block(current,marker)==block(previous,marker),'label restoration and frame application stay native'
    # The Apple runner can terminate on the Swift trap without a symbolized backtrace.
    # Record the actual bounds immediately before evaluating the original range.
    old_loop = 'for index in sourceLoan.labels.count ..< destinationLoan.labels.count {'
    assert previous.count(old_loop) == 1
    observe = r'FileHandle.standardError.write(Data("profile label range: \(sourceLoan.labels.count)..<\(destinationLoan.labels.count)\n".utf8))'
    observed_previous = previous.replace(old_loop, observe + '\n        ' + old_loop)
    for result in execute(swiftc, work, 'PreviousRange', fixture(source, observed_previous),
                          'profile label range: 2..<1', failure_code=-5 if sys.platform == 'darwin' else -4):
        if result['mode'] == 'debug':
            assert 'Range requires lowerBound <= upperBound' in result['output']
        print(result['mode'],'build240 range crash reproduced',flush=True)
    only_range=previous.replace(old_loop,'for index in destinationLoan.labels.indices.dropFirst(sourceLoan.labels.count) {')
    for result in execute(swiftc,work,'RangeOnlyFix',fixture(source,only_range),'label host and frame counts must agree'):
        print(result['mode'],'incomplete range-only fix rejected',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True);mode.add_argument('--canonical',action='store_true');mode.add_argument('--source',type=Path)
    mode.add_argument('--native-13-5', type=Path, help='Test the unmodified Telegram 13.5 renderer')
    parser.add_argument('--swiftc',required=True);args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='profile-expansion-') as tmp:
        work=Path(tmp);source=args.source
        if args.native_13_5 is not None:
            validate_native_13_5(args.native_13_5, args.swiftc, work)
            return
        if source is None:
            source=work/'source';canonical_projection(source,STAGE)
            for name,template in checked_plan(STAGE)['guard_sources'].items():
                target=source/name
                if not target.exists():target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(OVERLAY/template,target)
        validate(source,args.swiftc,work)


if __name__=='__main__':main()
