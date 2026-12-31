// Replace the transport and media cache with deterministic callbacks. Inject
// the production per-account paths, share flow and on-disk journal below.
enum EnginePeer {
    struct Id: Hashable {
        let n: Int64
        init(_ value: Int64) { n = value }
        func toInt64() -> Int64 { n }
    }
}
struct MessageID { let namespace: Int32 = 0; let id: Int32; let peerId: EnginePeer.Id }
enum Subject { case standalone(media: Any) }
enum ShareControllerSubject { case media(Subject, String?) }
enum EngineMediaResource {
    struct Id {
        let value: Int
        init(_ value: Int) { self.value = value }
    }
}
class Resource { let id: Int; init(_ id: Int) { self.id = id } }
class LocalFileMediaResource: Resource {}
struct TelegramMediaFile {
    let resource: Resource = LocalFileMediaResource(111)
    let previewRepresentations: [Thumbnail] = [Thumbnail()]
    struct Thumbnail { let resource: Resource = LocalFileMediaResource(222) }
}
struct ShareControllerParams {
    let subject: ShareControllerSubject
    let externalShare: Bool
    let dismissed: (Bool) -> Void
    let enqueued: ([EnginePeer.Id], [Int64]) -> Void
}
enum Level { case root }
class AccountContext {
    let basePath: String
    init(_ url: URL) { self.basePath = url.path }
    var sharedContext: AccountContext { self }
    var mainWindow: AccountContext? { self }
    var account: AccountContext { self }
    var resources: AccountContext { self }
    var engine: AccountContext { self }
    var messages: AccountContext { self }
    var screen: ShareControllerParams!
    var deletedResources = [Int]()
    var delivered: [Int64: MessageID] = [:]
    func removeCachedResources(ids: [EngineMediaResource.Id]) -> AccountContext {
        self.deletedResources = ids.map(\.value)
        return self
    }
    func startStandalone() -> Int { 1 }
    func makeShareScreen(context: AccountContext, params: ShareControllerParams) -> ShareControllerParams { params }
    func present(_ params: ShareControllerParams, on: Level) { screen = params }
    func synchronouslyLookupCorrelationId(correlationId: Int64) -> MessageID? { delivered[correlationId] }
}
struct NXRecordingExport { static let queue = DispatchQueue(label: "test.export") }
enum NXScreenRecording {
    static func delete(_ item: NXRecordingJournal) -> Bool {
        do { try FileManager.default.removeItem(at: item.folder); return true }
        catch { return false }
    }
}
final class Presenter {
    var presentedViewController: RecordingResult?
    func present(_ result: RecordingResult, animated: Bool) {
        precondition(presentedViewController == nil)
        presentedViewController = result
    }
}
final class PresenterProbe {
    weak var value: Presenter?
}
final class RecordingResult {
    let take: NXRecordingJournal
    let transient = true
    init(_ take: NXRecordingJournal) { self.take = take }
    func dismiss(animated: Bool, completion: @escaping () -> Void) { completion() }
    func share(_ context: AccountContext, file: TelegramMediaFile, root: Presenter) {
        // SHARE_PRESENTATION
    }
}
@main struct NXRecordingLibrary {
    static var changedCount = 0
    static func changed() { changedCount += 1 }
    // SHARE_CALLBACKS
    static func wait(_ done: () -> Bool) {
        let deadline = Date().addingTimeInterval(3)
        while !done() && Date() < deadline { RunLoop.main.run(until: Date().addingTimeInterval(0.01)) }
        precondition(done())
    }
    static func main() throws {
        let location = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: location) }
        let context = AccountContext(location)
        let origin = EnginePeer.Id(10), a = EnginePeer.Id(20), b = EnginePeer.Id(30)
        let take = try NXRecordingJournal.begin(in: folder(context,origin))
        try Data([1]).write(to: take.movie)
        let subject = ShareControllerSubject.media(.standalone(media: TelegramMediaFile()), nil)
        let result = RecordingResult(take)
        let presenter = Presenter()
        result.share(context, file: TelegramMediaFile(), root: presenter)
        precondition(presenter.presentedViewController == nil)
        context.screen.dismissed(false)
        wait { presenter.presentedViewController === result }
        var closed: Presenter? = Presenter()
        let previous = PresenterProbe()
        previous.value = closed
        result.share(context, file: TelegramMediaFile(), root: closed!)
        closed = nil
        precondition(previous.value == nil)
        context.screen.dismissed(false)
        precondition(FileManager.default.fileExists(atPath: take.movie.path))
        var cancelled = false
        send(context, subject: subject, remove: take, cancelled: { cancelled = true })
        context.screen.dismissed(false)
        wait { cancelled }
        precondition(context.deletedResources == [111,222])
        precondition(FileManager.default.fileExists(atPath: take.movie.path))
        send(context, subject: subject, remove: take)
        context.screen.dismissed(true)
        precondition(FileManager.default.fileExists(atPath: take.movie.path))
        context.delivered[7] = MessageID(id: 828, peerId: a)
        context.delivered[8] = MessageID(id: 300, peerId: origin)
        context.screen.enqueued([a,b], [7,8,9])
        wait { changedCount == 1 }
        precondition(FileManager.default.fileExists(atPath: take.movie.path))
        precondition(NXRecordingReceipt.list(in: folder(context,origin)).isEmpty)
        precondition(NXRecordingReceipt.list(in: folder(context,a)).count == 1)
        precondition(NXRecordingReceipt.list(in: folder(context,b)).isEmpty)
        context.delivered[9] = MessageID(id: 829, peerId: b)
        context.screen.enqueued([a,b], [7,9])
        wait { changedCount == 2 }
        precondition(NXRecordingReceipt.list(in: folder(context,a)).count == 1)
        precondition(NXRecordingReceipt.list(in: folder(context,b)).first?.id == 829)
        precondition(!FileManager.default.fileExists(atPath: take.folder.path))
        print("PASS: cancelled share, cache cleanup, enqueue vs delivery, unresolved ids, two recipients, idempotency")
    }
}
