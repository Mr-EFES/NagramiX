"""Preserve structured posts and attachment selection across both message editors."""
import hashlib
import json
from pathlib import Path


def apply_attachment_edit_roundtrip(source: Path, overlay: Path) -> None:
    plan = json.loads((overlay / 'attachment_edit_roundtrip_patches.json').read_text())
    inputs = {
        'submodules/TelegramUI/Sources/ChatControllerOpenAttachmentMenu.swift',
        'submodules/TelegramUI/Sources/ChatController.swift',
        'submodules/TelegramUI/Sources/Chat/ChatControllerLoadDisplayNode.swift',
        'submodules/TelegramCore/Sources/PendingMessages/RequestEditMessage.swift',
        'submodules/TelegramCore/Sources/ApiUtils/InstantPage.swift',
        'submodules/TelegramUI/Sources/ChatControllerNode.swift',
        'submodules/TelegramCore/Sources/ChatInputContent/ChatInputContentMedia.swift',
    }
    guards = {
        'submodules/AccountContext/Sources/ChatController.swift',
        'submodules/TelegramCore/Sources/ChatInputContent/ChatInputContentInstantPage.swift',
        'submodules/TelegramCore/Sources/SyncCore/SyncCore_RichTextMessageAttribute.swift',
        'submodules/TelegramCore/Sources/PendingMessages/PendingMessageUploadedContent.swift',
    }
    if (plan['target_pin'] != '24638bc69bd083981b178dd1e7f921eebbf7fc46'
            or plan['overlay_base_pin'] != '279f89e4d4f63f17227bf877dc3d8990f22ecd58'
            or plan['required_previous_stage'] != 'bulk_read_marker_storage'
            or any(plan[field].keys() != inputs for field in ('inputs', 'outputs', 'previous', 'replacements'))
            or any(plan[field].keys() != guards for field in ('guards', 'guard_sources'))
            or plan['native_guards']
            or any(plan[field] for field in ('copies', 'deletions', 'native_inputs'))):
        raise SystemExit('attachment_edit_roundtrip: inconsistent manifest')

    def checked(root: Path, name: str, expected: str) -> bytes:
        relative = Path(name)
        path = root / relative
        if (relative.is_absolute() or '..' in relative.parts or path.is_symlink()
                or not path.resolve().is_relative_to(root.resolve()) or not path.is_file()):
            raise SystemExit(f'attachment_edit_roundtrip: invalid file {name}')
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise SystemExit(f'attachment_edit_roundtrip: drift {name}')
        return data

    def template(name: str, expected: str) -> bytes:
        if plan['templates'].get(name) != expected:
            raise SystemExit(f'attachment_edit_roundtrip: unregistered template {name}')
        return checked(overlay, name, expected)

    for name, expected in plan['guards'].items():
        if checked(source, name, expected) != template(plan['guard_sources'][name], expected):
            raise SystemExit(f'attachment_edit_roundtrip: guard mismatch {name}')

    outputs = {}
    for name, expected in plan['inputs'].items():
        if checked(source, name, expected) != template(plan['previous'][name], expected):
            raise SystemExit(f'attachment_edit_roundtrip: input mismatch {name}')
        outputs[name] = template(plan['replacements'][name], plan['outputs'][name])

    for name, data in outputs.items():
        (source / name).write_bytes(data)
