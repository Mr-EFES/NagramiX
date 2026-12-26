import Foundation

enum PasscodeError: Error { case unavailable }

// SHARE_GROUP
// PASSCODE_CONFIGURATION
// PASSCODE_ENVIRONMENT

@main struct SystemShareGroupTests {
    static func main() throws {
        let original = "group.com.nagramix.ios.sharing"
        let team = "ABC1234XYZ"
        let resigned = original + "." + team
        let root = URL(fileURLWithPath: "/container/authorized")

        func check(bundle: String, hasPackagedGroup: Bool = true, advertised: [String] = [],
                   available: Set<String>, expected: String?) {
            let selected = NagramiXSystemShareGroup.resolve(
                baseAppBundleId: bundle, packagedGroup: hasPackagedGroup ? original : nil, signedGroups: advertised,
                containerURL: { available.contains($0) ? root : nil }
            )
            precondition(selected?.identifier == expected, "Wrong container selected for \(bundle)")
            precondition(selected?.container == (expected == nil ? nil : root))
        }

        check(bundle: "com.nagramix.ios.sharing", available: [original], expected: original)
        check(bundle: "com.nagramix.ios.sharing.\(team)", available: [resigned], expected: resigned)
        check(bundle: "com.example.renamed.\(team)", available: [resigned], expected: resigned)
        check(bundle: "com.example.renamed", advertised: ["group.com.example.unrelated", resigned],
              available: ["group.com.example.unrelated", resigned], expected: resigned)
        check(bundle: "com.example.renamed", available: [original], expected: original)
        check(bundle: "com.example.renamed", advertised: [resigned, "group.com.example.unrelated"],
              available: ["group.com.example.unrelated"], expected: nil)
        check(bundle: "com.nagramix.ios", hasPackagedGroup: false, advertised: [resigned],
              available: ["group.com.nagramix.ios", resigned], expected: "group.com.nagramix.ios")
        check(bundle: "com.nagramix.ios", hasPackagedGroup: false, advertised: [resigned],
              available: [resigned], expected: nil)

        let bundle = "com.example.renamed"
        let privateGroup = team + "." + bundle
        let app = PasscodeEnvironment()
        try app.configure(PasscodeConfiguration(appGroupIdentifier: resigned, processRole: .mainApp,
                                                privateBundleIdentifier: bundle), privateAccessGroup: { privateGroup })
        precondition(tryValue { try app.sharedAccessGroup() } == resigned)
        precondition(tryValue { try app.privateAccessGroup() } == privateGroup)
        let ext = PasscodeEnvironment()
        try ext.configure(PasscodeConfiguration(appGroupIdentifier: resigned, processRole: .appExtension))
        precondition(tryValue { try ext.sharedAccessGroup() } == resigned)
        precondition(tryValue { try ext.privateAccessGroup() } == nil)
        let legacy = PasscodeEnvironment()
        try legacy.configure(PasscodeConfiguration(appGroupIdentifier: original, processRole: .mainApp),
                             privateAccessGroup: { team + ".com.nagramix.ios.sharing" })
        precondition(tryValue { try legacy.privateAccessGroup() } == team + ".com.nagramix.ios.sharing")
        let differentApp = PasscodeEnvironment()
        try differentApp.configure(PasscodeConfiguration(appGroupIdentifier: resigned, processRole: .mainApp,
                                                         privateBundleIdentifier: bundle),
                                   privateAccessGroup: { team + ".com.example.unrelated" })
        precondition(tryValue { try differentApp.privateAccessGroup() } == nil)
        print("Native and re-signed App Groups, missing permissions, original app and private Keychain scope passed")
    }

    private static func tryValue(_ read: () throws -> String) -> String? {
        return try? read()
    }
}
