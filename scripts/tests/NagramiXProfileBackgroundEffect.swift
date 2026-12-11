import Foundation

/* DOMINANT */

private final class SettingsFixture {
    enum Key {
        /* KEY */
    }

    static var defaults: UserDefaults = .standard
    /* GETTER */

    static func set(_ enabled: Bool) {
        /* SAVE */
    }
}

@main struct ProfileBackgroundEffectChecks {
    static func main() {
        let suite = "NagramiX.ProfileBackgroundEffect.tests." + UUID().uuidString
        SettingsFixture.defaults = UserDefaults(suiteName: suite)!
        defer { SettingsFixture.defaults.removePersistentDomain(forName: suite) }
        precondition(SettingsFixture.profileBackgroundEffectEnabled)
        SettingsFixture.set(false)
        SettingsFixture.defaults = UserDefaults(suiteName: suite)!
        precondition(!SettingsFixture.profileBackgroundEffectEnabled)
        SettingsFixture.set(true)
        SettingsFixture.defaults = UserDefaults(suiteName: suite)!
        precondition(SettingsFixture.profileBackgroundEffectEnabled)

        let blue: [UInt8] = [23, 99, 212, 255]
        let mutedBlue: [UInt8] = [29, 105, 202, 255]
        let green: [UInt8] = [41, 167, 31, 255]
        let transparent: [UInt8] = [0, 0, 0, 0]
        precondition(nagramiXProfileDominantColor(blue + mutedBlue + green) == 0x1a66cf)
        precondition(nagramiXProfileDominantColor(green + transparent + transparent) == 0x29a71f)
        precondition(nagramiXProfileDominantColor(transparent) == nil)
        precondition(nagramiXProfileDominantColor([128, 0, 0, 128]) == 0xff0000)
        print("Profile glow checked default ON, persisted OFF/ON and thumbnail colour selection")
    }
}
