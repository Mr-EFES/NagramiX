import Foundation

// Network and Postbox are the boundary of this Linux fixture. The cleanup
// pipeline and Signal operators are extracted from the applied sources.
private enum Api {
    enum Bool { case boolTrue, boolFalse }

    enum InputDocument {
        case inputDocument(Contents)
        struct Contents {
            let id: Int64
            let accessHash: Int64
            let fileReference: Buffer
        }
    }

    enum functions {
        enum account {
            static func saveRingtone(id: InputDocument, unsave: Bool) -> Int64 {
                precondition(unsave == .boolTrue)
                switch id {
                case let .inputDocument(contents): return contents.id
                }
            }
        }
    }
}

private struct Buffer {
    init(data: Data?) {}
}

private struct MTRpcError: Error {}

private final class CloudDocumentMediaResource {
    let fileId: Int64
    let accessHash: Int64 = 10
    let fileReference: Data?

    init(_ fileId: Int64, fileReference: Data? = Data([1])) {
        self.fileId = fileId
        self.fileReference = fileReference
    }
}

private struct NotificationSoundList {
    struct NotificationSound {
        struct File {
            struct Id { let id: Int64 }
            let fileId: Id
            let resource: Any
            var fileName: String? { "Sound \(fileId.id)" }
            var mimeType: String { "audio/mpeg" }
        }
        let file: File
    }
    let hash: Int64
    let sounds: [NotificationSound]

    init(hash: Int64 = 20, sounds: [NotificationSound]) {
        self.hash = hash
        self.sounds = sounds
    }
}

private enum PeerMessageSound: Codable, Equatable {
    case `default`, none, cloud(fileId: Int64)
}

private let defaultCloudPeerNotificationSound = PeerMessageSound.cloud(fileId: 5078299559046677208)

private func builtinNotificationSoundFileName(id: Int64) -> String? {
    return .cloud(fileId: id) == defaultCloudPeerNotificationSound ? "100.m4a" : nil
}

private struct GlobalNotificationSettingsSet: Codable {
    struct Chats: Codable {
        struct Stories: Codable { var sound: PeerMessageSound = .default }
        var sound: PeerMessageSound = .default
        var storySettings = Stories()
    }
    struct Reactions: Codable { var sound: PeerMessageSound = .default }
    var privateChats = Chats()
    var groupChats = Chats()
    var channels = Chats()
    var reactionSettings = Reactions()
}

private struct InAppNotificationSettings: Codable {}

// TRANSFER_SOUND_RESOLUTION

private final class Network {
    var ids: Set<Int64>
    var attempts: [Int64] = []
    var listed = false
    var failures: Set<Int64> = []
    var refreshes = 0
    var listRequests = 0
    var cachedList: NotificationSoundList?

    init(_ ids: Set<Int64>) { self.ids = ids }

    func request(_ id: Int64) -> Signal<Void, MTRpcError> {
        Signal { subscriber in
            self.attempts.append(id)
            if self.failures.contains(id) {
                subscriber.putError(MTRpcError())
            } else {
                self.ids.remove(id)
                subscriber.putNext(())
                subscriber.putCompletion()
            }
            return EmptyDisposable
        }
    }
}

private final class Postbox {
    var journal: NagramiXBackupRingtoneJournal
    let process: UUID
    struct Entry {
        let journal: NagramiXBackupRingtoneJournal
        func get<T>(_ type: T.Type) -> T? { journal as? T }
    }
    func getPreferencesEntry(key: Int) -> Entry? {
        precondition(key == nagramiXBackupRingtoneJournalKey)
        return Entry(journal: journal)
    }
    func transaction<T>(_ f: (Postbox) -> T) -> Signal<T, NoError> { .single(f(self)) }

    init(_ journal: NagramiXBackupRingtoneJournal, process: UUID) {
        self.journal = journal
        self.process = process
    }
}

private let nagramiXBackupRingtoneJournalKey = 1

