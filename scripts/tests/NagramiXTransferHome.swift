import Foundation

// Run the actual home builder with a recording view hierarchy. UIKit itself is
// type-checked with the same builder in the iPhoneOS portion of the suite.
private final class UIStackView {
    enum Distribution { case fillEqually }
    var distribution: Distribution?
    var spacing: CGFloat = 0
    // Like a stack view, retain children while the controller populates them.
    private var children: [UIStackView] = []
    private var text: String?
    var tap: (() -> Void)?
    var items: [String] { [text].compactMap { $0 } + children.flatMap { $0.items } }
    var controls: [() -> Void] { [tap].compactMap { $0 } + children.flatMap { $0.controls } }
    func addArrangedSubview(_ view: UIStackView) { children.append(view) }
    func addArrangedSubview(_ label: String) {
        let view = UIStackView()
        view.text = label
        children.append(view)
    }
    func addArrangedSubview(_ value: Label) { addArrangedSubview(value.text) }
    func setCustomSpacing(_ spacing: CGFloat, after: Label) {}
}

private struct Label {
    let text: String
    struct Font { let pointSize: CGFloat = 17 }
    var font = Font()
    var intrinsicContentSize: CGSize { CGSize(width: CGFloat(text.count) * 9, height: 20) }
}

private struct NagramiXTransferHome {
    let primary, accent, surface: Int
    let dark: Bool
    // ACTION_GAP
    // MINIMUM_WIDTH
    func phones() -> String { "phones" }
    func illustration(_ image: String) -> String { image }
    func latest(heading: Label, empty: Label?, hint: Label) -> UIStackView {
        let stack = UIStackView()
        stack.addArrangedSubview(heading)
        if let empty {
            stack.addArrangedSubview(empty)
            stack.addArrangedSubview(hint)
        }
        return stack
    }
    func tile(export: Bool, title: Label, enabled: Bool, hint: Label, run: @escaping () -> Void) -> UIStackView {
        let tile = UIStackView()
        tile.addArrangedSubview(export ? "out" : "in")
        tile.addArrangedSubview(title)
        tile.addArrangedSubview(hint)
        if enabled { tile.tap = run }
        return tile
    }
    func notice(_ label: Label) -> Label { label }
}

private enum NagramiXTransferSection { static let allCases = Array(0 ..< 7) }

private final class NagramiXSettingsTransferController {
    enum Page { case home, export }
    enum Style { case headline, subheadline }
    struct Copy { let created = 10, count = 9, size = 800; let sectionCount: Int? }
    struct Store { var lastImport: Int? }
    var store = Store()
    var lastCopy: Copy?
    let page: Page
    let context: Int
    let content = UIStackView()
    var homeActions: (stack: UIStackView, minimumWidth: CGFloat)?
    var busy = false
    var events: [String] = []
    let list = (itemPrimaryTextColor: 1, itemAccentColor: 2, itemBlocksBackgroundColor: 3)
    struct Theme { let overallDarkAppearance = true }
    struct Presentation { let theme = Theme() }
    let presentation = Presentation()
    struct Size { var isAccessibilityCategory = false }
    struct Traits { var preferredContentSizeCategory = Size() }
    let traitCollection = Traits()
    var language = "ru"
    var strings: [String: [String: String]] = [:]
    init(context: Int, page: Page) { self.context = context; self.page = page }
    func localized(_ key: String) -> String {
        if key == "None" { return key }
        return strings["NagramiX.SettingsTransfer." + key]![language]!
    }
    func label(_ value: String, secondary: Bool = false, style: Style) -> Label { Label(text: value) }
    func homeHeading(_ key: String) -> Label { Label(text: key) }
    func date(_ value: Int) -> String { "date-\(value)" }
    func bytes(_ value: Int) -> String { "bytes-\(value)" }
    func number(_ value: Int) -> String { String(value) }
    func formatted(_ key: String, count: Int) -> String { "\(count)/7" }
    func metadataRow(_ name: String, value: String) -> String { name + "=" + value }
    func separator(in stack: UIStackView) {}
    func importHistory(_ last: Int) { content.addArrangedSubview("undo-\(last)") }
    func push(_ target: NagramiXSettingsTransferController) {
        precondition(target.page == .export && target.context == context)
        events.append("export")
    }
    func pickArchive() { events.append("picker") }
    // BUILD_HOME

    static func check(_ labels: [String: [String: String]]) {
        let languages = labels["NagramiX.SettingsTransfer.Home.Info"]!.keys
        precondition(languages.count == 71)
        for language in languages {
            let home = NagramiXSettingsTransferController(context: 42, page: .home)
            home.language = language
            home.strings = labels
            home.buildHome()
            let text = home.content.items
            precondition(text.prefix(5) == ["phones", "Latest", "None", home.localized("Home.Empty"), "BackupActions"])
            precondition(text[5 ... 10] == ["out", home.localized("Home.Export"), home.localized("Home.ExportHint"),
                                            "in", home.localized("Home.Import"), home.localized("Home.ImportHint")])
            precondition(text.count == 12 && text[11].contains("7") && !text[11].contains("{total}") && text[11].contains("\n"))
            precondition(home.content.controls.count == 2 && home.events.isEmpty)
            home.content.controls[0]()
            precondition(home.events == ["export"])
            home.content.controls[1]()
            precondition(home.events == ["export", "picker"])
        }
        for count in [nil, 2] as [Int?] {
            let saved = NagramiXSettingsTransferController(context: 42, page: .home)
            saved.strings = labels
            saved.lastCopy = Copy(sectionCount: count)
            saved.store.lastImport = 5
            saved.busy = true
            saved.buildHome()
            let text = saved.content.items
            precondition(!text.contains("None") && !text.contains(saved.localized("Home.Empty")))
            precondition(text.contains("Created=date-10") && text.contains("Count=9") && text.contains("Size=bytes-800"))
            precondition(text.contains("Review.Sections=2/7") == (count != nil))
            precondition(text.last == "undo-5" && saved.content.controls.isEmpty)
        }
        let width = NagramiXTransferHome.minimumWidth(titleWidth: 75, fontSize: 17, accessibility: false)
        precondition(width <= 320 - 32 && width <= 390 - 32 && width > 260 - 32)
        precondition(NagramiXTransferHome.minimumWidth(titleWidth: 170, fontSize: 17, accessibility: false) > 390 - 32)
        precondition(NagramiXTransferHome.minimumWidth(titleWidth: 75, fontSize: 26, accessibility: false) > 390 - 32)
        precondition(NagramiXTransferHome.minimumWidth(titleWidth: 75, fontSize: 17, accessibility: true) > 1024)
    }
}

@main struct HomeTests {
    static func main() throws {
        let data = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))
        NagramiXSettingsTransferController.check(try JSONDecoder().decode([String: [String: String]].self, from: data))
        print("Transfer home: 71 languages, empty, saved, legacy copy, both entry points, busy, undo and adaptive widths passed")
    }
}
