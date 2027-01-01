// Foundation-only harness. The real coordinator, scoped settings, automatic
// scheduler and visible range closure are inserted by the validator.
typealias Coordinator = NagramiXTranscriptionCoordinator
extension Coordinator {
    func flush() { self.queue.sync {} }
    var waiting: Int { self.queue.sync { self.pending.count } }
}

enum UIApplication {
    static let didEnterBackgroundNotification = Notification.Name("background")
    static let didBecomeActiveNotification = Notification.Name("active")
}
public struct AccountContext {
    let account = (id: AccountId(), premium: false)
    struct AccountId { let int64: Int64 = 123 }
}
public enum EngineMessage { public typealias Id = Int }
typealias MessageId = Int
struct Message { let id: Int }
struct Presentation { var isPreview = false }
enum Entry { case MessageEntry(Message, Presentation, Int, Int, Int, Int) }
struct HistoryView { var filteredEntries: [Entry] }
final class History {
    let context = AccountContext()
    enum Subject { case chat, scheduledMessages }
    var subject: Subject = .chat
    var listedHistoryView: HistoryView?
    struct Range { let firstIndex: Int; let lastIndex: Int }
    struct List { var displayedItemRange = (visibleRange: Range(firstIndex: 0, lastIndex: 29) as Range?, loaded: true) }
    var listView = List()
    // VISIBLE RANGE
    func update() { self.nagramiXAutomaticTranscription.update() }
}

final class MetaDisposable {
    private var cleanup: (() -> Void)?
    func set(_ cleanup: @escaping () -> Void) { self.cleanup = cleanup }
    func dispose() { self.cleanup?(); self.cleanup = nil }
}
infix operator |>: AdditionPrecedence
func |> (value: Probe, transform: (Probe) -> Probe) -> Probe { transform(value) }
func deliverOnMainQueue(_ value: Probe) -> Probe { value }
struct Probe {
    let id: Int
    func start(next: @escaping (Coordinator.Outcome) -> Void) -> () -> Void {
        precondition(Fake.pending[id] == nil)
        Fake.requests.append(id)
        Fake.pending[id] = next
        precondition(Fake.pending.count <= 2)
        return { Fake.pending[id] = nil }
    }
}
enum NagramiXTranscriptionRuntime {
    static var scans = 0
    static var requests: [Int] = []
    static var pending: [Int: (Coordinator.Outcome) -> Void] = [:]
    static func transcribe(context: AccountContext, messageId: Int, automatic: Bool) -> Probe {
        precondition(automatic)
        return Probe(id: messageId)
    }
    static func file(_ message: Message) -> Int? { scans += 1; return message.id }
}
typealias Fake = NagramiXTranscriptionRuntime

@main struct Checks {
    static var capacityEvents = 0

