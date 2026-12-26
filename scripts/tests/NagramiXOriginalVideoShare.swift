// Host stand-ins end at the share provider, AVFoundation track and Telegram upload API.
// The file handed to the uploader and its attributes come from the production code.
private struct AVURLAsset {
    struct Duration { let seconds: Double }
    let url: URL
    var originalSize = CGSize(width: 96, height: 64)
    var duration = Duration(seconds: 0.5)
    enum KeyStatus { case loaded, failed }
    var failedKey: String?
    var isPlayable = true
    func loadValuesAsynchronously(forKeys keys: [String], completionHandler: @escaping () -> Void) {
        precondition(Set(keys) == Set(["tracks", "duration", "playable"]))
        completionHandler()
    }
    func statusOfValue(forKey key: String, error: UnsafeMutablePointer<NSError?>?) -> KeyStatus {
        return key == failedKey ? .failed : .loaded
    }
}
private enum PreparedShareItemError { case generic }
private struct Postbox {}
private struct Network {}
private typealias PeerId = Int64
private enum StandaloneUploadMediaError { case generic }
private struct StandaloneUploadMediaEvent {
    let path: String
    let bytes: Data
    let mime: String
    let attributes: [TelegramMediaFileAttribute]
}
private enum UploadSource { case tempFile(EngineTempBox.File) }
private func standaloneUploadedFile(postbox: Postbox, network: Network, peerId: PeerId, text: String,
                                   source: UploadSource, thumbnailData: Data?, mimeType: String,
                                   attributes: [TelegramMediaFileAttribute], hintFileIsLarge: Bool) -> Signal<StandaloneUploadMediaEvent, StandaloneUploadMediaError> {
    guard case let .tempFile(file) = source, let bytes = try? Data(contentsOf: URL(fileURLWithPath: file.path)) else { return .fail(.generic) }
    return .single(.init(path: file.path, bytes: bytes, mime: mimeType, attributes: attributes))
}

private func checkShareMovie(url: URL, bytes: Data, mime: String) {
    let done = DispatchSemaphore(value: 0)
    var upload: StandaloneUploadMediaEvent?
    let disposable = originalShareVideoUpload(postbox: Postbox(), network: Network(), peerId: 1, asset: .init(url: url), thumbnailData: nil)
        .start(next: { upload = $0 }, error: { _ in done.signal() }, completed: { done.signal() })
    precondition(done.wait(timeout: .now() + 5) == .success)
    guard let upload else { fatalError("missing original share upload") }
    precondition(upload.bytes == bytes && upload.mime == mime)
    precondition(upload.attributes.contains { attribute in
        guard case let .Video(duration, size, _, _, _, _) = attribute else { return false }
        return duration == 0.5 && size.width == 96 && size.height == 64
    })
    precondition(upload.attributes.contains { attribute in
        guard case let .FileName(name) = attribute else { return false }
        return name.hasSuffix(mime == "video/mp4" ? ".mp4" : ".mov")
    })
    disposable.dispose()
}

private func checkOriginalCaptureAndShare(folder: URL, mp4: Data, mov: Data, check: (Bool, String) -> Void,
                                          wait: (() -> Bool) -> Void, verify: (TelegramMediaFile, Account, Data, Bool) throws -> Void) throws {
    for failedKey: String? in [nil, "tracks", "duration", "playable"] {
        for playable in [true, false] {
            let asset = AVURLAsset(url: folder, failedKey: failedKey, isPlayable: playable)
            var events: [String] = []
            let subscription = loadValues(asset).start(next: { _ in events.append("ready") },
                error: { _ in events.append("error") }, completed: { events.append("completed") })
            check(events == (failedKey == nil && playable ? ["ready", "completed"] : ["error"]), "share asset readiness")
            subscription.dispose()
        }
    }
    var mirror = MediaEditorValues()
    mirror.videoIsMirrored = true
    mirror.cropMirroring = true
    check(nagramiXOriginalVideoPreservesContent(mirror, duration: 0.5), "front-camera preview baseline")
    var edited = mirror
    edited.cropMirroring = false
    check(!nagramiXOriginalVideoPreservesContent(edited, duration: 0.5), "user mirror edit is rendered")
    for (name, bytes, mime) in [("movie.mp4", mp4, "video/mp4"), ("iphone.mov", mov, "video/quicktime")] {
        let recording = folder.appendingPathComponent(name)
        try bytes.write(to: recording)
        let picker = folder.appendingPathComponent("picker.mp4")
        try FileManager.default.createSymbolicLink(at: picker, withDestinationURL: recording)
        checkShareMovie(url: picker, bytes: bytes, mime: mime)
        let item = ChatMediaSendItem(uniqueId: "camera", source: .tempVideo(path: picker.path, dimensions: .init(width: 96, height: 64), duration: 0.5), values: mirror, options: .init())
        let context = AccountContext(), result = GalleryResult()
        let d = chatMediaSendMessages(context: context, items: [item], global: .init(grouping: false), renderer: Renderer()).start(next: result.next)
        wait { result.value != nil }
        try FileManager.default.removeItem(at: picker)
        try FileManager.default.removeItem(at: recording)
        guard let outcome = result.value, outcome.files.count == 1, let file = outcome.files[0] else { fatalError("lost capture after picker dismissal") }
        check(file.mimeType == mime, "real container from camera alias")
        try verify(file, context.account, bytes, false)
        d.dispose()
    }
    let unnamed = folder.appendingPathComponent("provider.tmp")
    try mp4.write(to: unnamed)
    check(nagramiXCameraVideoName(unnamed) == "provider.mp4", "MP4 from a temporary provider URL")
    checkShareMovie(url: unnamed, bytes: mp4, mime: "video/mp4")
    let pasted = folder.appendingPathComponent("paste.mp4")
    try mov.write(to: pasted)
    check(nagramiXCameraVideoName(pasted) == "paste.mov", "QuickTime movie in MP4-named paste buffer")
    checkShareMovie(url: pasted, bytes: mov, mime: "video/quicktime")

    let id = "uncompressed-video-test." + UUID().uuidString
    let suite = UserDefaults(suiteName: "group." + id)!
    defer { suite.removePersistentDomain(forName: "group." + id) }
    check(!NagramiXMediaSettings.sharedOriginalVideos(appGroupIdentifier: "group." + id), "share default is native compression")
    for mode in [false, true, false] {
        suite.set(mode, forKey: "nagramix.videos.original")
        let originalVideos = NagramiXMediaSettings.sharedOriginalVideos(appGroupIdentifier: "group." + id)
        for sendAsInstantRoundVideo in [false, true] {
            for animated in [false, true] {
                let value: [String: Any] = ["isAnimation": animated]
                let usesOriginal = SHARE_ORIGINAL_CONDITION
                check(usesOriginal == (mode && !sendAsInstantRoundVideo && !animated), "share mode change and special formats")
            }
        }
    }
}
