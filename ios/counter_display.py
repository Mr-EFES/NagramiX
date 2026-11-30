"""Apply the counter display preference to compact and localized counts."""
import hashlib
import json
from pathlib import Path


def apply_counter_display(source: Path, overlay: Path) -> None:
    plan = json.loads((overlay / 'counter_display_patches.json').read_text())
    inputs = {
        'build-system/GenerateStrings/GenerateStrings.py',
        'submodules/ChatListUI/Sources/ChatListController.swift',
        'submodules/Components/ReactionButtonListComponent/Sources/ReactionButtonListComponent.swift',
        'submodules/TelegramPresentationData/Sources/DefaultPresentationStrings.swift',
        'submodules/TelegramPresentationData/Sources/NumericFormat.swift',
        'submodules/TelegramPresentationData/Sources/PresentationData.swift',
        'submodules/TelegramUI/Components/Chat/ChatMessageDateAndStatusNode/Sources/ChatMessageDateAndStatusNode.swift',
        'submodules/TelegramUI/Components/Chat/ChatMessageShareButton/Sources/ChatMessageShareButton.swift',
        'submodules/TelegramUI/Components/ChatList/ChatListFilterTabContainerNode/Sources/ChatListFilterTabContainerNode.swift',
        'submodules/TelegramUI/Components/MessageInputPanelComponent/Sources/MessageInputPanelComponent.swift',
        'submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/PeerInfoData.swift',
        'submodules/TelegramUI/Components/PeerInfo/PeerInfoVisualMediaPaneNode/Sources/PeerInfoStoryPaneNode.swift',
        'submodules/TelegramUI/Components/Stories/StoryFooterPanelComponent/Sources/StoryFooterPanelComponent.swift',
        'submodules/TelegramUI/Sources/ChatHistoryNavigationButtons.swift',
        'submodules/TelegramUI/Sources/ChatInterfaceStateContextMenus.swift',
    }
    guards = {
        'submodules/MediaPlayer/Sources/ChunkMediaPlayerV2.swift',
        'submodules/NagramiXMediaSettings/Sources/NagramiXNumberSettings.swift',
        'submodules/SettingsUI/Sources/NagramiXSettingsController.swift',
    }
    native_inputs = {
        'submodules/Components/ReactionButtonListComponent/Sources/ReactionButtonListComponent.swift':
            '75f1db671e074c293d0ef14e9d56def00567f390',
        'submodules/TelegramUI/Components/Chat/ChatMessageShareButton/Sources/ChatMessageShareButton.swift':
            'fcfc2a50334be67317aa6d457af4364f08b0c349',
        'submodules/TelegramUI/Components/ChatList/ChatListFilterTabContainerNode/Sources/ChatListFilterTabContainerNode.swift':
            '859cc937b3d927618a26d957c6c1f4fe9ed9ce01',
        'submodules/TelegramUI/Components/MessageInputPanelComponent/Sources/MessageInputPanelComponent.swift':
            '23c05a0170e34f6d6d1ae396f14c12bf03d3c153',
        'submodules/TelegramUI/Sources/ChatHistoryNavigationButtons.swift':
            'de472c88f3e6dde7d3265f2e9f848c230139728d',
    }
    if (plan['target_pin'] != '24638bc69bd083981b178dd1e7f921eebbf7fc46'
            or plan['overlay_base_pin'] != '279f89e4d4f63f17227bf877dc3d8990f22ecd58'
            or plan['required_previous_stage'] != 'pip_audio_handoff'
            or any(plan[field].keys() != inputs for field in ('inputs', 'outputs', 'previous', 'replacements'))
            or any(plan[field].keys() != guards for field in ('guards', 'guard_sources'))
            or plan['native_inputs'] != native_inputs
            or any(plan[field] for field in ('copies', 'deletions', 'native_guards'))):
        raise SystemExit('counter_display: inconsistent manifest')

    def checked(root: Path, name: str, expected: str) -> bytes:
        relative = Path(name)
        path = root / relative
        if (relative.is_absolute() or '..' in relative.parts or path.is_symlink()
                or not path.resolve().is_relative_to(root.resolve()) or not path.is_file()):
            raise SystemExit(f'counter_display: invalid file {name}')
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise SystemExit(f'counter_display: drift {name}')
        return data

    def template(name: str, expected: str) -> bytes:
        if plan['templates'].get(name) != expected:
            raise SystemExit(f'counter_display: unregistered template {name}')
        return checked(overlay, name, expected)

    for name, expected in plan['guards'].items():
        if checked(source, name, expected) != template(plan['guard_sources'][name], expected):
            raise SystemExit(f'counter_display: guard mismatch {name}')

    outputs = {}
    for name, expected in plan['inputs'].items():
        if checked(source, name, expected) != template(plan['previous'][name], expected):
            raise SystemExit(f'counter_display: input mismatch {name}')
        outputs[name] = template(plan['replacements'][name], plan['outputs'][name])

    for name, data in outputs.items():
        (source / name).write_bytes(data)
