// Foundation-only executable fixture. Reopen using nothing except the URL of the
// account/chat directory. Deliberately give the final segment an invalid tail.
@main struct NXRecordingRecoveryTests {
    static func main() throws {
        for first in [NXRecordingJournal.Reason.call, .interrupted, .stopped] {
            for beforeStart in [false, true] {
                var gate = NXRecordingGate()
                precondition(!gate.finish())
                if !beforeStart { precondition(gate.didStart()) }
                precondition(gate.stop(first))
                if beforeStart { precondition(!gate.didStart()) }
                precondition(!gate.stop(.call))
                precondition(!gate.stop(.interrupted))
                precondition(!gate.stop(.stopped))
                precondition(gate.reason == (first == .stopped ? .stopped : .call))
                precondition(gate.finish())
                precondition(!gate.finish() && !gate.stop(.call))
            }
        }
        let manager = FileManager.default
        let parent = manager.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? manager.removeItem(at: parent) }
        let root = parent.appendingPathComponent("account-1/chat-1")
        let bytes = Data("video".utf8)
        let damaged = Data("incomplete".utf8)
        let recording = try NXRecordingJournal.begin(in: root)
        precondition(recording.reason == .running && !recording.wasShown)
        try bytes.write(to: recording.part(10))
        try bytes.write(to: recording.part(2))
        try damaged.write(to: recording.part(11))
        try recording.mark(.call)
        let unrelated = try NXRecordingJournal.list(in: parent.appendingPathComponent("account-2/chat-1"))
        let otherChat = try NXRecordingJournal.list(in: parent.appendingPathComponent("account-1/chat-2"))
        precondition(unrelated.isEmpty && otherChat.isEmpty)
        let records = try NXRecordingJournal.list(in: root)
        precondition(records.count == 1)
        let reopened = records[0]
        precondition(reopened.reason == .call && !reopened.wasShown)
        let files = try reopened.parts()
        precondition(files == [2, 10, 11].map(reopened.part))
        func verify(_ file: URL) -> Bool { (try? Data(contentsOf: file)) == bytes }
        try damaged.write(to: reopened.export)
        do {
            try reopened.publish(verified: verify, removeParts: true)
            preconditionFailure("An unreadable export was published")
        } catch {}
        precondition(!manager.fileExists(atPath: reopened.movie.path))
        precondition(files.prefix(2).allSatisfy(verify))
        try bytes.write(to: reopened.export, options: .atomic)
        try reopened.publish(verified: verify, removeParts: false)
        precondition(verify(reopened.movie) && files.prefix(2).allSatisfy(verify))
        reopened.markShown()
        let shown = try NXRecordingJournal.list(in: root)[0]
        precondition(shown.wasShown && shown.reason == .call && verify(shown.movie))
        let clean = try NXRecordingJournal.begin(in: root)
        try bytes.write(to: clean.part(0))
        try bytes.write(to: clean.export)
        try clean.publish(verified: verify, removeParts: true)
        let remaining = try clean.parts()
        precondition(verify(clean.movie) && remaining.isEmpty && verify(shown.movie))
        print("PASS: call before/after start, repeated callbacks, restart, account/chat isolation, failed export, single verified publish")
    }
}
