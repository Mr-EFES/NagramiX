"""Check the Intro 1 tracks, the source used by the app and its actual frame sampler."""
from pathlib import Path
import os
import plistlib
import subprocess
import sys
import tempfile

from album_editor import verify_stage_outputs
from validate_quick_format import block


def check_track(path, count):
    frames = plistlib.loads(path.read_bytes())
    assert len(frames) == len(set(frames)) == count, path
    for frame in frames:
        assert frame[:4] == b'RIFF' and int.from_bytes(frame[4:8], 'little') + 8 == len(frame)
        assert frame[8:16] == b'WEBPVP8X' and frame[20] & 16 and frame[30:34] == b'ALPH'
        assert (int.from_bytes(frame[24:27], 'little') + 1, int.from_bytes(frame[27:30], 'little') + 1) == (624, 492)


def validate(source, controller):
    plan = verify_stage_outputs(source, 'onboarding-neon-orbits')
    verify_stage_outputs(source, 'orbit-scalar-types')
    folder = source / 'submodules/RMIntro/Sources/platform/ios'
    assert '"Sources/**/*.m"' in (source / 'submodules/RMIntro/BUILD').read_text()
    assert '"Telegram-iOS/Resources/**/*"' in (source / 'Telegram/BUILD').read_text()
    for i in range(7):
        path = f'Telegram/Telegram-iOS/Resources/NagramiXOrbit{i}.nxmotion'
        assert plan['inputs'][path] is None
        check_track(source / path, 31 if i == 6 else 96)
    animation = (folder / 'NagramiXOrbitView.m').read_text()
    assert 'NagramiXOrbit%d' in animation and 'withExtension:@"nxmotion"' in animation
    assert '[self.view addSubview:_artwork]' in block(controller, '- (void)viewDidLoad')
    assert '[_artwork showPosition:position]' in block(controller, '- (void)scrollViewDidScroll:')
    assert 'UIAccessibilityIsReduceMotionEnabled()' in block(controller, '- (void)animateIn')
    assert all(token not in controller for token in ('telegram_plane', 'telegram_sphere', 'setupGL', '_glkView', 'on_draw_frame'))
    assert 'UIAccessibilityReduceMotionStatusDidChangeNotification' in animation
    assert 'UIApplicationDidBecomeActiveNotification' in animation and 'UIApplicationWillResignActiveNotification' in animation
    assert '[_timer invalidate]' in block(animation, '- (void)updatePlayback')
    assert 'generation == view->_generation' in animation and 'dispatch_async(dispatch_get_main_queue()' in animation
    assert 'NagramiXOnboardingImage(0)' in animation and 'imageByPreparingForDisplay' in animation
    fixture = Path(__file__).with_name('tests') / 'NagramiXOrbitPlayback.c'
    begin = animation.index('static const int NXPages')
    sampler = animation[begin:animation.index('// Each binary property list', begin)]
    with tempfile.TemporaryDirectory(prefix='intro-orbits-') as name:
        program = Path(name) / 'playback'
        code = fixture.read_text().replace('// PRODUCTION_SAMPLER', sampler)
        subprocess.run(['clang', '-x', 'c', '-std=c11', '-O2', '-Wall', '-Werror',
                        '-Wenum-float-conversion', '-', '-lm', '-o', program],
                       input=code, text=True, check=True)
        subprocess.run([program], check=True)
        if sys.platform == 'darwin':
            # The host sampler does not cover the UIKit timer and scroll position arithmetic.
            sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
            env = dict(os.environ, SDKROOT=sdk)
            env.pop('MACOSX_DEPLOYMENT_TARGET', None)
            headers = source / 'submodules/RMIntro/PublicHeaders/RMIntro'
            subprocess.run(['xcrun', '--sdk', 'iphoneos', 'clang', '-target', 'arm64-apple-ios15.0',
                            '-isysroot', sdk, '-fobjc-arc', '-fblocks', '-fmodules', f'-fmodules-cache-path={name}/modules',
                            '-fsyntax-only', '-Werror', '-Wenum-float-conversion', '-I', headers,
                            folder / 'NagramiXOrbitView.m'], env=env, check=True)
            print('Intro 1: complete NagramiXOrbitView.m checked against the iPhoneOS SDK.', flush=True)
    print('Intro 1: 607 transparent frames, 6 pages, 10 swipe directions, cancellation, hold and reduced motion verified.')
