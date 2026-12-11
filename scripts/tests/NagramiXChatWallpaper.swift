import Foundation

private let wallpaperTestDirectory = FileManager.default.temporaryDirectory
    .appendingPathComponent("wallpaper-test-" + UUID().uuidString, isDirectory: true)

/* SETTINGS */

private final class PreviewPlayer {
    var position = 12.5
    var isPlaying = true

    func pause() { self.isPlaying = false }
    func play() { self.isPlaying = true }
}

private final class PreviewPlayback {
    var player: PreviewPlayer?
    private var videoPaused = false
    var videoSeekInProgress = false

    /* PLAYBACK */

    func finishSeek() {
        self.videoSeekInProgress = false
        self.updateVideoPlayback()
    }
}

@main struct ChatWallpaperChecks {
    static func main() throws {
        let files = FileManager.default
        let suite = "NagramiX.ChatWallpaper.tests." + UUID().uuidString
        let defaults = UserDefaults(suiteName: suite)!
        defer {
            defaults.removePersistentDomain(forName: suite)
            try? files.removeItem(at: wallpaperTestDirectory)
        }

        func configuration() -> NagramiXChatWallpaperConfiguration {
            return NagramiXChatWallpaperSettings.configuration(in: UserDefaults(suiteName: suite)!)
        }

        func staged(_ ext: String, poster: Bool = false) throws -> (NagramiXChatWallpaperMedia, URL) {
            let media = NagramiXChatWallpaperMedia(fileExtension: ext)
            let directory = wallpaperTestDirectory.appendingPathComponent("staged-" + media.id.uuidString)
            try files.createDirectory(at: directory, withIntermediateDirectories: true)
            try Data([1, 2, 3]).write(to: media.file(in: directory))
            if poster {
                try Data([4, 5, 6]).write(to: media.poster(in: directory))
            }
            return (media, directory)
        }

        precondition(configuration().visibleSelection == nil)
        NagramiXChatWallpaperSettings.setEnabled(true, in: defaults)
        precondition(configuration().visibleSelection?.mode == .gradient)

        let (photo, photoStage) = try staged("jpg")
        try NagramiXChatWallpaperSettings.apply(mode: .parallax, imported: photo, staging: photoStage, in: defaults)
        precondition(configuration().visibleSelection?.media == photo)
        precondition(!files.fileExists(atPath: photoStage.path))
        precondition(files.fileExists(atPath: photo.file(in: NagramiXChatWallpaperSettings.directory(for: photo)).path))

        let (broken, brokenStage) = try staged("mov")
        do {
            try NagramiXChatWallpaperSettings.apply(mode: .video, imported: broken, staging: brokenStage, in: defaults)
            preconditionFailure("A video without a poster was accepted")
        } catch {
            precondition(configuration().visibleSelection?.media == photo)
            precondition(files.fileExists(atPath: brokenStage.path))
        }

        let (video, videoStage) = try staged("mov", poster: true)
        try NagramiXChatWallpaperSettings.apply(mode: .video, imported: video, staging: videoStage, in: defaults)
        precondition(configuration().selection.photo == photo)
        precondition(configuration().visibleSelection?.media == video)
        NagramiXChatWallpaperSettings.setEnabled(false, in: defaults)
        precondition(configuration().visibleSelection == nil)
        precondition(configuration().selection.video == video)
        NagramiXChatWallpaperSettings.setEnabled(true, in: defaults)
        precondition(configuration().visibleSelection?.media == video)

        try NagramiXChatWallpaperSettings.apply(mode: .gradient, imported: nil, staging: nil, in: defaults)
        precondition(configuration().visibleSelection?.mode == .gradient)
        try NagramiXChatWallpaperSettings.apply(mode: .video, imported: nil, staging: nil, in: defaults)
        precondition(configuration().visibleSelection?.media == video)

        let (replacement, replacementStage) = try staged("mov", poster: true)
        try NagramiXChatWallpaperSettings.apply(mode: .video, imported: replacement, staging: replacementStage, in: defaults)
        precondition(configuration().visibleSelection?.media == replacement)
        precondition(!files.fileExists(atPath: NagramiXChatWallpaperSettings.directory(for: video).path))
        precondition(files.fileExists(atPath: NagramiXChatWallpaperSettings.directory(for: photo).path))
        precondition(NagramiXChatWallpaperMedia(fileExtension: "../outside").file(in: wallpaperTestDirectory).lastPathComponent == "wallpaper.mov")
        print("Wallpaper defaults, three modes, saved imports, cancellation, failure and replacement verified")

        let preview = PreviewPlayback()
        let player = PreviewPlayer()
        preview.player = player
        preview.setVideoPaused(true)
        precondition(preview.player === player && !player.isPlaying && player.position == 12.5)
        preview.setVideoPaused(false)
        precondition(preview.player === player && player.isPlaying && player.position == 12.5)

        preview.setVideoPaused(true)
        preview.videoSeekInProgress = true
        preview.setVideoPaused(false)
        precondition(!player.isPlaying)
        preview.setVideoPaused(true)
        preview.finishSeek()
        precondition(!player.isPlaying)
        preview.setVideoPaused(false)
        precondition(player.isPlaying)
        print("Wallpaper preview pauses and resumes the same player and honors pause after a seek")
    }
}
