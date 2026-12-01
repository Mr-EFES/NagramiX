"""Store captured bulk-read generations using the keyed Postbox string representation."""
import hashlib
import json
from pathlib import Path


def apply_bulk_read_marker_storage(source: Path, overlay: Path) -> None:
    plan = json.loads((overlay / 'bulk_read_marker_storage_patches.json').read_text())
    core = 'submodules/TelegramCore/Sources/'
    postbox = 'submodules/Postbox/Sources/'
    inputs = {core + 'NagramiXGhostReadActions.swift'}
    native = {
        postbox + 'PreferencesEntry.swift': '09ad00e9055085658908dae7517b2ac00f739758',
        postbox + 'Utils/Decoder/AdaptedPostboxDecoder.swift': '267c999109311cca5a644cea3906167d1ef0e030',
        postbox + 'Utils/Decoder/AdaptedPostboxKeyedDecodingContainer.swift': '63a79a17c7b0bc5fdf52a86d68fc8f77ee5c0e1e',
        postbox + 'Utils/Decoder/AdaptedPostboxUnkeyedDecodingContainer.swift': 'ebc3a779d7ace6b69e188fd549ec95ff91c2e753',
        postbox + 'Utils/Encoder/AdaptedPostboxEncoder.swift': '695f9663a85c3f13d7f573cd68745a20f0f51d85',
        postbox + 'Utils/Encoder/AdaptedPostboxKeyedEncodingContainer.swift': '9e0c500f75f6c9f2c8bfc60ea00715e51ba37534',
        postbox + 'Utils/Encoder/AdaptedPostboxUnkeyedEncodingContainer.swift': '874fac42f4d7ba72da24fb1ae8dd7772491fe17e',
    }
    guards = set(native) | {core + 'NagramiXReadModeActions.swift', postbox + 'Coding.swift'}
    if (plan['target_pin'] != '24638bc69bd083981b178dd1e7f921eebbf7fc46'
            or plan['overlay_base_pin'] != '279f89e4d4f63f17227bf877dc3d8990f22ecd58'
            or plan['required_previous_stage'] != 'mtproto_socket_streams'
            or any(plan[field].keys() != inputs for field in ('inputs', 'outputs', 'previous', 'replacements'))
            or any(plan[field].keys() != guards for field in ('guards', 'guard_sources'))
            or plan['native_guards'] != native
            or any(plan[field] for field in ('copies', 'deletions', 'native_inputs'))):
        raise SystemExit('bulk_read_marker_storage: inconsistent manifest')

    def checked(root: Path, name: str, expected: str) -> bytes:
        relative = Path(name)
        path = root / relative
        if (relative.is_absolute() or '..' in relative.parts or path.is_symlink()
                or not path.resolve().is_relative_to(root.resolve()) or not path.is_file()):
            raise SystemExit(f'bulk_read_marker_storage: invalid file {name}')
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise SystemExit(f'bulk_read_marker_storage: drift {name}')
        return data

    def template(name: str, expected: str) -> bytes:
        if plan['templates'].get(name) != expected:
            raise SystemExit(f'bulk_read_marker_storage: unregistered template {name}')
        return checked(overlay, name, expected)

    for name, expected in plan['guards'].items():
        if checked(source, name, expected) != template(plan['guard_sources'][name], expected):
            raise SystemExit(f'bulk_read_marker_storage: guard mismatch {name}')

    outputs = {}
    for name, expected in plan['inputs'].items():
        if checked(source, name, expected) != template(plan['previous'][name], expected):
            raise SystemExit(f'bulk_read_marker_storage: input mismatch {name}')
        outputs[name] = template(plan['replacements'][name], plan['outputs'][name])

    for name, data in outputs.items():
        (source / name).write_bytes(data)
