import Foundation

// PresentationStrings/AccountManager/UIKit are IO boundaries. The production
// catalog resolver, initializer wiring, activation read and page order run below.
final class PresentationStrings {
    struct Component { let languageCode: String; let dict: [String: String] }
    let primaryComponent: Component
    let secondaryComponent: Component?
    init(_ primary: Component, _ secondary: Component? = nil) { primaryComponent = primary; secondaryComponent = secondary }
    var VoiceOver_Common_Page: String { primaryComponent.languageCode + ":page" }
    struct FormattedString { let string: String }
    func Items_NOfM(_ page: String, _ count: String) -> FormattedString { .init(string: primaryComponent.languageCode + ":" + page + "/" + count) }
}
let testData = try! JSONSerialization.jsonObject(with: Data(###"// TEST_DATA"###.utf8)) as! [String: Any]
let russian = testData["ru"] as! [String: String]
let english = testData["en"] as! [String: String]
let defaultPresentationStrings = PresentationStrings(.init(languageCode: "ru", dict: russian))
// RESOLVER

struct NoError: Error {}
final class TestDisposable {}
final class TestSignal<T> {
    let value: T
    init(_ value: T) { self.value = value }
    func start(next: (T) -> Void) -> TestDisposable { next(value); return TestDisposable() }
}
infix operator |> : AdditionPrecedence
func |> <A, B>(value: A, f: (A) -> B) -> B { f(value) }
func deliverOnMainQueue<T>(_ value: TestSignal<T>) -> TestSignal<T> { value }
struct TelegramAccountManagerTypes {}
struct LocalizationSettings { let primaryComponent: PresentationStrings.Component }
struct SharedDataKeys { static let localizationSettings = "language" }
struct TestSharedData {
    let value: LocalizationSettings
    func get<T>(_ type: T.Type) -> T? { value as? T }
}
final class TestAccountManager {
    let saved: String?
    init(_ saved: String?) { self.saved = saved }
    func getSharedData(_ key: String) -> TestSharedData? { saved.map { TestSharedData(value: .init(primaryComponent: .init(languageCode: $0, dict: [:]))) } }
    func transaction<T>(_ body: (TestAccountManager) -> T) -> TestSignal<T> { .init(body(self)) }
}
struct TestListTheme { let plainBackgroundColor = 0; let itemPrimaryTextColor = 0; let itemAccentColor = 0 }
struct TestIntroTheme { let startButtonColor = 0; let dotColor = 0 }
struct TestTheme { let list = TestListTheme(); let intro = TestIntroTheme() }
struct SolidRoundedButtonTheme { init(theme: TestTheme) {} }
final class SolidRoundedButtonNode {
    let title: String
    init(title: String, theme: SolidRoundedButtonTheme, glass: Bool, height: Double, cornerRadius: Double, isShimmering: Bool) { self.title = title }
}
final class RMIntroViewController {
    var pageAccessibilityLabel = ""
    var pageAccessibilityValue: ((Int, Int) -> String)?
    let strings: [String: String]
    let headlines: [String]
    let descriptions: [String]
    init(backgroundColor: Int, primaryColor: Int, buttonColor: Int, accentColor: Int, regularDotColor: Int, highlightedDotColor: Int, localizedStrings: [String: String], suggestedLocalizationSignal: Int) {
        self.strings = localizedStrings
        self.headlines = // HEADLINES
        self.descriptions = // DESCRIPTIONS
    }
}
final class SplashProbe {
    let controller: RMIntroViewController
    let startButton: SolidRoundedButtonNode
    let accountManager: TestAccountManager
    var activations: [String] = []
    init(strings: PresentationStrings, bundle: Bundle, savedCode: String? = nil) {
        self.accountManager = .init(savedCode)
        let theme = TestTheme(); let localizationSignal = 0
        // WIRING
    }
    // ACTIVATION_READ
    private func activateLocalization(_ code: String) { activations.append(code) }
    func pressStart() { activateDefaultLocalization() }
}

@main struct StartupLocalizationTests {
    static func main() throws {
        var checks = 0
        func check(_ condition: Bool, _ label: String) { if !condition { print(label); exit(91) }; checks += 1 }
        let root = URL(fileURLWithPath: NSTemporaryDirectory()).appendingPathComponent(UUID().uuidString + ".bundle")
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        for (code, values) in ["ru": russian, "en": english] {
            let directory = root.appendingPathComponent(code + ".lproj")
            try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
            let data = try PropertyListSerialization.data(fromPropertyList: values, format: .xml, options: 0)
            try data.write(to: directory.appendingPathComponent("Localizable.strings"))
        }
        let info: [String: Any] = ["CFBundleIdentifier": "org.nagramix.startup-test", "CFBundleDevelopmentRegion": "en"]
        try PropertyListSerialization.data(fromPropertyList: info, format: .xml, options: 0).write(to: root.appendingPathComponent("Info.plist"))
        let bundle = Bundle(url: root)!
        let order = [1, 2, 6, 3, 4, 5]
        let first = SplashProbe(strings: defaultPresentationStrings, bundle: bundle)
        for (index, page) in order.enumerated() {
            check(first.controller.headlines[index] == russian["Tour.Title\(page)"], "first launch uses Russian headlines with an English bundle fallback")
            check(first.controller.descriptions[index] == russian["Tour.Text\(page)"], "first launch uses approved Russian copy and page order")
        }
        check(first.startButton.title == russian["Tour.StartButton"], "first launch button uses Russian")
        first.pressStart(); check(first.activations == ["ru"], "first launch activation defaults to Russian")
        let selected = PresentationStrings(.init(languageCode: "en", dict: ["Tour.Title1": "Telegram", "Tour.Text1": "Server stock copy"]))
        let restored = SplashProbe(strings: selected, bundle: bundle, savedCode: "en")
        for (index, page) in order.enumerated() {
            check(restored.controller.headlines[index] == english["Tour.Title\(page)"], "saved English language controls every headline")
            check(restored.controller.descriptions[index] == english["Tour.Text\(page)"], "saved English uses bundled product copy")
        }
        check(restored.startButton.title == english["Tour.StartButton"], "saved English language controls the start button")
        check(restored.controller.pageAccessibilityLabel == "en:page" && restored.controller.pageAccessibilityValue?(3, 6) == "en:3/6", "VoiceOver follows the selected language")
        restored.pressStart(); check(restored.activations == ["en"] && restored.accountManager.saved == "en", "start preserves an existing explicit language")
        for code in ["ru-RU", "RU_ru", "en-US", "EN_us"] {
            let strings = PresentationStrings(.init(languageCode: code, dict: [:]))
            let probe = SplashProbe(strings: strings, bundle: bundle, savedCode: code)
            let expected = code.lowercased().hasPrefix("ru") ? russian : english
            check(probe.controller.strings == expected, "regional language uses its own bundled copy")
            probe.pressStart(); check(probe.activations == [code], "activation preserves the exact saved regional code")
        }
        let codes = testData["languages"] as! [String]
        for code in codes where code != "ru" && code != "en" {
            var pack = russian.mapValues { "[\(code)] " + $0 }
            pack["Tour.Title1"] = "Telegram"
            let strings = PresentationStrings(.init(languageCode: code, dict: pack))
            let probe = SplashProbe(strings: strings, bundle: bundle, savedCode: code)
            for key in russian.keys where key != "Tour.Title1" { check(probe.controller.strings[key] == pack[key], "downloaded language pack is respected for \(code)") }
            check(probe.controller.headlines[0] == "NagramiX", "server packs cannot rename the product")
            check(probe.startButton.title == pack["Tour.StartButton"], "button and downloaded tour use one language")
            probe.pressStart(); check(probe.activations == [code], "existing chosen language is never reset")
        }
        let primary = PresentationStrings.Component(languageCode: "fr", dict: ["Tour.Text1": "Bonjour", "Tour.Text2": "Tour.Text2", "Tour.Text3": " \n "])
        let secondary = PresentationStrings.Component(languageCode: "de", dict: ["Tour.Text2": "Nachrichten", "Tour.StartButton": "Loslegen"])
        let fallback = nagramiXIntroLocalizedStrings(PresentationStrings(primary, secondary), bundle: bundle)
        check(fallback["Tour.Text1"] == "Bonjour", "primary downloaded text wins")
        check(fallback["Tour.Text2"] == "Nachrichten" && fallback["Tour.StartButton"] == "Loslegen", "missing or key-valued text uses the configured secondary language")
        check(fallback["Tour.Text3"] == russian["Tour.Text3"], "blank text falls back to the product default")
        let empty = nagramiXIntroLocalizedStrings(PresentationStrings(.init(languageCode: "missing", dict: [:])), bundle: bundle)
        check(empty == russian, "missing packs never expose empty strings or localization keys")
        print("startup localization checks: \(checks); actual bundled RU/EN, \(codes.count) language routes, VoiceOver and saved-code activation")
    }
}
