#!/usr/bin/env python3
"""Рано проверить настоящие импорты геометрии в новых Swift test boundaries."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from validate_round_video_replay_stability import UI_BOUNDARY
from validate_pip_gallery_placeholder import CORE_GRAPHICS_IMPORT, DECORATION_BOUNDARY
from validate_download_sheet_edge import LAYOUT_BOUNDARY
from temporary_notice_recovery_runtime import BOUNDARY as TEMPORARY_NOTICE_BOUNDARY
from validate_edit_history_number_badges import GEOMETRY_BOUNDARY as REVISION_BADGE_BOUNDARY
from validate_pip_visual_continuity import GEOMETRY_BOUNDARY as PIP_CONTINUITY_BOUNDARY
from round_video_editor_runtime import GEOMETRY_BOUNDARY as ROUND_VIDEO_EDITOR_BOUNDARY
from round_replacement_geometry_runtime import BOUNDARY as ROUND_REPLACEMENT_BOUNDARY
from download_sheet_vector_contour_runtime import BOUNDARY as DOWNLOAD_CONTOUR_BOUNDARY
from bubble_selection_edge_runtime import BOUNDARY as BUBBLE_EDGE_BOUNDARY
from app_font_selection_apple import ACCESS_IMPORTS as FONT_ACCESS_IMPORTS
from font_preview_apply_runtime import IMPORTS as FONT_PREVIEW_IMPORTS
from wide_panel_consistency_runtime import BOUNDARY as WIDE_PANEL_BOUNDARY
from system_web_picture_in_picture_runtime import BOUNDARY as SYSTEM_WEB_BOUNDARY
from system_web_picture_in_picture_gallery_runtime import BOUNDARY as SYSTEM_WEB_GALLERY_BOUNDARY
from original_video_mode_runtime import GEOMETRY_IMPORTS as ORIGINAL_VIDEO_IMPORTS
from feature_photo_policy_runtime import GEOMETRY_IMPORTS as PHOTO_POLICY_IMPORTS
from feature_wide_post_envelope_runtime import GEOMETRY_IMPORTS as WIDE_POST_IMPORTS
from native_pip_refinement_runtime import GEOMETRY_IMPORTS as NATIVE_PIP_IMPORTS
from tab_visibility_runtime import GEOMETRY_IMPORTS as TAB_VISIBILITY_IMPORTS
from round_video_encoding_runtime import GEOMETRY_IMPORTS as ROUND_ENCODING_IMPORTS
from validate_settings_category_bar_layout import GEOMETRY_IMPORTS as CATEGORY_BAR_IMPORTS
from validate_telegram_13_5_messages import LONG_SCREENSHOT_IMPORTS


PROBE = r'''
@main struct GeometryImportCheck {
    static func main() {
        let first = CGSize(width: 120, height: 120)
        let second = CGSize(width: 348, height: 348)
        precondition(first != second)
        precondition(first == CGSize(width: 120, height: 120))
        let frame = CGRect(origin: .zero, size: second)
        precondition(frame == CGRect(x: 0, y: 0, width: 348, height: 348))
        precondition(frame.origin == CGPoint.zero)
        let dimension: Int32 = 348
        precondition(CGSize(width: Int(dimension), height: Int(dimension)) == second)
        precondition(frame.minX == 0 && frame.minY == 0)
        precondition(frame.width == 348 && frame.height == 348)
        precondition(frame.offsetBy(dx: 5, dy: 8) == CGRect(x: 5, y: 8, width: 348, height: 348))
    }
}
'''


def check(swiftc):
    gallery_fixture = (Path(__file__).parent / 'tests/NagramiXGalleryPlaybackRecovery.swift').read_text()
    preview_fixture = (Path(__file__).parent / 'tests/NagramiXRoundPreviewPlayback.swift').read_text()
    boundaries = {
        'round-row': UI_BOUNDARY,
        'pip-handoff': CORE_GRAPHICS_IMPORT + 'import Foundation\n',
        'pip-snapshot': DECORATION_BOUNDARY,
        'download-layout': LAYOUT_BOUNDARY,
        'temporary-notice': TEMPORARY_NOTICE_BOUNDARY,
        'revision-badge': REVISION_BADGE_BOUNDARY,
        'pip-continuity': PIP_CONTINUITY_BOUNDARY,
        'round-video-editor': ROUND_VIDEO_EDITOR_BOUNDARY,
        'round-replacement': ROUND_REPLACEMENT_BOUNDARY.split('struct CATransform3D')[0],
        'download-contour': DOWNLOAD_CONTOUR_BOUNDARY.split('struct UIRectCorner')[0],
        'bubble-selection-edge': BUBBLE_EDGE_BOUNDARY.split('struct UIEdgeInsets')[0],
        'font-public-access': FONT_ACCESS_IMPORTS,
        'font-preview-layout': FONT_PREVIEW_IMPORTS,
        'wide-panels': WIDE_PANEL_BOUNDARY,
        'system-web-bridges': SYSTEM_WEB_BOUNDARY.split('final class ValuePromise')[0],
        'system-web-gallery': SYSTEM_WEB_GALLERY_BOUNDARY.split('var clock:Double')[0],
        'original-video-send': ORIGINAL_VIDEO_IMPORTS,
        'photo-policy': PHOTO_POLICY_IMPORTS,
        'wide-post-envelope': WIDE_POST_IMPORTS,
        'native-pip-gesture': NATIVE_PIP_IMPORTS,
        'tab-visibility': TAB_VISIBILITY_IMPORTS,
        'round-preview-playback': preview_fixture.split('// PREVIEW_PROFILE', 1)[0],
        'round-encoding-pipeline': ROUND_ENCODING_IMPORTS,
        'settings-category-bar': CATEGORY_BAR_IMPORTS,
        'long-screenshot': LONG_SCREENSHOT_IMPORTS,
        'gallery-playback-recovery': gallery_fixture.split('class UIGestureRecognizer', 1)[0],
    }
    report = {'boundaries': [], 'apple_import_negatives': [],
              'boundary': 'Actual test boundary imports and geometry operators; no UIKit or whole-app SDK build.'}
    with tempfile.TemporaryDirectory(prefix='nagramix-geometry-imports-') as temporary:
        root = Path(temporary)
        common = [str(swiftc), '-swift-version', '5', '-parse-as-library',
                  '-warnings-as-errors', '-module-cache-path', str(root / 'cache')]
        for name, boundary in boundaries.items():
            # Linux Foundation already exports these conformances. Require the
            # real conditional import too, then exercise it with Apple Swift in CI.
            assert CORE_GRAPHICS_IMPORT in boundary, name
            source = root / (name + '.swift')
            source.write_text(boundary + PROBE)
            for mode, flags in [('debug', []), ('optimized', ['-O'])]:
                binary = root / (name + '-' + mode)
                result = subprocess.run(common + flags + [str(source), '-o', str(binary)],
                                        text=True, capture_output=True)
                assert result.returncode == 0, result.stdout + result.stderr
                subprocess.run([str(binary)], check=True, timeout=30)
                binary.unlink()
                report['boundaries'].append({'name': name, 'mode': mode, 'passed': True})
            if sys.platform == 'darwin':
                source.write_text(boundary.replace(CORE_GRAPHICS_IMPORT, '') + PROBE)
                result = subprocess.run(common + ['-typecheck', str(source)],
                                        text=True, capture_output=True)
                assert result.returncode != 0 and any(
                    phrase in result.stderr for phrase in
                    ("cannot be applied to two 'CGSize'", "cannot be applied to two 'CGRect'",
                     "cannot be applied to two 'CGPoint'", "type 'CGRect' has no member 'zero'")), result.stdout + result.stderr
                report['apple_import_negatives'].append({'name': name, 'old_missing_import_rejected': True})
    if sys.platform != 'darwin':
        report['apple_import_negative_boundary'] = 'Runs only with Apple Swift; Linux Foundation differs.'
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--swiftc', type=Path, required=True)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    report = check(args.swiftc)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
