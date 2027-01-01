// Record, state, ordering and JSON implementation come from Telegram and its archive.
@main private struct ArchiveProbe {
    static var visited = 0

    static func main() throws {
        typealias State = NagramiXMessageArchiveState
        let all = NagramiXMessageArchiveSettings(showDeletedMessages: true, saveTemporaryMessages: true, replayViewOnce: true, messageEditHistory: false)
        let temporary = NagramiXMessageArchiveSettings(showDeletedMessages: false, saveTemporaryMessages: true, replayViewOnce: true, messageEditHistory: false)
        let deleted = NagramiXMessageArchiveSettings(showDeletedMessages: true, saveTemporaryMessages: false, replayViewOnce: false, messageEditHistory: false)
        func record(_ peer: Int64, _ id: Int32, _ topic: Int64) -> NagramiXArchivedRecord {
            return NagramiXArchivedRecord(peerId: peer, namespace: 0, id: id, authorId: nil,
                timestamp: id / 3, threadId: topic, groupingKey: nil, incoming: true, peerData: [:],
                content: NagramiXArchivedContent(text: "", entities: [], media: []), revisions: [], deletedAt: 1000)
        }
        func key(_ value: NagramiXArchivedRecord) -> String { NagramiXMessageArchive.key(value.messageId) }
        func index(_ value: NagramiXArchivedRecord) -> MessageIndex {
            return MessageIndex(id: value.messageId, timestamp: value.timestamp)
        }
        func ids(_ state: State, _ topic: Int64?, settings: NagramiXMessageArchiveSettings = all,
                 limit: Int = .max, lower: MessageIndex? = nil, upper: MessageIndex? = nil) -> [Int32] {
            return state.history(peer: 10, threadId: topic, minIndex: lower, maxIndex: upper,
                                 limit: limit, settings: settings).map { $0.id }
        }

        var saved = State()
        for peer in Int64(1)...100 {
            for id in Int32(1)...200 {
                let item = record(peer, id, Int64(id % 4))
                saved.store(item, key: key(item))
            }
        }
        saved.commitHistory(after: State())
        precondition(saved.records.count == 20_000)
        visited = 0
        let first = index(record(10, 104, 0))
        let last = index(record(10, 120, 0))
        precondition(ids(saved, 0, lower: first, upper: last) == [104, 108, 112, 116, 120])
        precondition(visited == 5)
        precondition(ids(saved, nil, limit: 3) == [198, 199, 200])
        precondition(ids(saved, 0, lower: last, upper: first).isEmpty)
        precondition(ids(saved, 0, limit: 0) == [200])
        precondition(ids(saved, 0, settings: temporary).isEmpty)
        let moved = record(10, 200, 1)
        let removed = record(10, 196, 0)
        var hidden = record(10, 192, 0)
        hidden.historyVisibility = .hiddenByUser
        var expired = record(10, 188, 0)
        expired.temporary = true
        expired.deletedAt = nil
        expired.mediaExpiredAt = 999
        var pending = saved
        for item in [moved, hidden, expired] { pending.store(item, key: key(item)) }
        pending.store(nil, key: key(removed))
        precondition(ids(saved, 0, limit: 4) == [188, 192, 196, 200])
        pending.commitHistory(after: saved)
        precondition(ids(pending, 0, limit: 2) == [184, 188])
        precondition(ids(pending, 0, settings: temporary) == [188])
        precondition(ids(pending, 0, settings: deleted, limit: 1) == [184])
        precondition(ids(pending, 1, limit: 2) == [197, 200])
        precondition(pending.revision(for: 10, threadId: 0) != saved.revision(for: 10, threadId: 0))
        precondition(pending.revision(for: 10, threadId: 1) != saved.revision(for: 10, threadId: 1))
        precondition(pending.revision(for: 10, threadId: 2) == saved.revision(for: 10, threadId: 2))
        precondition(pending.revision(for: 20, threadId: nil) == saved.revision(for: 20, threadId: nil))
        precondition(pending.revision(forKey: key(expired)) != saved.revision(forKey: key(expired)))
        let untouched = key(record(10, 184, 0))
        precondition(pending.revision(forKey: untouched) == saved.revision(forKey: untouched))

        var history = State()
        history.store(moved, key: key(moved))
        history.commitHistory(after: State())
        let bytes = try JSONEncoder().encode(history)
        let json = try JSONSerialization.jsonObject(with: bytes) as! [String: Any]
        precondition(Set(json.keys) == ["records", "legacyTemporaryImported"])
        var reloaded = try JSONDecoder().decode(State.self, from: bytes)
        reloaded.rebuildHistory(after: State())
        precondition(history == reloaded && ids(reloaded, nil) == [200])
        var suspended = reloaded
        suspended.suspendHistory(peerId: PeerId(10), topCloudId: 200, clearedAt: 1234)
        suspended.commitHistory(after: reloaded)
        precondition(ids(suspended, nil).isEmpty)
        var resumed = suspended
        precondition(resumed.resumeHistory(id: record(10, 201, 1).messageId, timestamp: 1235))
        resumed.commitHistory(after: suspended)
        precondition(ids(resumed, nil) == [200])
        var cleared = State()
        cleared.commitHistory(after: resumed)
        precondition(ids(cleared, nil).isEmpty)
        print("Archive index: 20,000 rows, 5 visits for 5 matches, bounds, moves, expiry, purge, visibility and JSON passed")
    }
}
