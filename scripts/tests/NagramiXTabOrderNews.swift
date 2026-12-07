public struct AppConfiguration {
    let data: [String: Any]?
}

public struct EnginePeer {
    public typealias Id = Int64
    let isPremium: Bool
}

public struct Account {
    let peerId: EnginePeer.Id = 1
}

public protocol TelegramEngineDataItem {
    associatedtype Result
}

public final class TelegramEngine {
    public final class EngineData {
        public enum Item {
            public enum Configuration {
                public struct App: TelegramEngineDataItem {
                    // APP_RESULT
                    public init() {}
                }
            }
            public enum Peer {
                public struct Peer: TelegramEngineDataItem {
                    // PEER_RESULT
                    // PEER_INIT
                }
            }
        }

        let state = ValuePromise(NewsInput(mode: "disabled", premium: false))

        // SUBSCRIBE_HEADER
        {
            return self.state.get()
            |> map { input in
                let config = AppConfiguration(data: input.mode.map { [newsFeedAppConfigurationKey: $0] })
                let peer = input.premium.map(EnginePeer.init(isPremium:))
                return (config as! T0.Result, peer as! T1.Result)
            }
        }
    }

    public let data = EngineData()
}

public protocol AccountContext: AnyObject {
    // ACCOUNT_CONTEXT
}

private final class TestAccountContext: AccountContext {
    let engine = TelegramEngine()
    let account = Account()
}

struct NewsInput: Equatable {
    let mode: String?
    let premium: Bool?
}

// The configured value exercises the production eligibility rule when the API is enabled.
public let newsFeedApiIsAvailable = true

private final class Observer {
    private let newsDisposable = MetaDisposable()
    private var newsAvailable = false
    private(set) var changes: [Bool] = []

    init(context: AccountContext) {
        // OBSERVER
    }

    private func updateControls() {
        self.changes.append(self.newsAvailable)
    }
}

@main
struct TabOrderNewsCheck {
    static func main() {
        let context = TestAccountContext()
        let observer = Observer(context: context)
        for input in [
            NewsInput(mode: "enabled", premium: false),
            NewsInput(mode: "enabled", premium: true),
            NewsInput(mode: "premium", premium: true),
            NewsInput(mode: "premium", premium: false),
            NewsInput(mode: "premium", premium: nil),
            NewsInput(mode: "premium", premium: true),
            NewsInput(mode: "disabled", premium: true),
            NewsInput(mode: "unknown", premium: true),
            NewsInput(mode: nil, premium: true),
            NewsInput(mode: "enabled", premium: nil),
        ] {
            context.engine.data.state.set(input)
        }
        precondition(observer.changes == [true, false, true, false, true])
        print("News preview observed app configuration, Premium changes and missing peer through the AccountContext API")
    }
}
