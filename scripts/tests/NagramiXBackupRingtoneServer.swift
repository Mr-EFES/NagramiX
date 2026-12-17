import Foundation

// Network and Postbox are the boundary of this Linux fixture. The cleanup
// pipeline and Signal operators are extracted from the applied sources.
private enum Api {
    enum Bool { case boolTrue, boolFalse }

    enum InputDocument {
        case inputDocument(Contents)
        struct Contents {
            let id: Int64
            let accessHash: Int64
            let fileReference: Buffer
        }
    }

    enum functions {
        enum account {
            static func saveRingtone(id: InputDocument, unsave: Bool) -> Int64 {
                precondition(unsave == .boolTrue)
                switch id {
                case let .inputDocument(contents): return contents.id
                }
            }
        }
    }
}

private struct Buffer {
    init(data: Data?) {}
}

private struct MTRpcError: Error {}

private final class CloudDocumentMediaResource {
    let fileId: Int64
    let accessHash: Int64 = 10
    let fileReference: Data?

    init(_ fileId: Int64, fileReference: Data? = Data([1])) {
        self.fileId = fileId
        self.fileReference = fileReference
    }
}

private struct NotificationSoundList {
    struct Sound {
        struct File {
            struct Id { let id: Int64 }
            let fileId: Id
            let resource: Any
        }
        let file: File
    }
    let sounds: [Sound]
}

private final class Network {
    var ids: Set<Int64>
    var attempts: [Int64] = []
    var listed = false
    var failures: Set<Int64> = []
    var refreshes = 0
    var cachedList: NotificationSoundList?

    init(_ ids: Set<Int64>) { self.ids = ids }

    func request(_ id: Int64) -> Signal<Void, MTRpcError> {
        Signal { subscriber in
            self.attempts.append(id)
            if self.failures.contains(id) {
                subscriber.putError(MTRpcError())
            } else {
                self.ids.remove(id)
                subscriber.putNext(())
                subscriber.putCompletion()
            }
            return EmptyDisposable
        }
    }
}

private final class Postbox {
    var journal: NagramiXBackupRingtoneJournal
    let process: UUID
    init(_ journal: NagramiXBackupRingtoneJournal, process: UUID) {
        self.journal = journal
        self.process = process
    }
}

private func requestNotificationSoundList(network: Network, hash: Int64) -> Signal<NotificationSoundList?, NoError> {
    precondition(hash == 0)
    guard network.listed else { return .single(nil) }
    return .single(NotificationSoundList(sounds: network.ids.sorted().map {
        .init(file: .init(fileId: .init(id: $0), resource: CloudDocumentMediaResource($0)))
    }))
}

private func nagramiXAcknowledgeRingtoneUndo(postbox: Postbox, files: Set<Int64>) -> Signal<Never, NoError> {
    Signal { subscriber in
        postbox.journal.acknowledge(files, process: postbox.process)
        subscriber.putCompletion()
        return EmptyDisposable
    }
}

// RINGTONE_SERVER_UNDO

private enum RefreshOutcome {
    case answered
}

private func synchronizeNotificationSoundListOnce(postbox: Postbox, network: Network, sendsHash: Bool) -> Signal<RefreshOutcome, NoError> {
    precondition(!sendsHash)
    return Signal { subscriber in
        network.refreshes += 1
        _ = requestNotificationSoundList(network: network, hash: 0).start(next: { network.cachedList = $0 })
        subscriber.putNext(.answered)
        // The real refresh stores the list and emits an outcome before it waits
        // for its best-effort prefetch. A blocked download can leave it open.
        if !network.listed { subscriber.putCompletion() }
        return EmptyDisposable
    }
}

private struct RingtonePeerEngine {
    let account: (postbox: Postbox, network: Network)

    func notificationSoundList() -> Signal<NotificationSoundList?, NoError> {
        return Signal { subscriber in
            subscriber.putNext(account.network.cachedList)
            subscriber.putCompletion()
            return EmptyDisposable
        }
    }

    // RINGTONE_TRANSFER_LIST
}

private struct WallpaperDataResource { let slug: String }

private enum MediaResourceReference {
    enum Wallpaper { case slug(String) }
    case wallpaper(wallpaper: Wallpaper?, resource: Any)
    case soundList(resource: Any)

    var resource: Any {
        switch self {
        case let .wallpaper(_, resource), let .soundList(resource): return resource
        }
    }
}

private struct EngineMediaResource {
    let key: String
    init(_ resource: Any) {
        if let source = resource as? WallpaperDataResource {
            self.key = source.slug
        } else {
            self.key = String((resource as! CloudDocumentMediaResource).fileId)
        }
    }
}

private final class ResourceBox {
    struct Entry {
        let bytes: Data?
        var isComplete: Bool { return bytes != nil }
        func read() -> Data? { return bytes }
    }

    enum RequestContext { case other, file }
    enum FetchError { case unavailable }

    var files: [String: Data] = [:]
    var serverFiles: [String: Data] = [:]
    var fetched: [String] = []

    func data(resource: EngineMediaResource, attemptSynchronously: Bool) -> Signal<Entry, NoError> {
        precondition(attemptSynchronously)
        return .single(Entry(bytes: files[resource.key]))
    }

