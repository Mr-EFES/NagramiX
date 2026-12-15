#!/usr/bin/env python3
"""Check rendered debug labels against bundled RU/EN strings on the pinned base."""
import argparse
import json
from pathlib import Path
import re


# Reviewed diagnostic identifiers, paths, payload literals and enum keys.
# New UI strings must use localization rather than expand this list.
REVIEWED_RAW = json.loads(r'''
{
  "DebugController.swift": [
    "",
    "------ Additional Info ------\\n",
    "------ File: \\(name) ------\\n",
    "/",
    "/Documents/importcompleted",
    "/group-calls",
    "/logs/\\(type)",
    "/logs/notification-logs",
    "/logs/profile-logs",
    "/logs/share-logs",
    "/postbox",
    "/postbox/db",
    "1234",
    "123456",
    "All Logs",
    "CFBundleShortVersionString",
    "Chat/Context Menu/Back",
    "Chat/Context Menu/Telegram",
    "Critical Logs",
    "Group Call Logs",
    "HD · Bilinear",
    "HD · Lanczos",
    "Item List/Icons/Email",
    "Latest Logs",
    "Legacy",
    "Log-\\(type).txt",
    "Log-iOS-All.txt.zip",
    "Log-iOS-Full.txt.zip",
    "Log-iOS-Short.txt",
    "Log.txt",
    "Logs",
    "Notification Logs",
    "Profiles-iOS.txt.zip",
    "Profiles.txt",
    "Share Logs",
    "Storage Stats",
    "StorageReport.txt",
    "VGA (640×480)",
    "\\(additionalInfo)",
    "\\n",
    "app-logs",
    "application/text",
    "application/zip",
    "broadcast-logs",
    "destination.zip",
    "dev",
    "group.\\(Bundle.main.bundleIdentifier!)",
    "importstickers",
    "ios_display_pwa",
    "ios_killswitch_disable_neo_round_camera_v2",
    "json",
    "lock",
    "log-",
    "log-cpu-profile-\\(dateFormatter.string(from: Date())).txt",
    "notification-logs",
    "notificationcontent-logs",
    "org.telegram.third-party.stickerset",
    "qwerty",
    "siri-logs",
    "title",
    "widget-logs",
    "yyyy-MM-dd_HH-mm-ss"
  ],
  "DebugAccountsController.swift": [],
  "CrashReportsController.swift": [
    "",
    " (@\\(username))",
    " (Simulator)",
    "CFBundleShortVersionString",
    "CFBundleVersion",
    "Chat/Context Menu/Delete",
    "Chat/Context Menu/File",
    "Chat/Context Menu/Forward",
    "CrashReport-\\(report.id.prefix(12)).zip",
    "SIMULATOR_MODEL_IDENTIFIER",
    "Unknown",
    "\\(report.metadata.applicationVersion) (\\(report.metadata.buildVersion))",
    "alertsInfo",
    "application/zip",
    "arm64",
    "crash.json",
    "NagramiX_bot",
    "information",
    "init(coder:) has not been implemented",
    "metadata.json",
    "org.telegram.crash-report-ui",
    "report.txt",
    "report.zip",
    "reportsHeader",
    "showAlerts",
    "unknown",
    "x86_64"
  ]
}
''')

def strings(path):
    pairs = re.findall(r'^"((?:[^"\\]|\\.)*)"\s*=\s*"((?:[^"\\]|\\.)*)";', path.read_text(), re.M)
    decoded = [(json.loads('"' + k + '"'), json.loads('"' + v + '"')) for k, v in pairs]
    assert len(dict(decoded)) == len(decoded), f"Duplicate key: {path}"
    return dict(decoded)


