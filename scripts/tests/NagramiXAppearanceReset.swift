// Host boundaries for UIKit-dependent leaves, storage and network. The reset
// functions, SwiftSignalKit operators, font reader and native defaults run unchanged.
struct PresentationStrings {
    let Common_Cancel = "Cancel", Notifications_Reset = "Reset"
    func nagramiXLocalized(_ key: String) -> String { key }
}
struct UIAlertAction {
    enum Style { case cancel, destructive }
    let title: String
    let style: Style
    let handler: ((UIAlertAction) -> Void)?
    init(title: String, style: Style, handler: ((UIAlertAction) -> Void)? = nil) {
        self.title = title
        self.style = style
        self.handler = handler
    }
}
final class UIAlertController {
    enum Style { case alert }
    var actions: [UIAlertAction] = []
    init(title: String, message: String, preferredStyle: Style) {
        precondition(title == "NagramiX.Appearance.Reset.Title" && message == "NagramiX.Appearance.Reset.Info")
    }
    func addAction(_ action: UIAlertAction) { actions.append(action) }
}
public enum PresentationThemeReference: Equatable { case builtin(Base), custom }
public enum Base { case dayClassic, night }
enum PresentationFontSize { case regular, large }
enum Trigger { case system, scheduled }
struct AutomaticThemeSwitchSetting: Equatable {
    var force: Bool
    var trigger: Trigger
    var theme: PresentationThemeReference
}
typealias PresentationThemeAccentColor = Int
typealias TelegramBaseTheme = Int
typealias TelegramWallpaper = Int
struct MediaAutoDownloadSettings {
    var energyUsageSettings = EnergyUsageSettings.powerSavingDefault
    let cellular = 21, wifi = 52, highQualityStories = true
}
struct ThemeSettings { let currentTheme: Int? }
enum ApplicationSpecificSharedDataKeys: Hashable {
    case presentationThemeSettings, automaticMediaDownloadSettings, stickerSettings, mediaDisplaySettings
    case themeSettings, wallapersState, unrelated, chatSettings
}
typealias SharedDataKeys = ApplicationSpecificSharedDataKeys
struct SharedPreferencesEntry {
    let value: Any
    init(_ value: Any) { self.value = value }
    func get<T>(_ type: T.Type) -> T? { value as? T }
}
enum TelegramAccountManagerTypes {}
final class AccountManagerModifier<T> {
    var values: [SharedDataKeys: SharedPreferencesEntry] = [:]
    func updateSharedData(_ key: SharedDataKeys, _ update: (SharedPreferencesEntry?) -> SharedPreferencesEntry?) {
        values[key] = update(values[key])
    }
    func transaction<R>(_ f: (AccountManagerModifier<T>) -> R) -> Signal<R, NoError> { .single(f(self)) }
}
struct WallpapersState {
    var wallpapers: [Int]
    static let `default` = WallpapersState(wallpapers: [])
    static func update(transaction: AccountManagerModifier<TelegramAccountManagerTypes>, _ f: (WallpapersState) -> WallpapersState) {
        transaction.updateSharedData(.wallapersState) { SharedPreferencesEntry(f($0?.get(Self.self) ?? .default)) }
    }
}
enum Failure { case refused }
enum Api {
    enum Bool { case boolTrue, boolFalse }
    enum PeerColor {
        struct Data { let flags: Int32, color: Int32?, backgroundEmojiId: Int64? }
        case peerColor(Data)
    }
    enum functions {
        enum account {
            static func resetWallPapers() -> Int { 1 }
            static func updateColor(flags: Int32, color: PeerColor) -> Int {
                guard case let .peerColor(data) = color else { fatalError() }
                precondition(data.backgroundEmojiId == nil)
                if flags == 6 {
                    precondition(data.flags == 0 && data.color == nil)
                    return 2
                }
                precondition(flags == 4 && data.flags == 1 && data.color == 6)
                return 3
            }
        }
    }
}
struct PeerId {
    var id: Self { self }
    func _internalGetInt64Value() -> Int64 { 13 }
}
struct PeerNameColor: Equatable { let rawValue: Int32 }
enum PeerColor: Equatable { case preset(PeerNameColor) }
final class TelegramUser {
    var nameColor: PeerColor?
    var backgroundEmojiId: Int64?
    var profileColor: PeerNameColor?
    var profileBackgroundEmojiId: Int64?
    func withUpdatedNameColor(_ value: PeerColor) -> TelegramUser { nameColor = value; return self }
    func withUpdatedBackgroundEmojiId(_ value: Int64?) -> TelegramUser { backgroundEmojiId = value; return self }
    func withUpdatedProfileColor(_ value: PeerNameColor?) -> TelegramUser { profileColor = value; return self }
    func withUpdatedProfileBackgroundEmojiId(_ value: Int64?) -> TelegramUser { profileBackgroundEmojiId = value; return self }
}
protocol NetworkRequestDependencyTag {
    func shouldDependOn(other: NetworkRequestDependencyTag) -> Bool
}
enum Namespaces { enum OrderedItemList { static let CloudWallpapers = 1 } }
enum Connection { case waitingForNetwork, online }
func applicationSpecificPreferencesKey(_ value: Int32) -> Int32 { value + 1000 }
struct PreferencesEntry {
    let data: Data
    init?<T: Encodable>(_ value: T?) {
        guard let value else { return nil }
        data = try! JSONEncoder().encode(value)
    }
    func get<T: Decodable>(_ type: T.Type) -> T? { try? JSONDecoder().decode(type, from: data) }
}
struct PreferencesView { var values: [Int32: PreferencesEntry] = [:] }
typealias Postbox = Account
typealias Network = Account
final class Account {
    let peerId = PeerId()
    var preferences = PreferencesView()
    var notify: ((PreferencesView) -> Void)?
    func getPreferencesEntry(key: Int32) -> PreferencesEntry? { preferences.values[key] }
    func setPreferencesEntry(key: Int32, value: PreferencesEntry?) {
        preferences.values[key] = value
        notify?(preferences)
    }
    func preferencesView(keys: [Int32]) -> Signal<PreferencesView, NoError> {
        Signal { [weak self] subscriber in
            self?.notify = { subscriber.putNext($0) }
            subscriber.putNext(self!.preferences)
            return ActionDisposable { [weak self] in self?.notify = nil }
        }
    }
    var network: Account { self }
    var postbox: Account { self }
    var peer = TelegramUser()
    var wallpaperOK = true, colorOK = true, hasPeer = true, emptyResponse = false
    var deferred = false
    var response: ((Api.Bool) -> Void)?
    var requests = 0, updates = 0, replies = 0, refreshes = 0, clears = 0
    var setNetwork: ((Connection) -> Void)?
    var networkState: Signal<Connection, NoError> {
        Signal { [weak self] subscriber in
            self?.setNetwork = { subscriber.putNext($0) }
            subscriber.putNext(.waitingForNetwork)
            return ActionDisposable { [weak self] in self?.setNetwork = nil }
        }
    }
    var pending: [String] {
        struct Snapshot: Decodable { let parts: [String] }
        return preferences.values[applicationSpecificPreferencesKey(0x4e474152)]?.get(Snapshot.self)?.parts ?? []
    }
    func getPeer(_ peerId: PeerId) -> Any? { hasPeer ? peer : nil }
    func transaction<T>(_ f: (Account) -> T) -> Signal<T, NoError> { .single(f(self)) }
    func replaceOrderedItemListItems(collectionId: Int, items: [Int]) {
        precondition(collectionId == Namespaces.OrderedItemList.CloudWallpapers && items.isEmpty)
        clears += 1
    }
    func request(_ id: Int, tag: NetworkRequestDependencyTag? = nil) -> Signal<Api.Bool, Failure> {
        switch id {
        case 1:
            requests += 1
            if emptyResponse { return .complete() }
            if deferred {
                return Signal { subscriber in
                    self.response = { subscriber.putNext($0) }
                    return EmptyDisposable
                }
            }
            return wallpaperOK ? .single(.boolTrue) : .fail(.refused)
        case 2:
            updates += 1
            return .single(colorOK ? .boolTrue : .boolFalse)
        case 3:
            replies += 1
            return .single(.boolTrue)
        default:
            fatalError()
        }
    }
}
func updatePeersCustom(transaction: Account, peers: [TelegramUser], update: (TelegramUser, TelegramUser) -> TelegramUser) {
    transaction.peer = update(transaction.peer, peers[0])
}
func _internal_telegramWallpapers(postbox: Account, network: Account, forceUpdate: Bool) -> Signal<[Int], NoError> {
    precondition(forceUpdate)
    postbox.refreshes += 1
    return .single([])
}
final class RetryTimer {
    static var last: RetryTimer?
    let timeout: Double
    var completion: (() -> Void)?
    init(timeout: Double, repeat: Bool, completion: @escaping () -> Void, queue: Queue) {
        self.timeout = timeout
        self.completion = completion
    }
    func invalidate() { completion = nil }
    func start() { Self.last = self }
    static func fire(_ expected: Double) {
        guard let timer = last, let action = timer.completion else { fatalError() }
        precondition(timer.timeout == expected)
        timer.invalidate()
        action()
    }
}
final class AccountContext {
    let account = Account()
    var sharedContext: AccountContext { self }
    let accountManager = AccountManagerModifier<TelegramAccountManagerTypes>()
}

