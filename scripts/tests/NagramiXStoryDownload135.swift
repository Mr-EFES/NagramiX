// Model the cache and PhotoKit at their public boundaries. The save operation,
// queues of callbacks, and real temporary files exercise cancellation and retry.
extension EngineMediaResource.ResourceData {
    func export(to destination: String) -> Bool {
        guard let stored = FileManager.default.contents(atPath: self.path) else { return false }
        let bytes = stored.starts(with: [0x00, 0x54, 0x47]) ? Data(stored.dropFirst(3).map { $0 ^ 0xa5 }) : stored
        return FileManager.default.createFile(atPath: destination, contents: bytes)
    }
}

private enum PhotoStatus { case notDetermined, denied, restricted, authorized, limited }
private enum PhotoLevel { case addOnly }
extension PHPhotoLibrary {
    fileprivate static var status: PhotoStatus = .notDetermined
    fileprivate static func requestAuthorization(for level: PhotoLevel, handler: (PhotoStatus) -> Void) {
        handler(status)
    }
}

private func permission(_ mediaLibrarySubject: MediaAccess, continueWithValue: @escaping (Bool) -> Void) {
    // PHOTO_ACCESS_BRANCH
}

private struct Viewer {
    enum Media { case image(TelegramMediaImage), file(TelegramMediaFile), liveStream }
    struct Story { let isForwardingDisabled: Bool; let media: Media }
    struct Item { let storyItem: Story }
    struct Slice { let item: Item }
    struct Component { let slice: Slice }
    let component: Component?
    // DOWNLOAD_ELIGIBILITY
    func canDownload() -> Bool { self.nagramiXCanDownloadStory }
}

@main private enum StorySaveTests {
    final class Result {
        var commits = 0
        var completed = false
        var error: NagramiXStorySaveError?
    }

    static func main() throws {
        let preference = "nagramix.stories.download"
        let previous = UserDefaults.standard.object(forKey: preference)
        defer { UserDefaults.standard.set(previous, forKey: preference) }
        UserDefaults.standard.removeObject(forKey: preference)
        precondition(!NagramiXStoryDownloadSettings.enabled)
        for enabled in [true, false, true] {
            NagramiXStoryDownloadSettings.setEnabled(enabled)
            for (media, supported) in [(Viewer.Media.image(TelegramMediaImage()), true),
                                       (.file(TelegramMediaFile()), true), (.image(TelegramMediaImage(false)), false),
                                       (.file(TelegramMediaFile(false)), false), (.liveStream, false)] {
                for restricted in [true, false] {
                    let story = Viewer.Story(isForwardingDisabled: restricted, media: media)
                    let viewer = Viewer(component: .init(slice: .init(item: .init(storyItem: story))))
                    precondition(viewer.canDownload() == (enabled && supported && !restricted))
                }
            }
        }
        for status in [PhotoStatus.denied, .authorized, .limited, .restricted, .notDetermined, .authorized] {
            var allowed: Bool?
            PHPhotoLibrary.status = status
            permission(.addOnly) { allowed = $0 }
            precondition(allowed == (status == .authorized || status == .limited))
        }

        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: folder) }
        let cache = folder.appendingPathComponent("media")
        let context = AccountContext()
        context.engine.resources.path = cache.path
        func start(_ media: Any) -> (Disposable, Result) {
            let result = Result()
            let task = nagramiXPerformStorySave(context: context, userLocation: .peer(2),
                mediaReference: .init(media: media), beginCommit: { result.commits += 1 })
                .start(error: { result.error = $0 }, completed: { result.completed = true })
            precondition(DeviceAccess.requested == .addOnly)
            return (task, result)
        }

        for isPhoto in [true, false] {
            // A 2 × 2 JPEG and the existing short H.264 fixture.
            let bytes = isPhoto ? Data(base64Encoded: "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/wAALCAACAAIBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAAAP/EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AP//Z")! : Data(base64Encoded: "MP4_FIXTURE")!
            let media: Any = isPhoto ? TelegramMediaImage() as Any : TelegramMediaFile()
            for wrapped in [true, false] {
                let storage = wrapped ? Data([0x00, 0x54, 0x47] + bytes.map { $0 ^ 0xa5 }) : bytes
                try storage.write(to: cache)
                let (task, result) = start(media)
                Queue.drain()
                precondition(result.commits == 1 && !result.completed && result.error == nil)
                let (kind, saved) = PHAssetCreationRequest.resource!
                precondition(kind == (isPhoto ? .photo : .video))
                try FileManager.default.removeItem(at: cache)
                let savedBytes = try Data(contentsOf: saved)
                precondition(savedBytes == bytes)
                PHPhotoLibrary.shared().finish(true)
                precondition(!FileManager.default.fileExists(atPath: saved.path) && result.completed && result.error == nil)
                task.dispose()
            }
        }

        DeviceAccess.allowed = false
        let (denied, result) = start(TelegramMediaImage())
        precondition(result.error == .permissionDenied && result.commits == 0 && !result.completed)
        denied.dispose()
        DeviceAccess.allowed = true

        let (missing, missingResult) = start(TelegramMediaImage())
        Queue.drain()
        precondition(missingResult.error == .unavailable && !missingResult.completed && missingResult.commits == 0)
        missing.dispose()

        context.engine.resources.deferData = true
        let (empty, emptyResult) = start(TelegramMediaImage())
        context.engine.resources.dataSubscriber?.putCompletion()
        precondition(emptyResult.error == .unavailable && !emptyResult.completed && emptyResult.commits == 0)
        empty.dispose()

        let (cancelled, cancelledResult) = start(TelegramMediaFile())
        cancelled.dispose()
        context.engine.resources.emitData()
        Queue.drain()
        precondition(cancelledResult.commits == 0 && !cancelledResult.completed && cancelledResult.error == nil)

        context.engine.resources.deferData = false
        try Data([1]).write(to: cache)
        let (failed, failedResult) = start(TelegramMediaFile())
        Queue.drain()
        PHPhotoLibrary.shared().finish(false)
        precondition(failedResult.error == .library && !failedResult.completed)
        failed.dispose()
        let (retry, retryResult) = start(TelegramMediaFile())
        Queue.drain()
        PHPhotoLibrary.shared().finish(true)
        precondition(retryResult.completed && retryResult.commits == 1 && retryResult.error == nil)
        retry.dispose()
        print("PASS story photo/video export, add-only permission changes, cancellation, failure and retry")
    }
}
