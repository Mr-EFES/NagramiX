#!/usr/bin/env python3
"""Verify dimensions are assigned from the committed camera connection."""

import argparse
from pathlib import Path
import tempfile

from validate_local_copy_delivery import execute
from validate_quick_format import block


def validate(source, swiftc):
    camera = source / 'submodules/Camera/CameraLegacy/Sources'
    output = (camera / 'CameraOutput.swift').read_text()
    legacy = (camera / 'LegacyCamera.swift').read_text()
    configure_output = block(output, 'func configure(for session:')
    assert 'maxPhotoDimensions' not in configure_output and 'updatePhotoResolution(' not in configure_output
    configure_session = block(legacy, 'private func configure(_ f:')
    assert configure_session.index('commitConfiguration()') < configure_session.index('.updatePhotoResolution(')
    assert configure_session.count('.updatePhotoResolution(') == 2
    capture = block(output, 'func takePhoto(orientation:')
    assert capture.index('dimensions.width > 0 && dimensions.height > 0') < capture.index('settings.maxPhotoDimensions = dimensions')
    fixtures = Path(__file__).with_name('tests') / 'NagramiXLegacyPhotoResolution.swift'
    update = block(output, 'func updatePhotoResolution(device:')
    tests = fixtures.read_text().replace('// UPDATE_PHOTO_RESOLUTION', update)
    with tempfile.TemporaryDirectory(prefix='nagramix-legacy-photo-') as name:
        for result in execute(swiftc, Path(name), 'LegacyPhotoResolution', tests):
            print(result['mode'], result['output'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--swiftc', required=True)
    args = parser.parse_args()
    validate(args.source, args.swiftc)
