import Foundation

// Host representations of the native theme keys and wallpaper identities.
// The lookup and restoration functions are inserted from the applied Swift sources.
private enum TelegramWallpaper: Equatable {
    case photo(Int)
    case gradient(Int)
}

private enum PresentationThemeReference: Equatable {
    enum Builtin: Int64 { case dayClassic, day, night }
    case builtin(Builtin)
    case local(Int64)

    var index: Int64 {
        switch self {
        case let .builtin(value): return value.rawValue
        case let .local(value): return value
        }
    }
}

private struct PresentationThemeAccentColor {
    enum BaseColor { case blue, custom, theme }
    var index: Int32
    let baseColor: BaseColor
    var themeIndex: Int64?
    var wallpaper: TelegramWallpaper?

    init(baseColor: BaseColor) {
        self.baseColor = baseColor
        self.index = baseColor == .blue ? 3 : 10
    }
}

private struct PresentationThemeSettings {
    struct Auto { var theme: PresentationThemeReference }
    struct Bubbles { var bubbleMode: Bool }

    var theme: PresentationThemeReference
    var automaticThemeSwitchSetting: Auto
    var themeSpecificChatWallpapers: [Int64: TelegramWallpaper]
    var themeSpecificAccentColors: [Int64: PresentationThemeAccentColor] = [:]
    var chatBubbleSettings = Bubbles(bubbleMode: true)
}

// WALLPAPER_NATIVE_INDEX
// WALLPAPER_IMPORT

@main
struct NagramiXSettingsTransferRecoveryTests {
    static func main() throws {
        wallpaperImport()
        wallpaperDestination()
        try ringtoneRecovery()
        print("PASS: wallpaper continuity across appearance and night mode, and ringtone undo, including late replies and restart")
    }

    private static func wallpaperImport() {
        let photo = TelegramWallpaper.photo(12)
        let gradient = TelegramWallpaper.gradient(34)
        var current = PresentationThemeSettings(theme: .builtin(.dayClassic), automaticThemeSwitchSetting: .init(theme: .local(45)),
            themeSpecificChatWallpapers: [0: photo, 1: .photo(23), 45: gradient, 86: .gradient(86)])
        let imported = PresentationThemeSettings(theme: .builtin(.day), automaticThemeSwitchSetting: .init(theme: .builtin(.night)),
            themeSpecificChatWallpapers: [1: .photo(99), 2: .photo(100)], themeSpecificAccentColors: [1: .init(baseColor: .custom)],
            chatBubbleSettings: .init(bubbleMode: false))
        let changingTheme = nagramiXPreserveWallpaperOnAppearanceImport(current: current, imported: imported, indices: [:], visible: photo, useNight: false)
        let dayDisplayKey = coloredThemeIndex(reference: imported.theme, accentColor: imported.themeSpecificAccentColors[1])
        precondition(changingTheme.theme == imported.theme)
        precondition(changingTheme.chatBubbleSettings.bubbleMode)
        precondition(changingTheme.themeSpecificChatWallpapers[dayDisplayKey] == photo)
        precondition(changingTheme.themeSpecificChatWallpapers[1] == .photo(23))
        var themeAccent = imported
        themeAccent.themeSpecificAccentColors[1] = .init(baseColor: .theme)
        let normalizedDay = nagramiXPreserveWallpaperOnAppearanceImport(current: current, imported: themeAccent, indices: [:], visible: photo, useNight: false)
        precondition(normalizedDay.themeSpecificChatWallpapers[1] == photo)
        precondition(normalizedDay.themeSpecificChatWallpapers[dayDisplayKey] == photo)
        precondition(changingTheme.themeSpecificChatWallpapers[45] == gradient && changingTheme.themeSpecificChatWallpapers[86] == .gradient(86))

        // The live renderer uses a generated blue accent for the built-in Night theme.
        let switchingModes = nagramiXPreserveWallpaperOnAppearanceImport(current: current, imported: imported, indices: [:], visible: photo, useNight: true)
        let nightKey = coloredThemeIndex(reference: imported.automaticThemeSwitchSetting.theme, accentColor: .init(baseColor: .blue))
        precondition(switchingModes.themeSpecificChatWallpapers[nightKey] == photo)
        precondition(switchingModes.themeSpecificChatWallpapers[2] == photo)

        var oldAccent = PresentationThemeAccentColor(baseColor: .custom)
        oldAccent.wallpaper = gradient
        current.themeSpecificAccentColors[1] = oldAccent
        var restored = imported
        restored.themeSpecificAccentColors[1]?.themeIndex = 33
        let retainingAccentWallpaper = nagramiXPreserveWallpaperOnAppearanceImport(current: current, imported: restored, indices: [45: 68], visible: photo, useNight: false)
        precondition(retainingAccentWallpaper.themeSpecificAccentColors[1]?.wallpaper == gradient)
        precondition(retainingAccentWallpaper.themeSpecificAccentColors[1]?.themeIndex == 33)
        precondition(retainingAccentWallpaper.themeSpecificChatWallpapers[68] == gradient)

        current.chatBubbleSettings.bubbleMode = false
        let bubbleless = nagramiXPreserveWallpaperOnAppearanceImport(current: current, imported: imported, indices: [:], visible: .gradient(17), useNight: false)
        precondition(!bubbleless.chatBubbleSettings.bubbleMode)
        precondition(bubbleless.themeSpecificChatWallpapers == current.themeSpecificChatWallpapers)
    }

