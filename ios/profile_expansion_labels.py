"""Keep navigation label geometry aligned when profile and chat headers differ."""
import hashlib
import json
from pathlib import Path


def apply_profile_expansion_labels(source: Path, overlay: Path) -> None:
    plan = json.loads((overlay / 'profile_expansion_labels_patches.json').read_text())
    inputs = {'submodules/TelegramUI/Components/NavigationExpansionTransition/Sources/NavigationExpansionRendererImpl.swift'}
    guards = {'submodules/GalleryUI/Sources/Items/UniversalVideoGalleryItem.swift', 'submodules/TelegramUI/Components/NavigationExpansionTransition/BUILD', 'submodules/TelegramUI/Components/NavigationExpansionTransition/Sources/ExpansionCurve.swift', 'submodules/TelegramUI/Components/NavigationExpansionTransition/Sources/ExpansionGeometry.swift', 'submodules/TelegramUI/Components/NavigationExpansionTransition/Sources/ExpansionChoreography.swift', 'submodules/Display/Source/CALayerCornerRadii.swift', 'submodules/TelegramUI/Components/NavigationExpansionTransition/Sources/NavigationExpansionProviding.swift'}
    if (plan['target_pin'] != '24638bc69bd083981b178dd1e7f921eebbf7fc46'
            or plan['overlay_base_pin'] != '279f89e4d4f63f17227bf877dc3d8990f22ecd58'
            or plan['required_previous_stage'] != 'video_replay_completion'
            or any(plan[field].keys() != inputs for field in ('inputs', 'outputs', 'previous', 'replacements'))
            or any(plan[field].keys() != guards for field in ('guards', 'guard_sources'))
            or any(plan[field] for field in ('copies', 'deletions'))
            or plan['native_inputs'] != {'submodules/TelegramUI/Components/NavigationExpansionTransition/Sources/NavigationExpansionRendererImpl.swift': '74e68b076d14c51e7f06806a8f84eace8900f60c'}
            or plan['native_guards'] != {'submodules/TelegramUI/Components/NavigationExpansionTransition/Sources/ExpansionChoreography.swift': '0a0cf22c44e2447fab1c46314948007f48b6d745', 'submodules/TelegramUI/Components/NavigationExpansionTransition/Sources/ExpansionGeometry.swift': '0bb9c1d58a194de108464f7a7efd98498ec7b27c', 'submodules/TelegramUI/Components/NavigationExpansionTransition/Sources/ExpansionCurve.swift': 'e7cae32586e84c5d98af342d551c84315a3a9629', 'submodules/TelegramUI/Components/NavigationExpansionTransition/Sources/NavigationExpansionProviding.swift': 'be8f755d5117e05c277f898a455ed43b9c304c56', 'submodules/TelegramUI/Components/NavigationExpansionTransition/BUILD': '1730187b1c66ad9f203fb1a3b4899213abc099c5', 'submodules/Display/Source/CALayerCornerRadii.swift': 'b16df2993262b8518072d31faa0a3d84d69b913e'}):
        raise SystemExit('profile_expansion_labels: inconsistent manifest')

    def checked(root: Path, name: str, expected: str) -> bytes:
        relative = Path(name)
        path = root / relative
        if (relative.is_absolute() or '..' in relative.parts or path.is_symlink()
                or not path.resolve().is_relative_to(root.resolve()) or not path.is_file()):
            raise SystemExit(f'profile_expansion_labels: invalid file {name}')
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise SystemExit(f'profile_expansion_labels: drift {name}')
        return data

    def template(name: str, expected: str) -> bytes:
        if plan['templates'].get(name) != expected:
            raise SystemExit(f'profile_expansion_labels: unregistered template {name}')
        return checked(overlay, name, expected)

    for name, expected in plan['guards'].items():
        if checked(source, name, expected) != template(plan['guard_sources'][name], expected):
            raise SystemExit(f'profile_expansion_labels: guard mismatch {name}')

    outputs = {}
    for name, expected in plan['inputs'].items():
        if checked(source, name, expected) != template(plan['previous'][name], expected):
            raise SystemExit(f'profile_expansion_labels: input mismatch {name}')
        outputs[name] = template(plan['replacements'][name], plan['outputs'][name])

    for name, data in outputs.items():
        (source / name).write_bytes(data)
