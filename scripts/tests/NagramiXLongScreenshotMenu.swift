import Foundation

private struct TelegramMediaFile {
    let fileName: String?
    let mimeType: String
}
// INSERT_NAME_CHECK

#if canImport(UIKit) && os(iOS)
import UIKit
#else
private struct UIImage { let systemName: String }
private struct UIAction {
    struct Attributes: OptionSet {
        let rawValue: Int
        static let disabled = Attributes(rawValue: 1)
    }
    let title: String
    let attributes: Attributes
    let handler: (UIAction) -> Void
    init(title: String, image: UIImage?, attributes: Attributes = [], handler: @escaping (UIAction) -> Void) {
        precondition(image != nil)
        self.title = title
        self.attributes = attributes
        self.handler = handler
    }
    func tap() {
        if !self.attributes.contains(.disabled) { self.handler(self) }
    }
}
private struct UIMenu { let children: [UIAction] }
#endif

private func nxLongScreenshotMenuIcon() -> UIImage? { UIImage(systemName: "doc") }
private final class ScreenMenuProbe {
    private struct Strings {
        let Conversation_SaveToFiles = "files"
        let Conversation_ContextMenuShare = "share"
    }
    private var job: ScreenMenuProbe { self }
    private let strings = Strings()
    private var initialEnd: Int?
    private var screenPreview: UIImage?
    private var missingRows = [Int]()
    private var tabs: ScreenMenuProbe { self }
    private var selectedSegmentIndex = 0
    private var screenOnly: Bool { self.selectedSegmentIndex == 0 }
    private var exporting = false
    private var valid = true
    private var changes = 0
    private var saves = [PNGDestination]()
    private var warnings = [PNGDestination]()
    private func tabChanged() { self.changes += 1 }
    private func text(_ key: String) -> String { key }
    private func missing(in range: ClosedRange<Int>) -> [Int] { missingRows.filter(range.contains) }
    private func askAboutMissing(_ indices: [Int], screenDestination: PNGDestination) {
        precondition(indices == [2])
        self.warnings.append(screenDestination)
    }
    private func exportPNG(to destination: PNGDestination) { self.saves.append(destination) }
    // INSERT_MENU

#if !os(iOS)
    func check() {
        let pending = self.screenMenu().children
        precondition(pending.map(\.title) == ["SavePhoto", "files", "share", "Title"])
        pending.forEach { $0.tap() }
        precondition(changes == 1 && !screenOnly && saves.isEmpty)
        selectedSegmentIndex = 0
        initialEnd = 3
        let ready = self.screenMenu().children
        missingRows = [2, 4]
        ready[1].tap()
        precondition(warnings == [.files] && saves.isEmpty)
        missingRows = [4]
        ready[0].tap()
        ready[1].tap()
        screenPreview = UIImage(systemName: "photo")
        missingRows = [2]
        ready[2].tap()
        exporting = true
        ready.forEach { $0.tap() }
        exporting = false
        valid = false
        ready.forEach { $0.tap() }
        valid = true
        ready[3].tap()
        ready.forEach { $0.tap() }
        precondition(!screenOnly && changes == 2 && saves == [.photos, .files, .share] && warnings == [.files])
    }
#endif
}

#if !os(iOS)
@main private struct MenuTests {
    static func main() {
        let name = "NagramiX-" + UUID().uuidString + ".png"
        for mime in ["image/png", "application/octet-stream"] {
            precondition(TelegramMediaFile(fileName: name, mimeType: mime).nxIsLongShotPNG)
        }
        for other in [nil, "image.png", "NagramiX-Screen-" + UUID().uuidString + ".png",
                      "NagramiX-" + String(repeating: "x", count: 36) + ".png", name + ".jpg"] {
            precondition(!TelegramMediaFile(fileName: other, mimeType: "image/png").nxIsLongShotPNG)
        }
        precondition(!TelegramMediaFile(fileName: name, mimeType: "video/mp4").nxIsLongShotPNG)
        ScreenMenuProbe().check()
        print("Screen menu, fourth action, selection, stale taps, unavailable rows and PNG file names passed")
    }
}
#endif