private func requestNotificationSoundList(network: Network, hash: Int64) -> Signal<NotificationSoundList?, NoError> {
    precondition(hash == 0)
    network.listRequests += 1
    guard network.listed else { return .single(nil) }
    return .single(NotificationSoundList(sounds: network.ids.sorted().map {
        .init(file: .init(fileId: .init(id: $0), resource: CloudDocumentMediaResource($0)))
    }))
}

private func nagramiXAcknowledgeRingtoneUndo(postbox: Postbox, files: Set<Int64>) -> Signal<Never, NoError> {
    Signal { subscriber in
        postbox.journal.acknowledge(files, process: postbox.process)
        subscriber.putCompletion()
        return EmptyDisposable
    }
}

// RINGTONE_SERVER_UNDO

private enum RefreshOutcome {
    case answered
}

private func synchronizeNotificationSoundListOnce(postbox: Postbox, network: Network, sendsHash: Bool) -> Signal<RefreshOutcome, NoError> {
    precondition(!sendsHash)
    return Signal { subscriber in
        network.refreshes += 1
        _ = requestNotificationSoundList(network: network, hash: 0).start(next: { network.cachedList = $0 })
        subscriber.putNext(.answered)
        // The real refresh stores the list and emits an outcome before it waits
        // for its best-effort prefetch. A blocked download can leave it open.
        if !network.listed { subscriber.putCompletion() }
        return EmptyDisposable
    }
}

private struct RingtonePeerEngine {
    let account: (postbox: Postbox, network: Network)

    func notificationSoundList() -> Signal<NotificationSoundList?, NoError> {
        return Signal { subscriber in
            subscriber.putNext(account.network.cachedList)
            subscriber.putCompletion()
            return EmptyDisposable
        }
    }

    // RINGTONE_TRANSFER_LIST
}

private struct WallpaperDataResource { let slug: String }

private enum MediaResourceReference {
    enum Wallpaper { case slug(String) }
    case wallpaper(wallpaper: Wallpaper?, resource: Any)
    case soundList(resource: Any)
    case standalone(resource: Any)

    var resource: Any {
        switch self {
        case let .wallpaper(_, resource), let .soundList(resource), let .standalone(resource): return resource
        }
    }
}

private struct EngineMediaResource {
    typealias Id = String
    let key: String
    var id: Id { return key }
    init(_ resource: Any) {
        if let source = resource as? WallpaperDataResource {
            self.key = source.slug
        } else {
            self.key = String((resource as! CloudDocumentMediaResource).fileId)
        }
    }
}

private struct WallpaperSettings: Codable, Equatable {
    let colors: [UInt32]
    let intensity: Int32?
    var emoticon: String? { return nil }
}

private enum TelegramWallpaper {
    struct File {
        struct Document {
            let fileId: Int64
            let resource: CloudDocumentMediaResource
            var mimeType: String { return "application/x-tgwallpattern" }
        }
        let id: Int64
        let slug: String
        let settings: WallpaperSettings
        let file: Document
        var isPattern: Bool { return true }
        var isDark: Bool { return false }
    }
    struct Gradient { let id: Int64?; let colors: [UInt32]; let settings: WallpaperSettings }
    struct Image { let resource: CloudDocumentMediaResource }

    case file(File), color(UInt32), builtin(WallpaperSettings), gradient(Gradient), emoticon(String)
    case image([Image], WallpaperSettings)

    func withUpdatedSettings(_ settings: WallpaperSettings) -> Self {
        guard case let .file(file) = self else { return self }
        return .file(.init(id: file.id, slug: file.slug, settings: settings, file: file.file))
    }
}

private func defaultBuiltinWallpaper(data: BuiltinWallpaperData, colors: [UInt32]) -> TelegramWallpaper {
    .file(.init(id: data.wallpaperId, slug: data.slug, settings: .init(colors: colors, intensity: 50),
                file: .init(fileId: data.fileId, resource: CloudDocumentMediaResource(data.fileId, fileReference: nil))))
}

private func largestImageRepresentation(_ images: [TelegramWallpaper.Image]) -> TelegramWallpaper.Image? {
    images.last
}

private struct PresentationThemeSettings { let themeSpecificChatWallpapers: [Int64: TelegramWallpaper] }
private struct PresentationData { let chatWallpaper: TelegramWallpaper }

