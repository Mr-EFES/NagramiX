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
        precondition(reopened.isPartial && !clean.isPartial)
        let retry = try NXRecordingJournal.begin(in: root)
        let one = try retry.reserve(0)
        let two = try retry.reserve(1)
        let three = try retry.reserve(2)
        try bytes.write(to: one)
        try bytes.write(to: two)
        let short = try retry.parts()
        precondition(!retry.contiguous(short))
        try bytes.write(to: three)
        precondition(!retry.contiguous([one, three]) && retry.contiguous([one, two, three]))
        let relative = URL(fileURLWithPath: one.lastPathComponent, relativeTo: retry.folder)
        precondition(retry.contiguous([relative, two, three]), "Relative segment URL in own take")
        let alias = parent.appendingPathComponent("alias", isDirectory: false)
        try manager.createSymbolicLink(at: alias, withDestinationURL: root)
        let aliasedFolder = alias.appendingPathComponent(retry.folder.lastPathComponent, isDirectory: true)
        let aliasParts = try NXRecordingJournal(folder: aliasedFolder).parts()
        precondition(retry.contiguous(aliasParts), "Directory alias for the same recording")
        precondition(!retry.contiguous([clean.part(0), two, three]), "Another take must be rejected")
        precondition(!retry.contiguous([one, one, three]), "Duplicate segment must be rejected")
        try bytes.write(to: retry.export)
        try retry.publish(verified: verify, removeParts: false)
        precondition(retry.isPartial && verify(retry.movie))
        try damaged.write(to: retry.export)
        do {
            try retry.publish(verified: verify, removeParts: true)
            preconditionFailure("Damaged retry replaced a readable movie")
        } catch {}
        precondition(retry.isPartial && verify(retry.movie) && verify(three))
        try bytes.write(to: retry.export)
        try retry.publish(verified: verify, removeParts: true)
        let leftover = try retry.parts()
        precondition(!retry.isPartial && verify(retry.movie) && leftover.isEmpty)
        print("PASS: missing middle/tail, partial recovery, failed retry, atomic full replacement")
        print("PASS: call before/after start, repeated callbacks, restart, account/chat isolation, failed export, single verified publish")
    }
}