def validate_native(source):
    """Check the rendered debug module, including strings in interpolated expressions."""
    from localization_literals import canonical, literals
    root = Path(__file__).resolve().parents[1]
    labels = json.loads((root / "ios/upstream_13_5/debug-localization.json").read_text())
    catalogs = {p.parent.stem: strings(p) for p in
                (source / "submodules/NagramiXCore/Resources").glob("*.lproj/Localizable.strings")}
    codes = {row["code"] for row in json.loads((root / "ios/app_language_localization/languages.json").read_text())["languages"]}
    if catalogs.keys() != codes:
        raise ValueError("Incomplete set of debug languages")
    # Only protocol IDs, filenames, technical model names and diagnostic data.
    technical = {
        "DebugController.swift": {"QuickJS", "JSC", "bot", "debug-widget-wallet", "debug-widget-wallet:0",
            "EQCD39VS5jcptHL8vMjEXrzGaRcCVYto7HUn4bpAOg8xqB2N", "Dictation-Audio-%1$@.zip",
            "Dictation-Audio-iOS.zip", "sync-recording.json"},
        "SimPlanStatusCheck.swift": {"CTRadioAccessTechnology", "SimPlanCheck", "title", "text", "input"},
        "SpeechModelsDebugController.swift": {"%1$@ v%2$@"},
        "CrashReportsController.swift": {"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.-", "%1$@_%2$@_%3$@.zip"},
        "WidgetDebugPosts.swift": {"/%1$@.bundle", "WidgetConformance", "channel.json", "auto", ".html",
            '"surface":"profile"', "WidgetStress", "WidgetGames"},
    }
    used = set()
    def check(text, name):
        for start, end, parts in literals(text):
            key = canonical(parts)
            if text[:start].endswith((".nagramiXDebugLocalized(", "localize(")):
                if all(kind == "text" for kind, _ in parts):
                    used.add(key)
            elif any(kind == "text" and re.search("[A-Za-zА-Яа-яЁё]", value) for kind, value in parts):
                if text[start+1:end-1] not in REVIEWED_RAW.get(name, ()) and key not in technical.get(name, ()):
                    raise ValueError(f"Untranslated debug text in {name}: {key}")
            for kind, value in parts:
                if kind == "arg":
                    check(value, name)
    folder = source / "submodules/DebugSettingsUI/Sources"
    for path in sorted(folder.glob("*.swift")):
        check(path.read_text(), path.name)
    controller = (folder / "DebugController.swift").read_text()
    for var in ("option.title", "value.debugTitle", "mode.debugTitle"):
        if f"nagramiXDebugLocalized({var})" not in controller:
            raise ValueError(f"Missing translated debug option: {var}")
    if "title: mode.debugTitle" in controller or labels.keys() - used:
        raise ValueError("Some debug translations are disconnected from their display sites")
    fmt = re.compile(r"%(?:[1-9][0-9]*\$)?(?:\.\d+)?[@dfisu]|%%|%")
    for label in used:
        key = "NagramiX.Debug." + label
        for code, catalog in catalogs.items():
            value = catalog.get(key)
            if not value or sorted(fmt.findall(label)) != sorted(fmt.findall(value)):
                raise ValueError(f"Missing or invalid debug translation: {code} {label}")
    print(f"Checked debug UI for Telegram 13.5: {len(used)} labels in {len(codes)} languages")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    versions = args.source / "versions.json"
    if versions.is_file() and json.loads(versions.read_text()).get("app") == "13.5":
        validate_native(args.source)
        return
    resources = args.source / "submodules/NagramiXCore/Resources"
    ru = strings(resources / "ru.lproj/Localizable.strings")
    en = strings(resources / "en.lproj/Localizable.strings")
    keys = set()
    for name in ("DebugController.swift", "DebugAccountsController.swift", "CrashReportsController.swift"):
        text = (args.source / "submodules/DebugSettingsUI/Sources" / name).read_text()
        stripped = re.sub(r'nagramiXDebugLocalized\("((?:[^"\\]|\\.)*)"\)', 'LOCALIZED', text)
        raw_literals = set(re.findall(r'"((?:[^"\\]|\\.)*)"', stripped))
        assert raw_literals <= set(REVIEWED_RAW[name]), f"Unreviewed/untranslated UI in {name}: {raw_literals - set(REVIEWED_RAW[name])}"
        literals = re.findall(r'nagramiXDebugLocalized\("((?:[^"\\]|\\.)*)"\)', text)
        if name == "DebugController.swift":
            # Enum values remain stable; every display site localizes them.
            literals += re.findall(r'return "([^"\n]+)"', text[:text.index("    func perform(arguments:")])
            assert "nagramiXDebugLocalized(option.title)" in text
            assert "nagramiXDebugLocalized(value.debugTitle)" in text
            assert "nagramiXDebugLocalized(mode.debugTitle)" in text
        for literal in literals:
            # Account IDs are numeric runtime values, not translatable text.
            if literal.startswith(r"\("):
                continue
            english = json.loads('"' + literal + '"')
            key = "NagramiX.Debug." + english
            assert key in ru and ru[key].strip(), f"Missing Russian debug label: {english}"
            placeholders = lambda value: re.findall(r'%(?:[0-9]+\$)?[@dfius]', value)
            assert placeholders(english) == placeholders(ru[key]), key
            assert re.search('[А-Яа-яЁё]', ru[key]) or english in {"JPEG X", "VGA (640×480)"}, key
            if "%@" in english:
                assert en.get(key) == english
            keys.add(key)
        assert '.genericSuccess("' not in text, "Untranslated status message"
        assert 'text: "Preparation failed.' not in text
    assert "NagramiX.Debug.Use Modern Video Message Pipeline" in keys
    assert "NagramiX.Debug.Send Profile Logs" in keys
    controller = (args.source / "submodules/DebugSettingsUI/Sources/DebugController.swift").read_text()
    assert "Telegram for iOS" not in controller
    assert 'nagramiXDebugLocalized("NagramiX for iOS %@ (%@)\\n%@")' in controller
    assert 'import NagramiXCore' in (args.source / "submodules/DebugSettingsUI/Sources/CrashReportsController.swift").read_text()
    print(f"PASS: {len(keys)} debug UI labels/templates including dynamic menus and crash reports have Russian translations; branding/format arguments preserved")


if __name__ == "__main__":
    main()
