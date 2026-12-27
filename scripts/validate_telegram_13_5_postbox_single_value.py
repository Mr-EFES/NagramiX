#!/usr/bin/env python3
"""Reproduce the UUID-confirmed Postbox trap and verify scalar codec compatibility."""
import argparse
import json
from pathlib import Path
import resource
import subprocess
import tempfile

from postbox_single_value_crash import previous_sources, source_contract
from validate_quick_format import block

ROOT = Path(__file__).resolve().parents[1]


def host_support(source, work, swiftc):
    # Use the actual hash algorithm. Only its unused Objective-C NSData bridge
    # needs excluding from this Linux host compilation.
    hashing = (source / 'submodules/MurMurHash32/Sources/MurMurHash32.m').read_text()
    start = hashing.index('int32_t murMurHash32Data')
    end = hashing.index('int32_t murMurHashString32', start)
    hashing = (hashing[:start] + hashing[end:]).replace(
        '#import <MurMurHash32/MurMurHash32.h>', '#include <stdint.h>')
    (work / 'Hash.c').write_text(hashing)
    (work / 'Hash.h').write_text('#include <stdint.h>\nint32_t murMurHashString32(const char *s);\n')
    (work / 'module.modulemap').write_text('module MurMurHash32 {header "Hash.h" export *}\n')
    subprocess.run([swiftc.with_name('clang'), '-Werror', '-c', work / 'Hash.c',
                    '-o', work / 'Hash.o'], check=True)
    comparator = (source / 'submodules/Postbox/Sources/ValueBoxKey.swift').read_text()
    comparator = comparator[comparator.index('func mdb_cmp_memn('):]
    logging = (source / 'submodules/Postbox/Sources/PostboxLogging.swift').read_text()
    (work / 'Support.swift').write_text(logging + '\n' + comparator)
    settings = (source / 'submodules/SettingsUI/Sources/NagramiXSettingsTransferStore.swift').read_text()
    engine = (source / 'submodules/TelegramCore/Sources/TelegramEngine/Utils/EnginePostboxCoding.swift').read_text()
    aliases = [line for line in engine.splitlines() if line.startswith((
        'public typealias EngineAdaptedPostboxEncoder = ', 'public typealias EngineAdaptedPostboxDecoder = ',
    ))]
    assert len(aliases) == 2
    probes = '''
fileprivate typealias PresentationThemeSettings = UndoThemeProbe
fileprivate typealias TelegramWallpaperNativeCodable = UndoWallpaperProbe
fileprivate typealias NagramiXChatVideoWallpaper = UndoValueProbe
fileprivate typealias MediaInputSettings = UndoValueProbe
fileprivate typealias InAppNotificationSettings = UndoValueProbe
fileprivate typealias GlobalNotificationSettingsSet = UndoValueProbe
'''
    native = '\n\n'.join([*aliases, probes, block(settings, 'fileprivate struct NagramiXUndoPostbox<'),
                           block(settings, 'fileprivate struct NagramiXUndoState:')])
    undo_fixture = (ROOT / 'scripts/tests/NagramiXSettingsUndoPostbox.swift').read_text()
    (work / 'Tests.swift').write_text((ROOT / 'scripts/tests/NagramiXPostboxSingleValue.swift').read_text()
                                      + '\n' + undo_fixture.replace('// SETTINGS_UNDO_TYPES', native))


def validate(source, swiftc, report=None):
    plan = source_contract(source)
    before = previous_sources(source)
    files = [source / 'submodules/Postbox/Sources/Coding.swift',
             *sorted((source / 'submodules/Postbox/Sources/Utils/Encoder').glob('*.swift')),
             *sorted((source / 'submodules/Postbox/Sources/Utils/Decoder').glob('*.swift'))]
    results = []
    with tempfile.TemporaryDirectory(prefix='nagramix-postbox-codec-') as name:
        work = Path(name)
        host_support(source, work, swiftc)
        for kind in ['before', 'after']:
            sources = []
            for file in files:
                relative = str(file.relative_to(source))
                text = before[relative].decode() if kind == 'before' and relative in before else file.read_text()
                # Foundation's description-string API differs on Linux. None of
                # these substitutions changes encoding, decoding or wire bytes.
                text = text.replace('NSMutableString()', 'NSMutableString(capacity: 0)')
                text = text.replace('hexString.appendFormat("%02x", UInt(bytes[i]))',
                                    'hexString.append(String(format: "%02x", UInt(bytes[i])))')
                destination = work / (kind + '-' + file.name)
                destination.write_text(text)
                sources.append(destination)
            for mode, flags in [('debug', []), ('optimized', ['-O'])]:
                binary = work / (kind + '-' + mode)
                command = [swiftc, '-swift-version', '5', '-warnings-as-errors', '-g',
                           '-parse-as-library', '-module-name', 'PostboxCrashProbe',
                           '-module-cache-path', work / 'cache', '-I', work, *flags,
                           *sources, work / 'Support.swift', work / 'Tests.swift',
                           work / 'Hash.o', '-o', binary]
                compilation = subprocess.run(list(map(str, command)), capture_output=True, text=True)
                assert compilation.returncode == 0, (kind, mode, compilation.stderr[-5000:])
                legacy = subprocess.run([binary, 'legacy'], capture_output=True, text=True)
                assert legacy.returncode == 0, legacy.stderr
                test = subprocess.run([binary, 'crash' if kind == 'before' else 'all'],
                                      capture_output=True, text=True)
                results.append({'kind': kind, 'mode': mode, 'legacy_hex': legacy.stdout.strip(),
                                'returncode': test.returncode, 'output': test.stdout.strip(),
                                'diagnostic': test.stderr[:1500]})
                print(kind, mode, test.returncode, test.stdout.strip(), flush=True)
                if kind == 'before':
                    assert test.returncode in [-4, -5, -6], test.stderr[-2000:]
                    assert 'DATE_SINGLE_VALUE_REPRO' in test.stdout
                    assert (mode == 'optimized' or 'singleValueContainer' in test.stderr
                            or 'AdaptedPostboxEncoder.swift:94' in test.stderr), test.stderr
                else:
                    assert test.returncode == 0, test.stderr[-2000:]
                    assert 'Settings undo passed native theme and image wallpapers' in test.stdout
                    for scenario in ('undo-theme-crash', 'undo-wallpaper-crash'):
                        legacy_undo = subprocess.run(
                            [binary, scenario], capture_output=True, text=True, timeout=30,
                            preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_CORE, (0, 0)),
                        )
                        assert legacy_undo.returncode in [-4, -5, -6], legacy_undo.stderr[-2000:]
                        assert f'SETTINGS_UNDO_JSON_REPRO {scenario}' in legacy_undo.stdout
                        assert mode == 'optimized' or 'AdaptedPostboxEncoder.swift:15' in legacy_undo.stderr
                    print(mode, 'reproduced both legacy settings undo traps before confirming native Postbox round trips', flush=True)
        assert len({row['legacy_hex'] for row in results}) == 1, 'Existing keyed/array bytes changed'
    result = {
        'native_tree': plan['native_tree'], 'runs': results,
        'legacy_keyed_array_bytes_unchanged': True,
        'hash_boundary': ('Actual MurMurHash32 C source; unused NSData bridge excluded. Only Linux '
                          'NSMutableString description initializer/append API adapted; actual '
                          'serialization, logging and memory comparator preserved.'),
        'sdk': 'compile_pending', 'device': 'device_pending',
    }
    if report:
        report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True, type=Path)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    validate(args.source, args.swiftc, args.report)
