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
        precondition(!NagramiXPrivacySettings.Option.allCases.map(\.rawValue).contains("screenshotBypass"))
        NagramiXPrivacySettings.update(in: defaults) { $0[.typing] = true }
        let stored = defaults.dictionary(forKey: key)!
        precondition(stored["screenshotBypass"] == nil)
        precondition(NagramiXPrivacySettings.read(from: defaults).hidesTyping)
        print("Verified upgrade from saved 1.0.7 privacy settings")
    }
}
