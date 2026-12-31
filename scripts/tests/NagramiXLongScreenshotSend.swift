import Foundation

// Compile the production background copy and all of its main-queue callbacks
// together. Parsing the presentation code alone misses capture diagnostics.
struct ShotFiles {}
struct LocalFileMediaResource {
    let fileId: Int64
    let size: Int64
    var id: Int64 { fileId }
}
enum EngineMediaResource { struct Id { let value: Int64; init(_ value: Int64) { self.value = value } } }
enum Namespaces { enum Media { static let LocalFile = 0 } }
enum EngineMedia { struct Id { let namespace: Int; let id: Int64 } }
enum Attribute { case FileName(fileName: String) }
struct TelegramMediaFile {
    init(fileId: EngineMedia.Id, partialReference: String?, resource: LocalFileMediaResource,
         previewRepresentations: [String], videoThumbnails: [String], immediateThumbnailData: Data?,
         mimeType: String, size: Int64, attributes: [Attribute], alternativeRepresentations: [String]) {
        precondition(mimeType == "image/png" && size == resource.size && fileId.id == resource.id)
    }
}
enum Reference { case standalone(media: TelegramMediaFile) }
enum Subject { case media(Reference, String?) }
struct ShareControllerParams {
    let subject: Subject
    let externalShare: Bool
    let dismissed: (Bool) -> Void
}
enum Level { case root }
final class Context {
    var sharedContext: Context { self }
    var mainWindow: Context? { self }
    var engine: Context { self }
    var resources: Context { self }
    var screen: ShareControllerParams?
    var removed = false
    var copySucceeds = true
    func copyResourceDataSynchronously(id: EngineMediaResource.Id, fromTempPath: String) -> Bool {
        copySucceeds && FileManager.default.fileExists(atPath: fromTempPath)
    }
    func removeCachedResources(ids: [EngineMediaResource.Id]) -> Context {
        precondition(ids.count == 1 && !removed)
        removed = true
        return self
    }
    func startStandalone() -> Int { 1 }
    func makeShareScreen(context: Context, params: ShareControllerParams) -> ShareControllerParams { params }
    func present(_ params: ShareControllerParams, on: Level) { screen = params }
}

@MainActor final class Presenter {
    var presentedViewController: Editor?
    func present(_ editor: Editor, animated: Bool) { presentedViewController = editor }
}

@MainActor final class Editor {
    var job: Editor { self }
    var chat: Editor? { self }
    let context = Context()
    weak var presentingViewController: Presenter?
    var valid = true
    var failed = false
    var busy = true
    func error() { failed = true }
    func exporting(_ value: Bool) { busy = value }
    func dismiss(animated: Bool, completion: @escaping () -> Void) { completion() }
    func send(_ url: URL) { self.sendDocument(url, lease: ShotFiles()) }
    // INSERT_SEND_DOCUMENT
}

@main @MainActor struct TestScreenshotSend {
    final class Marker { var done = false }
    enum Scenario: CaseIterable { case cancel, sent, closed, invalid, missing, copyFailure }
    static func main() throws {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".png")
        try Data([1]).write(to: url)
        defer { try? FileManager.default.removeItem(at: url) }
        for scenario in Scenario.allCases {
            let editor = Editor()
            var presenter: Presenter? = Presenter()
            editor.presentingViewController = presenter
            editor.context.copySucceeds = scenario != .copyFailure
            editor.send(scenario == .missing ? url.appendingPathExtension("missing") : url)
            let deadline = Date().addingTimeInterval(5)
            while editor.busy && Date() < deadline {
                RunLoop.main.run(until: Date().addingTimeInterval(0.01))
            }
            precondition(!editor.busy)
            if scenario == .missing || scenario == .copyFailure {
                precondition(editor.failed && editor.context.screen == nil)
                continue
            }
            guard let screen = editor.context.screen else { fatalError("Missing recipient picker") }
            precondition(!editor.failed && !screen.externalShare)
            if scenario == .closed {
                presenter = nil
                precondition(editor.presentingViewController == nil)
            }
            if scenario == .invalid { editor.valid = false }
            screen.dismissed(scenario == .sent)
            editor.context.screen = nil
            let marker = Marker()
            DispatchQueue.main.async { marker.done = true }
            while !marker.done {
                precondition(Date() < deadline)
                RunLoop.main.run(until: Date().addingTimeInterval(0.01))
            }
            precondition((presenter?.presentedViewController === editor) == (scenario == .cancel))
            precondition(editor.context.removed == (scenario != .sent))
        }
        print("PASS screenshot send: copy, failure, missing file, cancel, sent, released presenter and invalidated job")
    }
}