let suite = UUID().uuidString
public let testDefaults = UserDefaults(suiteName: suite)!
let testFolder = FileManager.default.temporaryDirectory.appendingPathComponent(suite)

@main struct AppearanceTests {
    static func testSync() {
        typealias Sync = NagramiXAppearanceSync
        let a = Account(), b = Account()
        var reports = [[Sync.Part]]()
        var retry: (() -> Void)?
        var foreground: ((Bool) -> Void)?
        func attach(_ account: Account) -> Sync {
            let active = Signal<Bool, NoError> { subscriber in
                foreground = { subscriber.putNext($0) }
                subscriber.putNext(true)
                return EmptyDisposable
            }
            return Sync(account: account, foreground: active) { parts, action in
                reports.append(parts)
                retry = action
            }
        }
        a.peer.backgroundEmojiId = 42
        a.peer.profileColor = PeerNameColor(rawValue: 4)
        // No settings controller or active account required at enqueue time.
        let _ = Sync.enqueue(account: a).start()
        let other = attach(b)
        defer { withExtendedLifetime(other) {} }
        b.setNetwork?(.online)
        precondition(b.requests == 0 && b.pending.isEmpty && a.pending == ["nameColor", "profileColor", "wallpapers"])
        precondition(a.peer.backgroundEmojiId == nil && a.peer.profileColor == nil)
        let _ = Sync.enqueue(account: a).start()
        precondition(a.pending.count == 3 && a.requests == 0)
        a.colorOK = false
        var worker: Sync? = attach(a)
        a.setNetwork?(.online)
        precondition(a.requests == 1 && a.replies == 1 && a.updates == 1 && a.pending == ["profileColor"])
        precondition(a.peer.nameColor == .preset(PeerNameColor(rawValue: 6)) && a.peer.backgroundEmojiId == nil)
        withExtendedLifetime(worker) {}
        worker = nil
        precondition(a.setNetwork == nil && a.pending == ["profileColor"])
        worker = attach(a)
        defer { withExtendedLifetime(worker) {} }
        a.setNetwork?(.online)
        RetryTimer.fire(5)
        precondition(reports.isEmpty)
        RetryTimer.fire(20)
        precondition(reports == [[.profileColor]] && a.requests == 1 && a.replies == 1 && a.updates == 4)
        a.colorOK = true
        retry?()
        precondition(a.pending.isEmpty && a.peer.profileColor == nil && a.updates == 5)
        precondition(a.requests == 1 && a.replies == 1 && a.refreshes == 1)
        // A missing local user must not acknowledge the color operation.
        a.hasPeer = false
        let _ = Sync.enqueue(account: a).start()
        precondition(a.pending == ["nameColor", "profileColor"])
        a.hasPeer = true
        RetryTimer.fire(5)
        precondition(a.pending.isEmpty)
        // Lost responses and reconnects are silent. Late acknowledgements cannot
        // remove pending work for a more recent request.
        a.emptyResponse = true
        let _ = Sync.enqueue(account: a).start()
        RetryTimer.fire(5)
        RetryTimer.fire(20)
        precondition(a.pending == ["wallpapers"] && reports == [[.profileColor]])
        a.emptyResponse = false
        a.deferred = true
        RetryTimer.fire(60)
        let late = a.response!
        a.setNetwork?(.waitingForNetwork)
        a.setNetwork?(.online)
        late(.boolTrue)
        precondition(a.pending == ["wallpapers"])
        a.response?(.boolTrue)
        precondition(a.pending.isEmpty && a.refreshes == 3)
        a.deferred = false
        a.wallpaperOK = false
        foreground?(false)
        let _ = Sync.enqueue(account: a).start()
        NagramiXFontSettings.update { $0.fontId = "ios.georgia" }
        RetryTimer.fire(5)
        RetryTimer.fire(20)
        precondition(reports == [[.profileColor]] && NagramiXFontSettings.current.fontId == "ios.georgia")
        foreground?(true)
        foreground?(true)
        precondition(reports == [[.profileColor], [.wallpapers]])
        // Manual choices supersede queued resets per field, in one account only.
        a.setNetwork?(.waitingForNetwork)
        let _ = Sync.enqueue(account: a).start()
        a.peer.backgroundEmojiId = 28
        let _ = Sync.enqueue(account: a).start()
        precondition(a.pending == ["nameColor", "wallpapers"])
        Sync.supersede([.nameColor, .profileColor], account: a)
        precondition(a.pending == ["wallpapers"])
        Sync.supersede([.wallpapers], account: a)
        let oldCount = a.requests
        a.setNetwork?(.online)
        retry?()
        precondition(a.pending.isEmpty && a.requests == oldCount && b.requests == 0)
    }

