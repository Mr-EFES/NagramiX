@main
struct HiddenChatsTests {
    static func main() throws {
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: directory) }
        let first = NagramiXHiddenChatScope(accountId: 1, containerPath: directory.path)
        let second = NagramiXHiddenChatScope(accountId: 2, containerPath: directory.path)
        let code = "Северный ветер"
        let otherCode = "Лунная ночь"

        try require(first.read().isEmpty)
        try NagramiXHiddenChats.hide(100, code: code, in: first)
        try NagramiXHiddenChats.hide(200, code: otherCode, in: first)
        try NagramiXHiddenChats.hide(100, code: code, in: second)
        try require(first.read() == [100, 200])
        try require(second.read() == [100])
        try require(NagramiXHiddenChats.hiddenPeers(in: first) == [100, 200])
        try expect(.duplicateCode) { try NagramiXHiddenChats.hide(300, code: "  \(code)  ", in: first) }
        try expect(.invalidCode) { try NagramiXHiddenChats.hide(300, code: "abc", in: first) }
        try require(NagramiXHiddenChats.unlockFromSearch("Северный", in: first) == nil)
        try require(NagramiXHiddenChats.unlockFromSearch(code.lowercased(), in: first) == nil)
        try require(NagramiXHiddenChats.unlockFromSearch(otherCode, in: second) == nil)
        try require(NagramiXHiddenChats.normalizedCode("  Cafe\u{301}  ") == "Café")

        let open = try unwrap(NagramiXHiddenChats.unlockFromSearch(code, in: first))
        try require(open.peer == 100)
        try require(NagramiXHiddenChats.consumeTicket(open.ticket, for: 100, in: first))
        try require(!NagramiXHiddenChats.consumeTicket(open.ticket, for: 100, in: first))
        try require(NagramiXHiddenChats.isHidden(100, in: first))
        let openAgain = try unwrap(NagramiXHiddenChats.unlockFromSearch(code, in: first))
        try require(openAgain.peer == 100)
        try require(NagramiXHiddenChats.consumeTicket(openAgain.ticket, for: 100, in: first))

        let other = try unwrap(NagramiXHiddenChats.unlockFromSearch(otherCode, in: first))
        try require(other.peer == 200)
        try require(!NagramiXHiddenChats.consumeTicket(other.ticket, for: 200, in: second))
        try require(!NagramiXHiddenChats.consumeTicket(other.ticket, for: 100, in: first))
        var tickets = NagramiXHiddenChatTickets()
        let wrongPeer = tickets.issue(in: first, peer: 200, now: 0)
        try require(!tickets.consume(wrongPeer, in: first, peer: 100, now: 1))
        let expired = tickets.issue(in: first, peer: 100, now: 0)
        try require(!tickets.consume(expired, in: first, peer: 100, now: 5))

        let pending = try unwrap(NagramiXHiddenChats.unlockFromSearch(code, in: first))
        try NagramiXHiddenChats.restoreToList(100, in: first)
        try require(!NagramiXHiddenChats.consumeTicket(pending.ticket, for: 100, in: first))
        try require(!NagramiXHiddenChats.isHidden(100, in: first))
        try require(NagramiXHiddenChats.unlockFromSearch(code, in: first) == nil)
        try require(first.read() == [200])
        try require(second.read() == [100])
        try require(NagramiXHiddenChats.unlockFromSearch(otherCode, in: first)?.peer == 200)
        try NagramiXHiddenChats.restoreToList(200, in: first)
        try require(first.read().isEmpty)
        print("Hidden chats passed: independent codes, exact lookup, single use, exit, restore, account isolation")
    }
}

private struct CheckFailure: Error {
    let line: UInt
}

private func require(_ value: @autoclosure () throws -> Bool, line: UInt = #line) throws {
    guard try value() else { throw CheckFailure(line: line) }
}

private func unwrap<T>(_ value: T?, line: UInt = #line) throws -> T {
    guard let value else { throw CheckFailure(line: line) }
    return value
}

private func expect(_ error: NagramiXHiddenChats.Failure, line: UInt = #line, _ body: () throws -> Void) throws {
    do {
        try body()
    } catch let failure as NagramiXHiddenChats.Failure where failure == error {
        return
    }
    throw CheckFailure(line: line)
}
