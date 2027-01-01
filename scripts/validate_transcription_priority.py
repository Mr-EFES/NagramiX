#!/usr/bin/env python3
"""Exercise the actual queue, settings and visible range. No audio, network or UIKit."""
import argparse
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from validate_local_copy_delivery import execute


def validate(source, swiftc):
    root = source / 'submodules'
    asr = root / 'NagramiXTranscription/Sources'
    runtime = (asr / 'Runtime.swift').read_text()
    history = (root / 'TelegramUI/Sources/ChatHistoryListNode.swift').read_text()
    start = history.index('    private lazy var nagramiXAutomaticTranscription =')
    end = history.index('\n    })', start) + len('\n    })')
    assert 'self.nagramiXAutomaticTranscription.update()' in history
    tests = (Path(__file__).parent / 'tests/NagramiXTranscriptionPriority.swift').read_text()
    fixture = '\n'.join([
        (asr / 'Settings.swift').read_text(),
        (asr / 'Coordinator.swift').read_text(),
        runtime[runtime.index('public final class NagramiXTranscriptionAutomatic'):],
        tests.replace('// VISIBLE RANGE', history[start:end]),
    ])
    with tempfile.TemporaryDirectory(prefix='transcription-priority-') as name:
        with patch.dict(os.environ, {'XDG_CONFIG_HOME': name}):
            for result in execute(swiftc, Path(name), 'TranscriptionPriority', fixture):
                print(result['mode'], result['output'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True, type=Path)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
