import Foundation

@main
struct NativeCaptureSettingsTest {
    static func main() {
        let suite = "nagramix-upgrade-" + UUID().uuidString
        let defaults = UserDefaults(suiteName: suite)!
        defer { defaults.removePersistentDomain(forName: suite) }

        let key = "nagramix.privacy.individual.v2"
        defaults.set(["online": true, "typing": false, "screenshotBypass": true], forKey: key)
        defaults.set(true, forKey: "nagramix.messages.replayViewOnce")
        defaults.set(true, forKey: "nagramix.messages.saveTemporaryMessages")
        let upgraded = NagramiXPrivacySettings.read(from: defaults)
        precondition(upgraded.hidesOnline && !upgraded.hidesTyping)
        precondition(upgraded.allowsFreeContent && upgraded.bypassScreenshots)
        precondition(upgraded.requiresScreenshotProtection(true, allowsBypass: false))
        precondition(!upgraded.requiresScreenshotProtection(true, allowsBypass: true))
        NagramiXPrivacySettings.update(in: defaults) { $0[.typing] = true }
        let stored = defaults.dictionary(forKey: key)!
        precondition(stored["screenshotBypass"] as? Bool == true)
        precondition(NagramiXPrivacySettings.read(from: defaults).hidesTyping)
        for enabled in [false, true, false] {
            NagramiXPrivacySettings.update(in: defaults) { $0[.screenshotBypass] = enabled }
            let reopened = NagramiXPrivacySettings.read(from: UserDefaults(suiteName: suite)!)
            precondition(reopened.allowsFreeContent == enabled)
            precondition(reopened.requiresScreenshotProtection(true, allowsBypass: true) == !enabled)
        }
        print("Verified upgrade from saved 1.0.7 privacy settings")
    }
}