private enum NagramiXChatWallpaperSettings {
    struct Video {
        let blurred = false
        let dimming = 0.0
        func file(in directory: URL) -> URL { directory.appendingPathComponent("video.mov") }
        func poster(in directory: URL) -> URL { directory.appendingPathComponent("poster.jpg") }
    }
    static func configuration() -> (video: Video?, enabled: Bool) { (nil, false) }
    static func directory(for video: Video) -> URL { FileManager.default.temporaryDirectory }
}

// TRANSFER_WALLPAPER_DEFINITIONS

private final class ResourceBox {
    struct Entry {
        let bytes: Data?
        var isComplete: Bool { return bytes != nil }
        var availableSize: Int64 { return Int64(bytes?.count ?? 0) }
        func read() -> Data? { return bytes }
    }

    enum RequestContext { case other, file }
    enum FetchError { case unavailable }

    var files: [String: Data] = [:]
    var serverFiles: [String: Data] = [:]
    var fetched: [String] = []

    func data(resource: EngineMediaResource, attemptSynchronously: Bool) -> Signal<Entry, NoError> {
        precondition(attemptSynchronously)
        return .single(Entry(bytes: files[resource.key]))
    }

    func fetch(reference: MediaResourceReference, userLocation: RequestContext, userContentType: RequestContext,
               reportResultStatus: Bool) -> Signal<Bool, FetchError> {
        precondition(reportResultStatus)
        let key = EngineMediaResource(reference.resource).key
        return Signal { subscriber in
            self.fetched.append(key)
            if let bytes = self.serverFiles[key] {
                self.files[key] = bytes
                subscriber.putNext(true)
                subscriber.putCompletion()
            } else {
                subscriber.putError(.unavailable)
            }
            return EmptyDisposable
        }
    }
}

private struct TransferResourceProbe {
    struct MediaAccess {
        let resources: ResourceBox
        private let ringtonePeers: RingtonePeerEngine?
        var peers: RingtonePeerEngine { ringtonePeers! }
        init(resources: ResourceBox, ringtonePeers: RingtonePeerEngine? = nil) {
            self.resources = resources
            self.ringtonePeers = ringtonePeers
        }
    }
    struct SharedContext { let accountManager: MediaAccess }
    let context: (sharedContext: SharedContext, engine: MediaAccess)

    static func first<T>(_ source: Signal<T, NoError>, timeoutSeconds: Double? = nil) async throws -> T {
        var value: T?
        let disposable = (source |> take(1)).start(next: { value = $0 })
        disposable.dispose()
        guard let value else { throw NagramiXTransferError.missingMedia }
        return value
    }

    // TRANSFER_RESOURCE
    // TRANSFER_CACHED_RESOURCE
    // TRANSFER_SNAPSHOT_WALLPAPERS
    // TRANSFER_SOUND_EXPORT

    static func validate() async throws {
        let shared = ResourceBox()
        let account = ResourceBox()
        let probe = Self(context: (SharedContext(accountManager: MediaAccess(resources: shared)), MediaAccess(resources: account)))
        let pattern = Data([1, 2, 3])
        let sound = Data([4, 5, 6])
        let builtin = MediaResourceReference.wallpaper(wallpaper: .slug("pattern"), resource: CloudDocumentMediaResource(10, fileReference: Data()))
        let remoteSound = MediaResourceReference.soundList(resource: CloudDocumentMediaResource(20))
        let savedPattern = MediaResourceReference.wallpaper(wallpaper: .slug("saved"), resource: CloudDocumentMediaResource(30))
        shared.files["10"] = pattern
        let cached = try await probe.resource(builtin)
        precondition(cached == pattern && account.fetched.isEmpty)

        shared.files.removeAll()
        shared.files["pattern"] = pattern
        let cachedBySlug = try await probe.resource(builtin)
        precondition(cachedBySlug == pattern && account.fetched.isEmpty)
        shared.files.removeAll()
        account.serverFiles = ["pattern": pattern, "20": sound, "30": pattern]
        let downloadedPattern = try await probe.resource(builtin)
        let downloadedSound = try await probe.resource(remoteSound)
        let downloadedSavedPattern = try await probe.resource(savedPattern)
        precondition(downloadedPattern == pattern && downloadedSound == sound && downloadedSavedPattern == pattern)
        precondition(account.fetched == ["pattern", "20", "30"])

        do {
            _ = try await probe.resource(.soundList(resource: CloudDocumentMediaResource(40)))
            preconditionFailure("An unavailable file must fail without an empty archive entry")
        } catch NagramiXTransferError.missingMedia {
            precondition(account.fetched.last == "40")
        }
        print("PASS: cached assets, stock pattern resolution by slug, cloud sound bytes and failed downloads")
    }