    private static func wallpaperDestination() {
        let photo = TelegramWallpaper.photo(12)
        let gradient = TelegramWallpaper.gradient(34)
        let imported = PresentationThemeSettings(theme: .builtin(.day), automaticThemeSwitchSetting: .init(theme: .builtin(.night)),
            themeSpecificChatWallpapers: [:], themeSpecificAccentColors: [1: .init(baseColor: .theme)])
        let day = nagramiXTransferWallpaperKeys(in: imported, useNight: false)
        let night = nagramiXTransferWallpaperKeys(in: imported, useNight: true)
        precondition(day.live != day.stored && night.live != night.stored)

        // The import switches an originally light recipient to night mode.
        let both = nagramiXPlaceTransferredWallpaper([day.live: gradient], on: imported, useNight: true, wallpaperOnly: false) { photo }
        precondition(both[night.stored] == photo && both[night.live] == photo)
        precondition(both[day.live] == gradient && both[day.stored] == nil)

        let savedNight = nagramiXPlaceTransferredWallpaper([day.live: gradient, night.stored: photo], on: imported, useNight: true, wallpaperOnly: false) {
            preconditionFailure("An explicit wallpaper must take precedence over the fallback")
        }
        precondition(savedNight[night.stored] == photo && savedNight[night.live] == photo)
        precondition(savedNight[day.live] == gradient)

        // Wallpaper-only restoration targets both the startup and live keys of the recipient.
        let onlyWallpaper = nagramiXPlaceTransferredWallpaper([day.live: gradient, night.stored: gradient], on: imported, useNight: false, wallpaperOnly: true) { photo }
        precondition(onlyWallpaper[day.stored] == photo && onlyWallpaper[day.live] == photo)
        precondition(onlyWallpaper[night.stored] == gradient)

        // Undo restores absence as well as explicit overrides. A changed
        // automatic day/night mode must not pin yesterday's preview picture.
        for useNight in [false, true] {
            for only in [false, true] {
                for originals in [[Int64: TelegramWallpaper](), [day.live: gradient], [night.stored: photo]] {
                    let result = nagramiXPlaceTransferredWallpaper(originals, on: imported, useNight: useNight,
                        wallpaperOnly: only, restoringOriginals: true) {
                        preconditionFailure("Undo must not create fallback overrides")
                    }
                    precondition(result == originals)
                }
            }
        }
        print("PASS: undo restores exact wallpaper slots in 12 automatic and explicit day/night cases")
    }

    private static func ringtoneRecovery() throws {
        let run = UUID(), relaunched = UUID()
        let failing = UUID(), successful = UUID()
        var journal = NagramiXBackupRingtoneJournal()
        precondition(journal.canBegin(process: run))
        journal.begin(failing, process: run)
        precondition(!journal.canBegin(process: run))

        // Existing sounds do not enter undo. One upload succeeds, then the batch fails.
        journal.record(100, batch: failing, existed: true)
        journal.record(101, batch: failing, existed: false)
        precondition(journal.uncommittedFiles == [101])
        precondition(journal.pending(process: run).isEmpty)
        journal.abort(failing)
        precondition(journal.needsCleanup(failing, process: run))
        precondition(journal.pending(process: run) == [101])

        // No server confirmation yet. The receipt is persisted and survives process exit.
        let persisted = try JSONEncoder().encode(journal)
        journal = try JSONDecoder().decode(NagramiXBackupRingtoneJournal.self, from: persisted)
        precondition(journal.pending(process: relaunched) == [101])
        precondition(!journal.canBegin(process: relaunched))
        journal.acknowledge([101], process: relaunched)
        precondition(journal.pending(process: relaunched).isEmpty && journal.canBegin(process: relaunched))

        // A server reply after a client timeout still registers an undo receipt.
        journal.record(102, batch: failing, existed: false)
        journal.record(102, batch: failing, existed: false)
        precondition(journal.pending(process: relaunched) == [102])
        journal.acknowledge([102], process: relaunched)
        precondition(journal.uncommittedFiles.isEmpty && journal.batches.isEmpty)

        journal.begin(successful, process: relaunched)
        journal.record(103, batch: successful, existed: false)
        journal.acknowledge([103], process: relaunched)
        precondition(journal.uncommittedFiles == [103])
        // Before commit a process death makes the receipt eligible for cleanup.
        precondition(journal.pending(process: run) == [103])
        journal.commit(successful)
        precondition(journal.pending(process: run).isEmpty && journal.uncommittedFiles.isEmpty)
    }
}
