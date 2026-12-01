"""Use dispatch I/O without auxiliary CFStreams for the MTProto socket."""
import hashlib
import json
from pathlib import Path


def apply_mtproto_socket_streams(source: Path, overlay: Path) -> None:
    plan = json.loads((overlay / 'mtproto_socket_streams_patches.json').read_text())
    base = 'submodules/MtProtoKit/Sources/'
    native = {
        base + 'GCDAsyncSocket.h': 'c329cd4b7da9a558cca15f3372cccbfbd304d3a5',
        base + 'GCDAsyncSocket.m': '66c1f48d16f015bc0a06e6aebe764d7be5d23a8f',
    }
    inputs = set(native) | {base + 'MTTcpConnection.m'}
    if (plan['target_pin'] != '24638bc69bd083981b178dd1e7f921eebbf7fc46'
            or plan['overlay_base_pin'] != '279f89e4d4f63f17227bf877dc3d8990f22ecd58'
            or plan['required_previous_stage'] != 'caption_edit_compile'
            or any(plan[field].keys() != inputs for field in ('inputs', 'outputs', 'previous', 'replacements'))
            or plan['native_inputs'] != native
            or any(plan[field] for field in ('guards', 'guard_sources', 'copies', 'deletions', 'native_guards'))):
        raise SystemExit('mtproto_socket_streams: inconsistent manifest')

    def checked(root: Path, name: str, expected: str) -> bytes:
        relative = Path(name)
        path = root / relative
        if (relative.is_absolute() or '..' in relative.parts or path.is_symlink()
                or not path.resolve().is_relative_to(root.resolve()) or not path.is_file()):
            raise SystemExit(f'mtproto_socket_streams: invalid file {name}')
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise SystemExit(f'mtproto_socket_streams: drift {name}')
        return data

    def template(name: str, expected: str) -> bytes:
        if plan['templates'].get(name) != expected:
            raise SystemExit(f'mtproto_socket_streams: unregistered template {name}')
        return checked(overlay, name, expected)

    outputs = {}
    for name, expected in plan['inputs'].items():
        if checked(source, name, expected) != template(plan['previous'][name], expected):
            raise SystemExit(f'mtproto_socket_streams: input mismatch {name}')
        outputs[name] = template(plan['replacements'][name], plan['outputs'][name])

    for name, data in outputs.items():
        (source / name).write_bytes(data)