    static func validateSoundExport() async throws {
        let shared = ResourceBox()
        let account = ResourceBox()
        let process = UUID(), batch = UUID()
        var journal = NagramiXBackupRingtoneJournal()
        journal.begin(batch, process: process)
        journal.record(90, batch: batch, existed: false)
        let postbox = Postbox(journal, process: process)
        let network = Network([20, 40, 90])
        let peers = RingtonePeerEngine(account: (postbox, network))
        let probe = Self(context: (SharedContext(accountManager: MediaAccess(resources: shared)), MediaAccess(resources: account, ringtonePeers: peers)))
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: directory) }
        let files = NagramiXTransferFiles(directory: directory)
        let photo = Data([91, 82, 73])
        let photoName = try files.add(photo)
        let cached = NotificationSoundList(sounds: [
            .init(file: .init(fileId: .init(id: 20), resource: CloudDocumentMediaResource(21))),
            .init(file: .init(fileId: .init(id: 40), resource: CloudDocumentMediaResource(41))),
        ])
        let sound1 = Data([20])
        let sound2 = Data([40])
        account.files["21"] = sound1
        account.serverFiles = ["20": sound1, "40": sound2]
        var settings = GlobalNotificationSettingsSet()
        settings.privateChats.sound = .cloud(fileId: 20)
        settings.reactionSettings.sound = .cloud(fileId: 40)
        settings.channels.storySettings.sound = .none

        do {
            _ = try await probe.prepareSoundsForExport(settings, cached: cached, files: files)
            preconditionFailure("No authoritative list is available to repair a failed download")
        } catch NagramiXTransferError.missingMedia {
            precondition(Set(files.files.keys) == [photoName] && account.fetched == ["41"])
            let preserved = try Data(contentsOf: files.files[photoName]!)
            precondition(preserved == photo)
        }
        network.listed = true
        account.fetched = []
        let (resolved, library) = try await probe.prepareSoundsForExport(settings, cached: cached, files: files)
        precondition(resolved.privateChats.sound == settings.privateChats.sound && resolved.reactionSettings.sound == settings.reactionSettings.sound)
        precondition(account.fetched == ["41", "20", "40"] && library.map(\.id) == [20, 40])
        precondition(files.files.count == 3 && network.listRequests == 2)

        let sounds = NagramiXTransferSounds(global: resolved, inApp: .init(), library: library)
        let manifest = NagramiXTransferManifest(created: Date(), account: 1, sections: [
            "wallpapers": .init(preferences: [:], payload: nil, files: [photoName]),
            "notifications": .init(preferences: [:], payload: try JSONEncoder().encode(sounds), files: library.map(\.file)),
        ])
        let destination = directory.appendingPathComponent(manifest.filename)
        try NagramiXSettingsArchive.write(manifest, files: files.files, to: destination)
        let copy = try NagramiXSettingsArchive.read(destination)
        let restored = try JSONDecoder().decode(NagramiXTransferSounds.self, from: copy.manifest.sections["notifications"]!.payload!)
        let copied = try restored.library.map { try copy.file($0.file) }
        let copiedPhoto = try copy.file(photoName)
        precondition(copied == [sound1, sound2] && copiedPhoto == photo)
        precondition(restored.global.reactionSettings.sound == .cloud(fileId: 40))

        try files.discardAssets(startingAt: 1)
        network.ids = [20, 90]
        let (updated, remaining) = try await probe.prepareSoundsForExport(settings, cached: cached, files: files)
        precondition(updated.privateChats.sound == .cloud(fileId: 20) && updated.channels.storySettings.sound == .none)
        precondition(updated.reactionSettings.sound == defaultCloudPeerNotificationSound && remaining.map(\.id) == [20])
        precondition(network.listRequests == 3 && files.files.count == 2 && postbox.journal.uncommittedFiles == [90])

        try files.discardAssets(startingAt: 1)
        let cold = try await probe.prepareSoundsForExport(settings, cached: nil, files: files)
        precondition(cold.1.map(\.id) == [20] && network.listRequests == 4)
        try files.discardAssets(startingAt: 1)
        let current = NotificationSoundList(sounds: [.init(file: .init(fileId: .init(id: 20), resource: CloudDocumentMediaResource(20)))])
        let offline = try await probe.prepareSoundsForExport(updated, cached: current, files: files)
        precondition(offline.1.map(\.id) == [20] && network.listRequests == 4)
        try files.discardAssets(startingAt: 1)
        network.ids = [40]
        account.files["40"] = nil
        account.serverFiles["40"] = nil
        do {
            _ = try await probe.prepareSoundsForExport(settings, cached: nil, files: files)
            preconditionFailure("A sound still in the server list must never be silently discarded")
        } catch NagramiXTransferError.missingMedia {
            precondition(Set(files.files.keys) == [photoName] && network.listRequests == 5)
        }
        network.ids = []
        let empty = try await probe.prepareSoundsForExport(settings, cached: nil, files: files)
        precondition(empty.0.privateChats.sound == defaultCloudPeerNotificationSound)
        precondition(empty.0.reactionSettings.sound == defaultCloudPeerNotificationSound)
        precondition(empty.1.isEmpty && Set(files.files.keys) == [photoName] && network.listRequests == 6)
        print("PASS: stale ringtone refresh, deleted ringtone fallback, untouched media, cold and offline cache, failed downloads, and ZIP round-trip")
    }

    static func validateStockWallpaper() async throws {
        let shared = ResourceBox()
        let account = ResourceBox()
        let probe = Self(context: (SharedContext(accountManager: MediaAccess(resources: shared)), MediaAccess(resources: account)))
        let stock = BuiltinWallpaperData.default
        let settings = WallpaperSettings(colors: [0x225577, 0x112233], intensity: -34)
        let wallpaper = defaultBuiltinWallpaper(data: stock, colors: []).withUpdatedSettings(settings)
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: directory) }

        let files = NagramiXTransferFiles(directory: directory)
        let photo = Data([91, 82, 73])
        shared.files["88"] = photo
        let theme = PresentationThemeSettings(themeSpecificChatWallpapers: [3: .image([.init(resource: CloudDocumentMediaResource(88))], settings)])
        let snapshot = try await probe.snapshotWallpapers(theme, presentation: .init(chatWallpaper: wallpaper), files: files)
        precondition(snapshot.usesStockPattern && files.files.count == 1 && account.fetched.isEmpty)
        let payload = try JSONEncoder().encode(snapshot)
        let manifest = NagramiXTransferManifest(version: NagramiXTransferManifest.stockWallpaperVersion, created: Date(), account: 1,
            sections: [NagramiXTransferSection.wallpapers.rawValue: .init(preferences: [:], payload: payload, files: ["asset-0"])])
        let destination = directory.appendingPathComponent(manifest.filename)
        try NagramiXSettingsArchive.write(manifest, files: files.files, to: destination)
        let copy = try NagramiXSettingsArchive.read(destination)
        let restored = try JSONDecoder().decode(NagramiXTransferWallpapers.self, from: copy.manifest.sections["wallpapers"]!.payload!)
        guard case let .stockPattern(id, slug, options) = restored.active,
              case let .file(native)? = nagramiXSettingsTransferStockWallpaper(id: id, slug: slug, settings: options),
              case let .photo(name, _)? = restored.originals[3] else {
            preconditionFailure("A cold stock wallpaper and a local photo must both round-trip")
        }
        let copiedPhoto = try copy.file(name)
        precondition(native.file.fileId == stock.fileId && native.settings == settings && copiedPhoto == photo)
        precondition(nagramiXSettingsTransferStockWallpaper(id: id, slug: "unknown", settings: options) == nil)
        precondition(nagramiXSettingsTransferStockWallpaper(id: id + 1, slug: slug, settings: options) == nil)

        shared.files[stock.slug] = Data([1, 2, 3])
        let cachedFiles = NagramiXTransferFiles(directory: directory)
        let cached = try await probe.snapshotWallpapers(.init(themeSpecificChatWallpapers: [:]),
            presentation: .init(chatWallpaper: wallpaper), files: cachedFiles)
        guard case .pattern = cached.active else { preconditionFailure("Keep cached pattern bytes in the original ZIP format") }
        precondition(!cached.usesStockPattern && cachedFiles.files.count == 1 && account.fetched.isEmpty)
        print("PASS: cold stock wallpaper and photo round-trip, rejected unknown pattern, cached stock bytes stay portable")
    }
}

