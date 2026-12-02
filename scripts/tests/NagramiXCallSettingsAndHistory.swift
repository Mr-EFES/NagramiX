private enum NoError: Error {}
private struct Signal<T, E> {
    let events: [T]
}
infix operator |>: AdditionPrecedence
private func |> <T,R>(value: T, f: (T) -> R) -> R { f(value) }
// MAP_SIGNATURE
    { signal in Signal(events: signal.events.map(f)) }
}
// FLATTEN_SIGNATURE
    { signal in Signal(events: signal.events.flatMap { f($0).events }) }
}

private enum CallListSettings { case defaultSettings, hidden }
private struct Entry {
    let value: CallListSettings
    func get(_ type: CallListSettings.Type) -> CallListSettings { value }
}
private struct View { let entries: [Int: Entry] }
private final class AccountManager {
    var subscriptions = 0
    func sharedData(keys: Set<Int>) -> Signal<View, NoError> {
        subscriptions += 1
        precondition(keys == [1])
        return Signal(events: [View(entries: [1: Entry(value: .hidden)]), View(entries: [:])])
    }
}
private func calls(_ transaction: Signal<Void, NoError>, _ accountManager: AccountManager) -> Signal<CallListSettings, NoError> {
    let callListSettingsKey = 1
    return transaction
    // OBSERVE_SETTINGS
}

private typealias EngineRawMessage = String
private enum ShareControllerSubject { case text(String) }
private final class AccountContext { let sharedContext = Share() }
private final class Share {
    var texts: [String] = []
    // SHARE_SIGNATURE
        precondition(!shareAsLink)
        switch subject { case let .text(text): texts.append(text) }
    }
}
private struct Revision { let text: String }
private final class Screen {
    let context = AccountContext()
    var canExport = true
    func external(_ revision: Revision) -> () -> Void {
        // SHARE_ACTION
    }
}
private struct Panel {
    // BROADCAST_PROPERTY
}
@main private enum Checks {
    static func main() {
        let manager = AccountManager()
        precondition(calls(Signal(events: []), manager).events.isEmpty && manager.subscriptions == 0)
        precondition(calls(Signal(events: [()]), manager).events == [.hidden, .defaultSettings])
        precondition(manager.subscriptions == 1)
        let screen = Screen()
        let share = screen.external(Revision(text: "selected revision"))
        share()
        screen.canExport = false
        share()
        precondition(screen.context.sharedContext.texts == ["selected revision"])
        var sent: [EngineRawMessage] = []
        let panel = Panel(copyMessagesWithoutSource: { sent = $0 })
        let broadcast: (([EngineRawMessage]) -> Void)? = panel.copyMessagesWithoutSource
        broadcast?(["selected revision"])
        precondition(sent == ["selected revision"])
        print("Verified Calls observation after migration and edit-history share and broadcast signatures")
    }
}
