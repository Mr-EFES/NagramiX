import Foundation
#if canImport(Darwin)
import Darwin
#else
import Glibc
#endif

enum PasscodeError: Error { case unavailable }

// SHARE_GROUP
// SHARE_STORAGE
// ROOT_PATH
// LAUNCH_STORAGE
// PASSCODE_CONFIGURATION
// PASSCODE_ENVIRONMENT

private final class PasscodeKeychain {
    static var items: [String: Data] = [:]
    static var inaccessible: Set<String> = []
    let environment: PasscodeEnvironment

    init(environment: PasscodeEnvironment) {
        self.environment = environment
    }

    private func key(_ account: String) throws -> String {
        let biometric = account.hasPrefix("biometric.")
        let group = try biometric ? environment.privateAccessGroup() : environment.sharedAccessGroup()
        guard !Self.inaccessible.contains(group) else { throw PasscodeError.unavailable }
        return group + ":" + environment.passcodeKeychainService("service", biometric: biometric) + ":" + account
    }

    func read(_ account: String) throws -> Data? { return Self.items[try self.key(account)] }
    func write(_ value: Data, account: String) throws { Self.items[try self.key(account)] = value }
    func remove(_ account: String) throws { Self.items.removeValue(forKey: try self.key(account)) }
}

@main struct SystemShareGroupTests {
    static func main() throws {
        let original = "group.com.nagramix.ios"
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

        check(bundle: "com.nagramix.ios", available: [original], expected: original)
        check(bundle: "com.nagramix.ios.\(team)", available: [resigned], expected: resigned)
        check(bundle: "com.example.renamed.\(team)", available: [resigned], expected: resigned)
        check(bundle: "com.example.renamed", advertised: ["group.com.example.unrelated", resigned],
              available: ["group.com.example.unrelated", resigned], expected: resigned)
        check(bundle: "com.example.renamed", available: [original], expected: original)
        check(bundle: "com.example.renamed", advertised: [resigned, "group.com.example.unrelated"],
              available: ["group.com.example.unrelated"], expected: nil)
        check(bundle: "com.nagramix.ios", hasPackagedGroup: false, advertised: [resigned],
              available: ["group.com.nagramix.ios", resigned], expected: "group.com.nagramix.ios")
        check(bundle: "com.nagramix.ios", hasPackagedGroup: false, advertised: [resigned],
              available: [resigned], expected: resigned)
        check(bundle: "com.nagramix.ios", advertised: [original + ".sharing"],
              available: [original + ".sharing"], expected: nil)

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
                             privateAccessGroup: { team + ".com.nagramix.ios" })
        precondition(tryValue { try legacy.privateAccessGroup() } == team + ".com.nagramix.ios")
        let differentApp = PasscodeEnvironment()
        try differentApp.configure(PasscodeConfiguration(appGroupIdentifier: resigned, processRole: .mainApp,
                                                         privateBundleIdentifier: bundle),
                                   privateAccessGroup: { team + ".com.example.unrelated" })
        precondition(tryValue { try differentApp.privateAccessGroup() } == nil)
        try checkStorageUpgrade(bundle: "com.nagramix.ios", group: original, team: team)
        print("Normal identity, re-signed groups, atomic account storage update and Keychain namespaces passed")
    }

    private static func tryValue(_ read: () throws -> String) -> String? {
        return try? read()
    }

    private static func expect(_ predicate: @autoclosure () throws -> Bool) rethrows {
        let result = try predicate()
        precondition(result)
    }

    private static func checkStorageUpgrade(bundle: String, group: String, team: String) throws {
        let files = FileManager.default
        let directory = files.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? files.removeItem(at: directory) }
        let groupURL = directory.appendingPathComponent("group")
        let support = directory.appendingPathComponent("support")
        try files.createDirectory(at: groupURL, withIntermediateDirectories: true)
        let privateGroup = team + "." + bundle

        func resolve(_ url: URL?, supportDirectory: URL? = nil, shareEnabled: Bool = true) throws -> NagramiXLaunchStorage {
            let prepare: (String, Bool) throws -> Void = { identifier, relocating in
                try PasscodeEnvironment.prepareShareKeychain(group: identifier, relocating: relocating, bundleIdentifier: bundle) { privateGroup }
            }
            return try NagramiXLaunchStorage.resolve(group: group, groupURL: url, standalone: true,
                                                    prepareShareKeychain: shareEnabled ? prepare : nil) { supportDirectory ?? support }
        }

        let local = try resolve(nil, shareEnabled: false)
        let relativeAccount = "telegram-data/accounts-metadata/account-state"
        let relativeDocument = "Documents/pending-send"
        let localAccount = local.baseURL.appendingPathComponent(relativeAccount)
        let localDocument = local.baseURL.appendingPathComponent(relativeDocument)
        let fixture = Data("account record".utf8)
        for location in [localAccount, localDocument] {
            try files.createDirectory(at: location.deletingLastPathComponent(), withIntermediateDirectories: true)
            try fixture.write(to: location)
        }

        let oldEnvironment = PasscodeEnvironment()
        try oldEnvironment.configure(PasscodeConfiguration(appGroupIdentifier: group, processRole: .mainApp, appOnlyStorage: true)) { privateGroup }
        let oldKeychain = PasscodeKeychain(environment: oldEnvironment)
        try oldKeychain.write(Data([1]), account: "device")
        try oldKeychain.write(Data([2]), account: "credential")
        try oldKeychain.write(Data([3]), account: "attempts")
        try oldKeychain.write(Data([4]), account: "biometric.fixture")

        PasscodeKeychain.inaccessible = [group]
        try expect(resolve(groupURL).baseURL == local.baseURL)
        try expect(Data(contentsOf: localAccount) == fixture)
        precondition((try? NagramiXShareStorage.open(in: groupURL)) == nil)
        PasscodeKeychain.inaccessible = []
        let conflict = NagramiXShareStorage.relocatedURL(in: groupURL)
        try files.createDirectory(at: conflict, withIntermediateDirectories: true)
        try Data([5]).write(to: conflict.appendingPathComponent("unrelated"))
        let keysBeforeConflict = PasscodeKeychain.items
        try expect(resolve(groupURL).baseURL == local.baseURL)
        try expect(Data(contentsOf: conflict.appendingPathComponent("unrelated")) == Data([5]))
        precondition(keysBeforeConflict == PasscodeKeychain.items)
        try files.removeItem(at: conflict)

        let migrated = try resolve(groupURL)
        precondition(migrated.sharedGroup == group && migrated.relocated)
        try expect(Data(contentsOf: migrated.baseURL.appendingPathComponent(relativeAccount)) == fixture)
        try expect(Data(contentsOf: migrated.baseURL.appendingPathComponent(relativeDocument)) == fixture)
        precondition(!files.fileExists(atPath: local.baseURL.path))
        // A crash before publishing leaves Share closed. The next launch finds exactly the same data.
        precondition((try? NagramiXShareStorage.open(in: groupURL)) == nil)
        try expect(resolve(groupURL).baseURL == migrated.baseURL)
        try expect(resolve(groupURL, shareEnabled: false).baseURL == migrated.baseURL)
        do {
            _ = try resolve(nil)
            preconditionFailure("missing group after update opened an empty database")
        } catch let error as CocoaError {
            precondition(error.code == .fileReadNoPermission)
        }
        try NagramiXShareStorage.publish(in: groupURL, relocated: migrated.relocated)
        try expect(NagramiXShareStorage.open(in: groupURL).baseURL == migrated.baseURL)

        let extensionEnvironment = PasscodeEnvironment()
        try extensionEnvironment.configure(PasscodeConfiguration(appGroupIdentifier: group, processRole: .appExtension, relocatedStorage: true))
        let extensionKeychain = PasscodeKeychain(environment: extensionEnvironment)
        try expect(extensionKeychain.read("device") == Data([1]))
        try expect(extensionKeychain.read("credential") == Data([2]))
        try expect(extensionKeychain.read("attempts") == Data([3]))
        precondition((try? extensionKeychain.read("biometric.fixture")) == nil)
        let migratedHost = PasscodeEnvironment()
        try migratedHost.configure(PasscodeConfiguration(appGroupIdentifier: group, processRole: .mainApp, relocatedStorage: true)) { privateGroup }
        let hostKeychain = PasscodeKeychain(environment: migratedHost)
        try expect(hostKeychain.read("biometric.fixture") == Data([4]))
        precondition(migratedHost.storageKeychainService("wallet") == oldEnvironment.storageKeychainService("wallet"))
        let legacy = PasscodeEnvironment()
        try legacy.configure(PasscodeConfiguration(appGroupIdentifier: group, processRole: .appExtension))
        try expect(PasscodeKeychain(environment: legacy).read("credential") == nil)

        let secondGroup = directory.appendingPathComponent("existing-shared")
        let secondAccount = secondGroup.appendingPathComponent(relativeAccount)
        try files.createDirectory(at: secondAccount.deletingLastPathComponent(), withIntermediateDirectories: true)
        try fixture.write(to: secondAccount)
        let existing = try resolve(secondGroup, supportDirectory: directory.appendingPathComponent("old-shared"))
        precondition(existing.baseURL == secondGroup && !existing.relocated)
        try expect(Data(contentsOf: secondAccount) == fixture)
        let freshGroup = directory.appendingPathComponent("fresh-group")
        try files.createDirectory(at: freshGroup, withIntermediateDirectories: true)
        let fresh = try resolve(freshGroup, supportDirectory: directory.appendingPathComponent("fresh-support"))
        precondition(fresh.baseURL == freshGroup && !fresh.relocated)
    }
}
