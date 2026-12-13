private let testRoot = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
private let wallpaperFolder = testRoot.appendingPathComponent("wallpapers")

private let actions = Atomic<[String]>(value: [])
private func record(_ action: String) {
    _ = actions.modify { $0 + [action] }
}

enum NagramiXTranscriptionModelStorage {
    case whisper, vosk

    private static let installed = Atomic<[Self: Int64]>(value: [.whisper: 40, .vosk: 55])

    func storedBytes() -> Int64 {
        return Self.installed.with { $0[self] ?? 0 }
    }

    func removeStoredModels() -> Bool {
        record(self == .whisper ? "whisper" : "vosk")
        guard self != .vosk else { return false }
        _ = Self.installed.modify { current in
            var current = current
            current[self] = nil
            return current
        }
        return true
    }
}

final class ArchiveProbe {
    var bytes: Int64 = 20

    func storageBytes() -> Signal<Int64, NoError> { return .single(self.bytes) }

    func clearAllForStorageManagement() -> Signal<Bool, NoError> {
        record("archive")
        self.bytes = 0
        return .single(true)
    }
}

struct StorageUsageStats {
    enum CategoryKey: Hashable { case photos, videos, files, music, stickers, avatars, misc, stories }
}

final class ResourceProbe {
    let media = ValuePromise<Int64>(100)
    let extra = ValuePromise<Int64>(10)
    func storageTotalSize() -> Signal<Int64, NoError> { return self.media.get() }
    func cacheStorageTotalSize() -> Signal<Int64, NoError> { return self.extra.get() }

    func clearStorage(peerId: Int?, categories: [StorageUsageStats.CategoryKey], includeMessages: [Int], excludeMessages: [Int]) -> Signal<Float, NoError> {
        precondition(peerId == nil && includeMessages.isEmpty && excludeMessages.isEmpty)
        precondition(Set(categories) == [.photos, .videos, .files, .music, .stickers, .avatars, .misc, .stories])
        record("cache")
        self.media.set(0)
        self.extra.set(0)
        return .complete()
    }
}

struct AccountContext {
    let account: Account
    let engine = Engine()
    struct Account { let nagramiXMessageArchive = ArchiveProbe() }
    struct Engine { let resources = ResourceProbe() }
}

@main struct StorageManagementChecks {
    static func main() throws {
        defer { try? FileManager.default.removeItem(at: testRoot) }
        let manager = FileManager.default
        let files = testRoot.appendingPathComponent("size")
        let nested = files.appendingPathComponent("nested")
        let other = testRoot.appendingPathComponent("unrelated")
        let externalFolder = testRoot.appendingPathComponent("external")
        try manager.createDirectory(at: nested, withIntermediateDirectories: true)
        try manager.createDirectory(at: externalFolder, withIntermediateDirectories: true)
        try Data(repeating: 1, count: 77).write(to: other)
        try Data(repeating: 1, count: 99).write(to: externalFolder.appendingPathComponent("file"))
        try Data(repeating: 1, count: 2).write(to: files.appendingPathComponent("one"))
        try Data(repeating: 1, count: 3).write(to: nested.appendingPathComponent("two"))
        try manager.createSymbolicLink(at: files.appendingPathComponent("link"), withDestinationURL: other)
        let directoryLink = files.appendingPathComponent("folder-link")
        try manager.createSymbolicLink(at: directoryLink, withDestinationURL: externalFolder)
        let directoryBytes = NagramiXStorageFileSize.bytes(at: files)
        precondition(directoryBytes == 5, "Expected 5 bytes from regular files, got \(directoryBytes)")
        precondition(NagramiXStorageFileSize.bytes(at: files.appendingPathComponent("link")) == 0)
        precondition(NagramiXStorageFileSize.bytes(at: directoryLink) == 0)
        precondition(NagramiXStorageFileSize.bytes(at: other) == 77)
        precondition(NagramiXStorageFileSize.bytes(at: nested) == 3)
        precondition(NagramiXStorageFileSize.bytes(at: files.appendingPathComponent("absent")) == 0)

        func applyVideo(size: Int) throws -> NagramiXChatVideoWallpaper {
            let video = NagramiXChatVideoWallpaper()
            let staging = testRoot.appendingPathComponent(UUID().uuidString)
            try manager.createDirectory(at: staging, withIntermediateDirectories: true)
            try Data(repeating: 1, count: size).write(to: video.file(in: staging))
            try Data([2]).write(to: video.poster(in: staging))
            try NagramiXChatWallpaperSettings.apply(video: video, staging: staging)
            return video
        }
        let video = try applyVideo(size: 19)
        defer { _ = NagramiXChatWallpaperSettings.clearVideo(ifCurrent: NagramiXChatWallpaperSettings.configuration().video?.id) }
        let context = AccountContext(account: .init())
        let storage = NagramiXStorageManager(context: context)
        var snapshot: NagramiXStorageSnapshot?
        let disposable = (storage.snapshots |> deliverOnMainQueue).start(next: { snapshot = $0 })
        defer { disposable.dispose() }
        func wait(_ condition: () -> Bool) {
            let deadline = Date().addingTimeInterval(5)
            while !condition() && Date() < deadline {
                RunLoop.current.run(until: Date().addingTimeInterval(0.01))
            }
            precondition(condition())
        }

        storage.reload()
        wait { snapshot != nil }
        precondition(snapshot?.total == 245)
        precondition(snapshot?.bytes(for: [.videoWallpaper, .mediaCache]) == 130)
        precondition(abs((snapshot?.portion(for: .mediaCache) ?? 0) - 110.0 / 245.0) < 0.0001)
        precondition(snapshot?.wallpaperId == video.id)

        let newer = try applyVideo(size: 23)
        var failure: Set<NagramiXStorageCategory>?
        storage.clean([.videoWallpaper, .mediaCache, .vosk], wallpaperId: video.id) { failure = $0 }
        storage.clean([.archive], wallpaperId: nil) { _ in preconditionFailure("concurrent cleanup ran") }
        wait { failure != nil }
        precondition(failure == [.videoWallpaper, .vosk])
        precondition(snapshot?.total == 139)
        precondition(context.account.nagramiXMessageArchive.bytes == 20)
        precondition(NagramiXChatWallpaperSettings.configuration().video?.id == newer.id)
        precondition(actions.with { $0 } == ["vosk", "cache"])

        failure = nil
        storage.clean([.archive, .videoWallpaper, .whisper], wallpaperId: newer.id) { failure = $0 }
        wait { failure != nil }
        precondition(failure?.isEmpty == true)
        precondition(snapshot?.total == 55 && snapshot?.wallpaperId == nil)
        precondition(!manager.fileExists(atPath: NagramiXChatWallpaperSettings.directory(for: newer).path))
        precondition(actions.with { $0 } == ["vosk", "cache", "whisper", "archive"])
        print("18 storage management checks")
    }
}
