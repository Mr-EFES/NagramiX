#!/usr/bin/env python3
"""Exercise restored #244 behavior on the actual 13.5 API boundaries.

Database, scheduler, media, UIKit and RPC models are bounded IO adapters.
Whole native SDK compilation, package checks and iPhone acceptance are separate.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from full_244_parity import source_contract, reverse_parity, reference_coverage
from full_244_parity_runtime import (export_fixture, read_fixture, save_files_types_fixture,
    copy_recovery_fixture, copy_payload_fixture, preferences_fixture, pip_eligibility_fixture, media_cache_fixture)
from validate_local_copy_delivery import execute, run

CHAT = 'submodules/TelegramUI/Sources/ChatController.swift'


def save_file_types(source, swiftc, folder, previous_chat):
    code, probe, expression, old_expression, metadata = save_files_types_fixture(source, previous_chat)
    module = folder / 'CoreBoundary.swift'
    module.write_text(code)
    results = []
    for mode, flags in [('debug', []), ('optimized', ['-O'])]:
        run([swiftc, '-swift-version', '5', '-warnings-as-errors', '-module-cache-path', folder / 'cache',
             *flags, '-emit-module', '-emit-library', '-static', '-module-name', 'CoreBoundary', module,
             '-o', folder / 'libCoreBoundary.a', '-emit-module-path', folder / 'CoreBoundary.swiftmodule'])
        main = folder / 'main.swift'
        main.write_text(probe)
        command = [swiftc, '-swift-version', '5', '-warnings-as-errors', '-module-cache-path', folder / 'cache',
                   *flags, '-I', folder, '-L', folder, '-lCoreBoundary', main, '-o', folder / 'probe']
        run(command)
        result = run([folder / 'probe'])
        results.append({'mode': mode, 'positive': result.stdout.strip()})
        main.write_text(probe.replace(expression, old_expression))
        rejected = subprocess.run(list(map(str, command)), capture_output=True, text=True)
        assert rejected.returncode != 0 and "has no member '_asMessage'" in rejected.stderr, rejected.stderr
        results.append({'mode': mode, 'exact_266_expression_rejected': True})
    return {'signatures': metadata, 'runs': results}


def validate(source, swiftc):
    source = source.resolve(strict=True)
    plan = source_contract(source)
    print('full 244 / 1.1 source coverage', json.dumps(reference_coverage(source)), flush=True)
    with tempfile.TemporaryDirectory(prefix='nagramix-full244-parity-') as name:
        folder = Path(name)
        env = dict(os.environ, GIT_INDEX_FILE=str(folder / 'index'))
        tree = subprocess.check_output(['git', 'write-tree'], cwd=source).decode().strip()
        run(['git', 'read-tree', tree], cwd=source, env=env)
        before = reverse_parity(source, env)
        types = save_file_types(source, swiftc, folder, before[CHAT].decode())
        print('save files types', json.dumps(types), flush=True)
        code = copy_recovery_fixture(source)
        recovery = execute(swiftc, folder, 'CopyManagerRecovery', code)
        for label, old, new, diagnostic in [
            ('LostSingleReupload', ' || nagramiXCopyShouldReupload(message, error: error.errorDescription)', '',
             'single explicit rejection uploads the same pending copy'),
            ('LostAlbumReupload', ' || messages.allSatisfy({ nagramiXCopyShouldReupload($0.0, error: errorText) })', '',
             'whole copied album uploads after explicit rejection'),
            ('LostFallbackWireIdentity', '!($0 is OutgoingContentInfoMessageAttribute) }',
             '!($0 is OutgoingContentInfoMessageAttribute) && !($0 is OutgoingMessageInfoAttribute) }',
             'fallback preserves wire random_id'),
        ]:
            broken = code.replace(old, new)
            assert broken != code, label
            recovery += execute(swiftc, folder, label, broken, diagnostic)
        print('copy manager recovery', json.dumps(recovery), flush=True)
        code = copy_payload_fixture(source)
        payloads = execute(swiftc, folder, 'FullPaidBundlePayload', code)
        broken = code.replace('copies.map { $0.withUpdatedGroupingKey { _ in groupingKey } }',
                              'copies.map { $0.withUpdatedGroupingKey { _ in nil } }')
        assert broken != code
        payloads += execute(swiftc, folder, 'LostPaidAlbum', broken, 'paid media remain one album')
        print('full paid bundle payload', json.dumps(payloads), flush=True)
        code = media_cache_fixture(source)
        cache_io = execute(swiftc, folder, 'PlaintextMediaCache', code)
        for label, old, new, diagnostic in [
            ('RawCacheUpload', 'MediaBoxContent.export(path: sourcePath, to: path)',
             '(try? FileManager.default.copyItem(atPath: sourcePath, toPath: path)) != nil',
             'cached upload exports plaintext bytes'),
            ('RawArchiveCapture', 'data.export(to: destination)',
             '(try? FileManager.default.copyItem(atPath: data.path, toPath: destination)) != nil',
             'archive captures plaintext bytes'),
        ]:
            broken = code.replace(old, new)
            assert broken != code, label
            cache_io += execute(swiftc, folder, label, broken, diagnostic)
        print('plaintext cache IO', json.dumps(cache_io), flush=True)

        code = export_fixture(source)
        exports = execute(swiftc, folder, 'FullFileExport', code)
        for label, old, new, diagnostic in [
            ('UnsafeExportName', '(name as NSString).lastPathComponent.replacingOccurrences(of: "/", with: "_")',
             'name', 'export filename removes path components'),
            ('PartialFileExport', 'data.isComplete, !started.swap(true)', 'true, !started.swap(true)',
             'partial media cannot open the Files exporter'),
            ('LostExportCleanup', 'cleanup?()', '_ = cleanup', 'dismiss and completion clean the export exactly once'),
            ('UnsafeEncryptedCacheExport', 'guard data.export(to: tempFile.path) else {',
             'guard (try? FileManager.default.copyItem(atPath: data.path, toPath: tempFile.path)) != nil else {',
             'export uses the resource plaintext export API, not raw cache bytes'),
        ]:
            broken = code.replace(old, new)
            assert broken != code, label
            exports += execute(swiftc, folder, label, broken, diagnostic)
        print('full file export', json.dumps(exports), flush=True)
        code = read_fixture(source)
        preference_folder = folder / 'read-preferences'
        old_config = os.environ.get('XDG_CONFIG_HOME')
        os.environ['XDG_CONFIG_HOME'] = str(preference_folder)
        try:
            preferences = execute(swiftc, folder, 'CompleteSettingsParity', preferences_fixture(source))
            pip_code = pip_eligibility_fixture(source)
            pip = execute(swiftc, folder, 'PiPPolicy', pip_code)
            broken = pip_code.replace('let item, !item.isSecret else', 'let item, !item.isSecret, !item.peerIsCopyProtected else')
            assert broken != pip_code
            pip += execute(swiftc, folder, 'LostProtectedPiP', broken, '244 PiP source eligibility including protected ordinary video')
            print('complete settings parity', json.dumps(preferences), flush=True)
            print('PiP policy', json.dumps(pip), flush=True)
            reads = execute(swiftc, folder, 'ReadSynchronization', code)
            for label, old, new, diagnostic in [
                ('LostNativeWatermark', 'nagramiXNativePushState(transaction: transaction, peerId: peerId, state: readState))',
                 'readState)', 'native push must use the previous server boundary'),
                ('LostLocalUnreadReconciliation', 'nagramiXLocalUnreadMark(transaction: transaction, peerId: peerId, threadId: nil, serverValue: markedUnread)',
                 'markedUnread', 'reset lost the local unread decision'),
            ]:
                broken = code.replace(old, new)
                assert broken != code, label
                reads += execute(swiftc, folder, label, broken, diagnostic)
        finally:
            if old_config is None:
                os.environ.pop('XDG_CONFIG_HOME', None)
            else:
                os.environ['XDG_CONFIG_HOME'] = old_config
        print('read synchronization', json.dumps(reads), flush=True)
    return {'source_paths': len(plan['outputs']), 'save_files_types': types, 'copy_recovery': recovery,
            'paid_payloads': payloads, 'cache_io': cache_io, 'preferences': preferences, 'pip': pip, 'export': exports, 'reads': reads}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(validate(args.source, args.swiftc)), flush=True)