    static func main() {
        let config = NagramiXTranscriptionSettings.current
        precondition(config.enabled && !config.automatic)
        let coordinator = Coordinator()
        var steps: [String] = []
        var finish: ((Coordinator.Outcome) -> Void)?
        var completed: [String: Coordinator.Outcome] = [:]
        func submit(_ key: String, _ automatic: Bool) -> NagramiXTranscriptionCancellation {
            let label = (automatic ? "auto" : "manual") + key
            return coordinator.request(key: key, configuration: config, automatic: automatic, work: { _, done in
                precondition(finish == nil, "two active decoders")
                steps.append(label)
                finish = done
            }, completion: { completed[label] = $0 })
        }
        func end(_ label: String) {
            coordinator.flush()
            precondition(steps.last == label)
            let done = finish!
            finish = nil
            done(.success(label))
            coordinator.flush()
        }
        let opened = NotificationCenter.default.addObserver(forName: Coordinator.capacityAvailable, object: nil, queue: .main) { _ in
            Checks.capacityEvents += 1
        }
        let first = submit("0", true)
        let active = submit("0", false)
        let autos = (1...8).map { submit(String($0), true) }
        coordinator.flush()
        precondition(coordinator.waiting == 7 && completed["auto8"] == .failure(.busy))
        _ = submit("7", false)
        _ = submit("X", false)
        _ = submit("Y", false)
        coordinator.flush()
        precondition(coordinator.waiting == 8 && completed["auto6"] == .failure(.busy))
        end("auto0")
        precondition(completed["manual0"] == .success("auto0"))
        end("manual7")
        let deadline = Date().addingTimeInterval(3)
        while capacityEvents == 0 && Date() < deadline {
            _ = RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.01))
        }
        precondition(capacityEvents == 1, "deferred jobs wake once the reserved slot is free")
        NotificationCenter.default.removeObserver(opened)
        precondition(completed["auto7"] == .success("manual7"))
        end("manualX")
        end("manualY")
        let withdrawn = submit("5", false)
        coordinator.flush()
        withdrawn.cancel()
        for id in 1...5 { end("auto" + String(id)) }
        precondition(completed["manual5"] == nil && steps.count == 9)
        first.cancel(); active.cancel(); autos.forEach { $0.cancel() }
        let cancelled = submit("slow", false)
        coordinator.flush()
        cancelled.cancel()
        _ = submit("next", false)
        coordinator.flush()
        precondition(steps.last == "manualslow" && coordinator.waiting == 1)
        end("manualslow")
        end("manualnext")
        precondition(completed["manualslow"] == nil)
        func fail(_ error: NagramiXTranscriptionFailure) {
            coordinator.flush()
            let done = finish!
            finish = nil
            done(.failure(error))
            coordinator.flush()
        }
        // A missing file is local state, not a provider backoff.
        _ = submit("local", true)
        fail(.unavailableMedia)
        _ = submit("local", true)
        end("autolocal")
        for error in [NagramiXTranscriptionFailure.unavailableMedia, .permission] {
            _ = submit("joined", true)
            _ = submit("joined", false)
            fail(error)
            end("manualjoined")
            precondition(completed["autojoined"] == .success("manualjoined"))
            precondition(completed["manualjoined"] == .success("manualjoined"))
        }
        _ = submit("offline", true)
        fail(.network)
        _ = submit("offline", true)
        coordinator.flush()
        precondition(completed["autooffline"] == .failure(.busy) && finish == nil)
        self.scrollChecks()
        print("Single decoder, bounded queue, promotion, cancellation, visible retry and account-aware scrolling passed")
    }

    static func scrollChecks() {
        let chat = History()
        chat.listedHistoryView = HistoryView(filteredEntries: (1...30).map { .MessageEntry(Message(id: $0), Presentation(), 0, 0, 0, 0) })
        for _ in 0..<100 { chat.update() }
        precondition(Fake.scans == 0 && Fake.pending.isEmpty)
        NagramiXTranscriptionSettings.update { $0.automatic = true }
        precondition(Fake.requests == [1, 2] && Fake.scans == 24)
        Fake.pending[1]?(.failure(.busy))
        Fake.pending[2]?(.failure(.unavailableMedia))
        precondition(Fake.requests == [1, 2, 3, 4])
        while let complete = Fake.pending.values.first { complete(.success("done")) }
        precondition(Fake.requests == Array(1...24))
        NotificationCenter.default.post(name: Coordinator.capacityAvailable, object: nil)
        precondition(Array(Fake.pending.keys) == [1])
        Fake.pending[1]?(.success("retried"))
        chat.update()
        precondition(Array(Fake.pending.keys) == [2])
        NagramiXTranscriptionSettings.registerAccountDefault(accountId: 123, isPremium: true)
        precondition(Fake.pending.isEmpty)
        let before = Fake.scans
        chat.update()
        NagramiXTranscriptionSettings.registerAccountDefault(accountId: 987, isPremium: true)
        precondition(Fake.scans == before)
        NagramiXTranscriptionSettings.registerAccountDefault(accountId: 123, isPremium: false)
        precondition(Set(Fake.pending.keys) == [1, 2])
        Fake.pending[1]?(.failure(.cancelled))
        Fake.pending[2]?(.failure(.cancelled))
        precondition(Fake.pending.isEmpty)
        chat.update()
        precondition(Set(Fake.pending.keys) == [3, 4])
        NotificationCenter.default.post(name: UIApplication.didEnterBackgroundNotification, object: nil)
        precondition(Fake.pending.isEmpty)
        chat.listView.displayedItemRange.visibleRange = History.Range(firstIndex: 0, lastIndex: 1)
        NotificationCenter.default.post(name: UIApplication.didBecomeActiveNotification, object: nil)
        precondition(Set(Fake.pending.keys) == [29, 30])
        chat.subject = .scheduledMessages
        chat.update()
        precondition(Fake.pending.isEmpty)
        NagramiXTranscriptionSettings.update { $0.automatic = false }
    }
}