// TRANSFER_DOWNLOAD_REFERENCE

@main
struct NagramiXBackupRingtoneServerTests {
    static func main() async throws {
        let process = UUID(), batch = UUID()
        var journal = NagramiXBackupRingtoneJournal()
        journal.begin(batch, process: process)
        journal.record(100, batch: batch, existed: true)
        journal.record(101, batch: batch, existed: false)
        journal.record(102, batch: batch, existed: false)
        journal.record(103, batch: batch, existed: false)
        journal.abort(batch)
        let postbox = Postbox(journal, process: process)
        let network = Network([100, 101, 102, 200])
        func undo() {
            var completed = false
            let _ = nagramiXUndoBackupRingtones(postbox: postbox, network: network,
                pending: postbox.journal.pending(process: process)).start(completed: { completed = true })
            precondition(completed)
        }

        undo()
        precondition(network.attempts.isEmpty)
        precondition(postbox.journal.pending(process: process) == [101, 102, 103])

        // One undo request fails. An already absent sound is acknowledged,
        // and the rest of the batch is still processed.
        network.listed = true
        network.failures = [101]
        undo()
        precondition(network.attempts == [101, 102])
        precondition(network.ids == [100, 101, 200])
        precondition(postbox.journal.pending(process: process) == [101])

        network.failures = []
        undo()
        precondition(network.attempts == [101, 102, 101])
        precondition(network.ids == [100, 200])
        precondition(postbox.journal.uncommittedFiles.isEmpty)
        print("PASS: confirmed remote deletions, unavailable server, a failed delete, and retry without touching existing sounds")

        let peers = RingtonePeerEngine(account: (postbox, network))
        func transferLists() -> [[Int64]?] {
            var lists: [[Int64]?] = []
            let _ = peers.nagramiXSettingsTransferRingtoneList().start(next: {
                lists.append($0?.sounds.map(\.file.fileId.id))
            })
            return lists
        }

        network.listed = false
        precondition(transferLists() == [nil] && network.refreshes == 1)
        network.listed = true
        precondition(transferLists() == [[100, 200]] && network.refreshes == 2)
        precondition(transferLists() == [[100, 200]] && network.refreshes == 2)
        network.cachedList = nil
        network.ids = []
        precondition(transferLists() == [[]] && network.refreshes == 3)
        print("PASS: ringtone transfer reads the published cache even while prefetch is blocked")
        try await TransferResourceProbe.validate()
        try await TransferResourceProbe.validateStockWallpaper()
        try await TransferResourceProbe.validateSoundExport()
        precondition(nagramiXSettingsTransferErrorParagraphs("Файл не готов. Возможно, нет места.") == "Файл не готов.\nВозможно, нет места.")
        precondition(nagramiXSettingsTransferErrorParagraphs("文件不可用。请重试。") == "文件不可用。\n请重试。")
        precondition(nagramiXSettingsTransferErrorParagraphs("1.2 MB.\nTry again.") == "1.2 MB.\nTry again.")
        print("PASS: error messages keep sentence boundaries and existing newlines")
    }
}