    func fetch(reference: MediaResourceReference, userLocation: RequestContext, userContentType: RequestContext,
               reportResultStatus: Bool) -> Signal<Bool, FetchError> {
        precondition(reportResultStatus)
        let key = EngineMediaResource(reference.resource).key
        return Signal { subscriber in
            self.fetched.append(key)
            if let bytes = self.serverFiles[key] {
                self.files[key] = bytes
                subscriber.putNext(true)
                subscriber.putCompletion()
            } else {
                subscriber.putError(.unavailable)
            }
            return EmptyDisposable
        }
    }
}

private struct TransferResourceProbe {
    struct MediaAccess { let resources: ResourceBox }
    struct SharedContext { let accountManager: MediaAccess }
    let context: (sharedContext: SharedContext, engine: MediaAccess)

    static func first<T>(_ source: Signal<T, NoError>) async throws -> T {
        var value: T?
        let disposable = (source |> take(1)).start(next: { value = $0 })
        disposable.dispose()
        guard let value else { throw NagramiXTransferError.missingMedia }
        return value
    }

    // TRANSFER_RESOURCE

    static func validate() async throws {
        let shared = ResourceBox()
        let account = ResourceBox()
        let probe = Self(context: (SharedContext(accountManager: MediaAccess(resources: shared)), MediaAccess(resources: account)))
        let pattern = Data([1, 2, 3])
        let sound = Data([4, 5, 6])
        let builtin = MediaResourceReference.wallpaper(wallpaper: .slug("pattern"), resource: CloudDocumentMediaResource(10, fileReference: Data()))
        let remoteSound = MediaResourceReference.soundList(resource: CloudDocumentMediaResource(20))
        let savedPattern = MediaResourceReference.wallpaper(wallpaper: .slug("saved"), resource: CloudDocumentMediaResource(30))
        shared.files["10"] = pattern
        let cached = try await probe.resource(builtin)
        precondition(cached == pattern && account.fetched.isEmpty)

        shared.files.removeAll()
        account.serverFiles = ["pattern": pattern, "20": sound, "30": pattern]
        let downloadedPattern = try await probe.resource(builtin)
        let downloadedSound = try await probe.resource(remoteSound)
        let downloadedSavedPattern = try await probe.resource(savedPattern)
        precondition(downloadedPattern == pattern && downloadedSound == sound && downloadedSavedPattern == pattern)
        precondition(account.fetched == ["pattern", "20", "30"])

        do {
            _ = try await probe.resource(.soundList(resource: CloudDocumentMediaResource(40)))
            preconditionFailure("An unavailable file must fail without an empty archive entry")
        } catch NagramiXTransferError.missingMedia {
            precondition(account.fetched.last == "40")
        }
        print("PASS: cached assets, stock pattern resolution by slug, cloud sound bytes and failed downloads")
    }
}

// TRANSFER_DOWNLOAD_REFERENCE

@main
struct NagramiXBackupRingtoneServerTests {
    static func main() async throws {
        let process = UUID(), batch = UUID()
        var journal = NagramiXBackupRingtoneJournal()
        journal.begin(batch, process: process)
        journal.record(100, batch: batch, existed: true)
        journal.record(101, batch: batch, existed: false)
        journal.record(102, batch: batch, existed: false)
        journal.record(103, batch: batch, existed: false)
        journal.abort(batch)
        let postbox = Postbox(journal, process: process)
        let network = Network([100, 101, 102, 200])
        func undo() {
            var completed = false
            let _ = nagramiXUndoBackupRingtones(postbox: postbox, network: network,
                pending: postbox.journal.pending(process: process)).start(completed: { completed = true })
            precondition(completed)
        }

        undo()
        precondition(network.attempts.isEmpty)
        precondition(postbox.journal.pending(process: process) == [101, 102, 103])

        // One undo request fails. An already absent sound is acknowledged,
        // and the rest of the batch is still processed.
        network.listed = true
        network.failures = [101]
        undo()
        precondition(network.attempts == [101, 102])
        precondition(network.ids == [100, 101, 200])
        precondition(postbox.journal.pending(process: process) == [101])

        network.failures = []
        undo()
        precondition(network.attempts == [101, 102, 101])
        precondition(network.ids == [100, 200])
        precondition(postbox.journal.uncommittedFiles.isEmpty)
        print("PASS: confirmed remote deletions, unavailable server, a failed delete, and retry without touching existing sounds")

        let peers = RingtonePeerEngine(account: (postbox, network))
        func transferLists() -> [[Int64]?] {
            var lists: [[Int64]?] = []
            let _ = peers.nagramiXSettingsTransferRingtoneList().start(next: {
                lists.append($0?.sounds.map(\.file.fileId.id))
            })
            return lists
        }

        network.listed = false
        precondition(transferLists() == [nil] && network.refreshes == 1)
        network.listed = true
        precondition(transferLists() == [[100, 200]] && network.refreshes == 2)
        precondition(transferLists() == [[100, 200]] && network.refreshes == 2)
        network.cachedList = nil
        network.ids = []
        precondition(transferLists() == [[]] && network.refreshes == 3)
        print("PASS: ringtone transfer reads the published cache even while prefetch is blocked")
        try await TransferResourceProbe.validate()
    }
}
