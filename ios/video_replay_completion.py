"""Restart completed videos, preserve paused positions and close only the completed playback session."""
import hashlib
import json
from pathlib import Path


def apply_video_replay_completion(source: Path, overlay: Path) -> None:
    plan = json.loads((overlay / 'video_replay_completion_patches.json').read_text())
    inputs = {
        'submodules/GalleryUI/Sources/Items/UniversalVideoGalleryItem.swift',
        'submodules/MediaPlayer/Sources/ChunkMediaPlayerV2.swift',
        'submodules/MediaPlayer/Sources/MediaPlayer.swift',
        'submodules/TelegramUniversalVideoContent/Sources/HLSVideoNativeContentNode.swift',
        'submodules/TelegramUniversalVideoContent/Sources/NativeVideoContent.swift',
        'submodules/TelegramUniversalVideoContent/Sources/SystemVideoContent.swift',
    }
    guards = {
        'submodules/AccountContext/Sources/UniversalVideoNode.swift',
        'submodules/GalleryUI/Sources/GalleryControllerNode.swift',
        'submodules/SSignalKit/SwiftSignalKit/Source/Atomic.swift',
        'submodules/TelegramUI/Resources/WebEmbed/Youtube.html',
        'submodules/TelegramUI/Resources/WebEmbed/YoutubeUserScript.js',
        'submodules/TelegramUniversalVideoContent/Sources/PlatformVideoContent.swift',
        'submodules/TelegramUniversalVideoContent/Sources/WebEmbedPlayerNode.swift',
        'submodules/TelegramUniversalVideoContent/Sources/WebEmbedVideoContent.swift',
        'submodules/TelegramUniversalVideoContent/Sources/YoutubeEmbedImplementation.swift',
    }
    if (plan['target_pin'] != '24638bc69bd083981b178dd1e7f921eebbf7fc46'
            or plan['overlay_base_pin'] != '279f89e4d4f63f17227bf877dc3d8990f22ecd58'
            or plan['required_previous_stage'] != 'youtube_watch_play_intent'
            or any(plan[field].keys() != inputs for field in ('inputs', 'outputs', 'previous', 'replacements'))
            or any(plan[field].keys() != guards for field in ('guards', 'guard_sources'))
            or any(plan[field] for field in ('copies', 'deletions', 'native_inputs', 'native_guards'))):
        raise SystemExit('video_replay_completion: inconsistent manifest')

    def checked(root: Path, name: str, expected: str) -> bytes:
        relative = Path(name)
        path = root / relative
        if (relative.is_absolute() or '..' in relative.parts or path.is_symlink()
                or not path.resolve().is_relative_to(root.resolve()) or not path.is_file()):
            raise SystemExit(f'video_replay_completion: invalid file {name}')
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise SystemExit(f'video_replay_completion: drift {name}')
        return data

    def template(name: str, expected: str) -> bytes:
        if plan['templates'].get(name) != expected:
            raise SystemExit(f'video_replay_completion: unregistered template {name}')
        return checked(overlay, name, expected)

    for name, expected in plan['guards'].items():
        if checked(source, name, expected) != template(plan['guard_sources'][name], expected):
            raise SystemExit(f'video_replay_completion: guard mismatch {name}')

    outputs = {}
    for name, expected in plan['inputs'].items():
        if checked(source, name, expected) != template(plan['previous'][name], expected):
            raise SystemExit(f'video_replay_completion: input mismatch {name}')
        outputs[name] = template(plan['replacements'][name], plan['outputs'][name])

    for name, data in outputs.items():
        (source / name).write_bytes(data)
