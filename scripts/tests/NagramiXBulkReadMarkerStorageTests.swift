@main struct BulkReadMarkerStorageTests {
    struct LegacyMarker: Codable { let maxId: Int32 }
    struct StoredMarker: Codable {
        let maxId: Int32
        let previousRead: Int32?
        let acknowledgedThrough: Int32?
        let generation: String?
    }

    static func main() {
        let account = Account()
        let db = account.postbox.storage
        let peer = PeerId(namespace: Namespaces.Peer.CloudChannel, value: 17)
        db.peers[peer] = TelegramChannel(id: peer, flags: [])
        let key = nagramiXGhostReadKey(peer, threadId: nil)
        // Old installations could have only a read boundary and no batch identifier.
        db.setPreferencesEntry(key: key, value: PreferencesEntry(LegacyMarker(maxId: 12)))
        let old = db.getPreferencesEntry(key: key)!.get(NagramiXGhostReadMarker.self)!
        precondition(old.maxId == 12 && old.previousRead == nil && old.acknowledgedThrough == nil)
        precondition(old.generation == nil)

        func capture() -> BulkReadTarget {
            let targets = captureBulkRead(transaction: db, server: true)
            precondition(targets.count == 1)
            return targets[0]
        }
        let targets = captureBulkRead(transaction: db, server: false)
        precondition(targets.isEmpty && db.getPreferencesEntry(key: key)!.get(StoredMarker.self)!.generation == nil)
        let first = capture()
        let generation = first.generation!
        precondition(bulkTargetIsPending(transaction: db, target: first))
        precondition(capture().generation == generation)
        let persisted = db.getPreferencesEntry(key: key)!
        let stored = PreferencesEntry(data: persisted.data).get(StoredMarker.self)!
        precondition(stored.maxId == 12 && stored.generation == generation.uuidString)

        // Partial receipts persist their original generation. An older batch cannot
        // acknowledge a new interval even when the new boundary has the same value.
        nagramiXAcknowledgePrivateRead(transaction: db, peerId: peer, maxId: 8)
        let partial = db.getPreferencesEntry(key: key)!.get(StoredMarker.self)!
        precondition(partial.generation == generation.uuidString && partial.acknowledgedThrough == 8)
        precondition(bulkTargetIsPending(transaction: db, target: first))
        nagramiXAcknowledgePrivateRead(transaction: db, peerId: peer, maxId: 12)
        precondition(db.getPreferencesEntry(key: key) == nil)
        db.setPreferencesEntry(key: key, value: PreferencesEntry(LegacyMarker(maxId: 12)))
        let second = capture()
        precondition(second.generation != generation && !bulkTargetIsPending(transaction: db, target: first))
        precondition(bulkTargetIsPending(transaction: db, target: second))

        // Retain a valid serialized UUID regardless of case. Reissue an invalid
        // identifier only when a new server batch captures the interval.
        for value in [generation.uuidString.lowercased(), "invalid"] {
            db.setPreferencesEntry(key: key, value: PreferencesEntry(StoredMarker(
                maxId: 25, previousRead: 4, acknowledgedThrough: 7, generation: value
            )))
            let captured = capture()
            precondition(captured.generation != nil && (captured.generation == generation) == (value != "invalid"))
            let latest = db.getPreferencesEntry(key: key)!.get(StoredMarker.self)!
            precondition(latest.previousRead == 4 && latest.acknowledgedThrough == 7)
            precondition(bulkTargetIsPending(transaction: db, target: captured))
        }
        func result(_ signal: Signal<NagramiXBulkReadBatch?, NoError>) -> NagramiXBulkReadBatch? {
            var values: [NagramiXBulkReadBatch?] = []
            signal.start(next: { values.append($0) })
            precondition(values.count == 1)
            return values[0]
        }
        account.network.offline = true
        let batch = result(nagramiXBulkReadMessages(account: account, onServer: true))!
        precondition(account.network.requests.isEmpty)
        account.network.offline = false
        account.network.reject = true
        let retry = result(batch.send())!
        precondition(db.getPreferencesEntry(key: key) != nil)
        account.network.reject = false
        precondition(result(retry.send()) == nil && account.network.requests.last?.1 == 25)
        precondition(db.getPreferencesEntry(key: key) == nil)
        print("PASS Postbox bulk read capture, binary round trip, legacy markers, stale and offline retries")
    }
}
