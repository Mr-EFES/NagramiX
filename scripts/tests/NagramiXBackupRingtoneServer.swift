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
    let fileReference: Data? = Data([1])

    init(_ fileId: Int64) { self.fileId = fileId }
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
        subscriber.putNext(.answered)
        _ = requestNotificationSoundList(network: network, hash: 0).start(next: { network.cachedList = $0 })
        subscriber.putCompletion()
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

@main
struct NagramiXBackupRingtoneServerTests {
    static func main() {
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
        print("PASS: ringtone transfer waits for refresh completion and serves a cached list without refreshing")
    }
}
