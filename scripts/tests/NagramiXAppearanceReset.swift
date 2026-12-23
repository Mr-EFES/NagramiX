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
    case themeSettings, wallapersState, unrelated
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
    enum functions { enum account { static func resetWallPapers() -> Int { 1 } } }
}
struct PeerId {
    var id: Self { self }
    func _internalGetInt64Value() -> Int64 { 13 }
}
struct PeerNameColor { let rawValue: Int32 }
enum UpdateNameColor { case preset(color: PeerNameColor, backgroundEmojiId: Int64?) }
struct TestPeer {
    let id = PeerId()
    var hasCustomNameColor = false
    var backgroundEmojiId: Int64?
    var profileColor: PeerNameColor?
    var profileBackgroundEmojiId: Int64?
}
final class Account {
    let peerId = PeerId()
    var network: Account { self }
    var wallpaperOK = true
    func request(_ id: Int) -> Signal<Api.Bool, Failure> { wallpaperOK ? .single(.boolTrue) : .fail(.refused) }
}
final class TelegramEngine {
    enum EngineData { enum Item { enum Peer { struct Peer { let id: PeerId } } } }
    var data: TelegramEngine { self }
    var accountData: TelegramEngine { self }
    var themes: TelegramEngine { self }
    var peer = TestPeer()
    var colorOK = true
    var updates = 0, refreshes = 0
    func get(_ item: EngineData.Item.Peer.Peer) -> Signal<TestPeer?, NoError> { .single(peer) }
    func updateNameColorAndEmoji(nameColor: UpdateNameColor, profileColor: PeerNameColor?, profileBackgroundEmojiId: Int64?) -> Signal<Void, Failure> {
        guard case let .preset(color, nil) = nameColor else { fatalError() }
        precondition(color.rawValue == 6 && profileColor == nil && profileBackgroundEmojiId == nil)
        updates += 1
        if !colorOK { return .fail(.refused) }
        peer = TestPeer()
        return .complete()
    }
    func wallpapers(forceUpdate: Bool) -> Signal<[Int], NoError> {
        precondition(forceUpdate)
        refreshes += 1
        return .single([])
    }
}
final class AccountContext {
    let account = Account(), engine = TelegramEngine()
    var sharedContext: AccountContext { self }
    let accountManager = AccountManagerModifier<TelegramAccountManagerTypes>()
}

let suite = UUID().uuidString
public let testDefaults = UserDefaults(suiteName: suite)!
let testFolder = FileManager.default.temporaryDirectory.appendingPathComponent(suite)

@main struct AppearanceTests {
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
                let engine = context.engine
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
                let selected = NagramiXFontSettings.read(from: defaults)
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
                    .automaticMediaDownloadSettings: .init(MediaAutoDownloadSettings()),
                    .stickerSettings: .init(StickerSettings(emojiStickerSuggestionMode: .none, suggestAnimatedEmoji: false, dynamicPackOrder: false)),
                    .mediaDisplaySettings: .init(MediaDisplaySettings(showNextMediaOnTap: false)),
                    .wallapersState: .init(WallpapersState(wallpapers: [1, 2])), .unrelated: .init(428)]
                engine.peer.profileBackgroundEmojiId = mode == 0 ? nil : 77
                engine.colorOK = mode != 2
                context.account.wallpaperOK = mode != 3
                for pass in 1 ... 2 {
                    var results: [Bool] = []
                    let _ = NagramiXAppearanceReset.apply(context: context).start(next: { results.append($0) })
                    precondition(results == [mode < 2])
                    precondition(engine.updates == (mode == 0 ? 0 : (mode == 2 ? pass : 1)))
                    precondition(engine.refreshes == (mode == 3 ? 0 : pass))
                    let saved = store.values
                    var expected = PresentationThemeSettings.defaultSettings
                    expected.chatBubbleSettings.serifMessageFont = serif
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
                    precondition(NagramiXFontSettings.read(from: defaults) == selected)
                    precondition(NagramiXChatWallpaperSettings.configuration().video == nil)
                    precondition(!NagramiXChatWallpaperSettings.configuration().enabled)
                    precondition(!FileManager.default.fileExists(atPath: NagramiXChatWallpaperSettings.directory(for: video).path))
                    let original = before.mutableCopy() as! NSMutableDictionary
                    original.removeObject(forKey: "nagramix.chats.animatedWallpaper")
                    var remaining = defaults.persistentDomain(forName: suite)!
                    remaining.removeValue(forKey: "nagramix.chats.animatedWallpaper")
                    precondition(original.isEqual(remaining))
                }
            }
        }
        print("Appearance reset: cancel, confirm, 16 applications, fonts, animations, unrelated settings, repeated reset and remote failures passed")
    }
}