    static func main() throws {
        var resets = 0
        let dialog = NagramiXAppearanceReset.confirmation(strings: PresentationStrings()) { resets += 1 }
        precondition(dialog.actions.map(\.style) == [.cancel, .destructive] && resets == 0)
        dialog.actions[0].handler?(dialog.actions[0])
        precondition(resets == 0)
        dialog.actions[1].handler?(dialog.actions[1])
        precondition(resets == 1)
        let defaults = testDefaults
        defer {
            defaults.removePersistentDomain(forName: suite)
            try? FileManager.default.removeItem(at: testFolder)
        }
        for serif in [false, true] {
            for mode in 0 ..< 4 {
                let context = AccountContext()
                let store = context.accountManager
                defaults.removePersistentDomain(forName: suite)
                let engine = context.account
                let worker = NagramiXAppearanceSync(account: engine, foreground: .single(true)) { _, _ in fatalError() }
                defer { withExtendedLifetime(worker) {} }
                let font = serif ? "ios.georgia" : "bundled.astra-sans"
                defaults.set(font, forKey: "nagramix.fonts.selection.v1")
                defaults.set(serif, forKey: "nagramix.fonts.enabled")
                defaults.set(false, forKey: "nagramix.interface.hideReactions")
                defaults.set("keep", forKey: "nagramix.privacy.ghost.v1")
                NagramiXChatWallpaperSettings.setEnabled(false, in: defaults)
                let before = defaults.persistentDomain(forName: suite)! as NSDictionary
                let video = NagramiXChatVideoWallpaper()
                let staging = testFolder.appendingPathComponent(video.id.uuidString)
                try FileManager.default.createDirectory(at: staging, withIntermediateDirectories: true)
                try Data([1]).write(to: video.file(in: staging))
                try Data([2]).write(to: video.poster(in: staging))
                try NagramiXChatWallpaperSettings.restoreBackup(enabled: false, video: video, staging: staging)
                precondition(NagramiXFontSettings.current != NagramiXFontSettings())
                var value = PresentationThemeSettings.defaultSettings
                value.theme = .custom
                value.themePreferredBaseTheme = [1: 2]
                value.themeSpecificAccentColors = [1: 2, 2: 3]
                value.themeSpecificChatWallpapers = [1: 5, 2: 6]
                value.automaticThemeSwitchSetting = .init(force: true, trigger: .scheduled, theme: .custom)
                value.fontSize = .large
                value.listsFontSize = .large
                value.useSystemFont = false
                value.largeEmoji = false
                value.reduceMotion = true
                value.chatBubbleSettings = .init(mainRadius: 2, auxiliaryRadius: 1, mergeBubbleCorners: false,
                    bubbleMode: false, bubblelessTheme: .custom, bubblelessAutomaticTheme: .custom, serifMessageFont: serif)
                store.values = [.presentationThemeSettings: .init(value), .themeSettings: .init(ThemeSettings(currentTheme: 7)),
                    .chatSettings: .init(ChatSettings(sendWithCmdEnter: true)),
                    .automaticMediaDownloadSettings: .init(MediaAutoDownloadSettings()),
                    .stickerSettings: .init(StickerSettings(emojiStickerSuggestionMode: .none, suggestAnimatedEmoji: false, dynamicPackOrder: false)),
                    .mediaDisplaySettings: .init(MediaDisplaySettings(showNextMediaOnTap: false)),
                    .wallapersState: .init(WallpapersState(wallpapers: [1, 2])), .unrelated: .init(428)]
                engine.peer.profileBackgroundEmojiId = mode == 0 ? nil : 77
                engine.colorOK = mode != 2
                context.account.wallpaperOK = mode != 3
                for pass in 1 ... 2 {
                    engine.setNetwork?(.waitingForNetwork)
                    var results: [Bool] = []
                    let _ = NagramiXAppearanceReset.apply(context: context).start(next: { results.append($0) })
                    precondition(results == [true] && engine.clears == pass && engine.requests == pass - 1)
                    precondition(engine.peer.profileBackgroundEmojiId == nil)
                    let needsColor = mode == 2 || (pass == 1 && mode != 0)
                    precondition(engine.pending == (needsColor ? ["profileColor", "wallpapers"] : ["wallpapers"]))
                    engine.setNetwork?(.online)
                    precondition(engine.requests == pass)
                    precondition(engine.pending == (mode == 3 ? ["wallpapers"] : mode == 2 ? ["profileColor"] : []))
                    precondition(engine.updates == (mode == 0 ? 0 : (mode == 2 ? pass : 1)))
                    precondition(engine.refreshes == (mode == 3 ? 0 : pass))
                    let saved = store.values
                    let expected = PresentationThemeSettings.defaultSettings
                    precondition(saved[.chatSettings]?.get(ChatSettings.self) == .defaultSettings)
                    precondition(saved[.presentationThemeSettings]?.get(PresentationThemeSettings.self) == expected)
                    precondition(saved[.themeSettings]!.get(ThemeSettings.self)!.currentTheme == nil)
                    precondition(saved[.wallapersState]!.get(WallpapersState.self)!.wallpapers.isEmpty)
                    precondition(saved[.mediaDisplaySettings]!.get(MediaDisplaySettings.self)!.showNextMediaOnTap)
                    precondition(saved[.stickerSettings]!.get(StickerSettings.self)! == .defaultSettings)
                    let media = saved[.automaticMediaDownloadSettings]!.get(MediaAutoDownloadSettings.self)!
                    var energy = EnergyUsageSettings.default
                    energy.extendBackgroundWork = false
                    energy.autodownloadInBackground = false
                    precondition(media.energyUsageSettings == energy && media.cellular == 21 && media.wifi == 52 && media.highQualityStories)
                    precondition(saved[.unrelated]?.get(Int.self) == 428)
                    precondition(NagramiXFontSettings.read(from: defaults) == NagramiXFontSettings())
                    precondition(NagramiXChatWallpaperSettings.configuration().video == nil)
                    precondition(NagramiXChatWallpaperSettings.configuration().enabled)
                    precondition(!FileManager.default.fileExists(atPath: NagramiXChatWallpaperSettings.directory(for: video).path))
                    let original = before.mutableCopy() as! NSMutableDictionary
                    var remaining = defaults.persistentDomain(forName: suite)!
                    for key in ["nagramix.chats.animatedWallpaper", "nagramix.fonts.enabled",
                                "nagramix.fonts.selection.v1"] {
                        original.removeObject(forKey: key)
                        remaining.removeValue(forKey: key)
                    }
                    precondition(original.isEqual(remaining))
                }
            }
        }
        testSync()
        print("Appearance reset: cancel, confirm, 16 offline resets, fonts, animations, unrelated settings, reconnect, relaunch, partial failure, scoped retry and supersession passed")
    }
}
