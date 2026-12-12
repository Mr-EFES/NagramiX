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
        let key = "nagramix.chats.animatedWallpaper"
        defer {
            defaults.removePersistentDomain(forName: suite)
            try? files.removeItem(at: wallpaperTestDirectory)
        }

        func configuration() -> NagramiXChatWallpaperConfiguration {
            return NagramiXChatWallpaperSettings.configuration(in: UserDefaults(suiteName: suite)!)
        }

        func staging(_ video: NagramiXChatVideoWallpaper, poster: Bool = true) throws -> URL {
            let directory = wallpaperTestDirectory.appendingPathComponent("staged-" + video.id.uuidString)
            try files.createDirectory(at: directory, withIntermediateDirectories: true)
            try Data([1]).write(to: video.file(in: directory))
            if poster { try Data([2]).write(to: video.poster(in: directory)) }
            return directory
        }

        precondition(configuration().enabled && configuration().visibleVideo == nil)
        let legacyId = UUID()
        let legacyData = """
        {"enabled":false,"selection":{"mode":"video","video":{"id":"\(legacyId.uuidString)","fileExtension":"mov"}}}
        """
        defaults.set(Data(legacyData.utf8), forKey: key)
        precondition(!configuration().enabled && configuration().visibleVideo == nil && configuration().video?.id == legacyId)
        NagramiXChatWallpaperSettings.setEnabled(true, in: defaults)
        precondition(configuration().visibleVideo?.id == legacyId)
        defaults.set(Data(#"{"enabled":true,"selection":{"mode":"parallax"}}"#.utf8), forKey: key)
        precondition(configuration().enabled && configuration().visibleVideo == nil)
        defaults.set(Data(#"{"enabled":true,"selection":{"mode":"gradient"}}"#.utf8), forKey: key)
        precondition(configuration().visibleVideo == nil)

        let video = NagramiXChatVideoWallpaper(blurred: true, dimming: 0.41)
        let stage = try staging(video)
        precondition(configuration().visibleVideo == nil)
        try NagramiXChatWallpaperSettings.apply(video: video, staging: stage, in: defaults)
        precondition(configuration().visibleVideo == video && !files.fileExists(atPath: stage.path))
        precondition(files.fileExists(atPath: video.poster(in: NagramiXChatWallpaperSettings.directory(for: video)).path))

        let broken = NagramiXChatVideoWallpaper()
        let brokenStage = try staging(broken, poster: false)
        do {
            try NagramiXChatWallpaperSettings.apply(video: broken, staging: brokenStage, in: defaults)
            preconditionFailure("Accepted a video without its poster")
        } catch {
            precondition(configuration().visibleVideo == video && files.fileExists(atPath: brokenStage.path))
        }

        NagramiXChatWallpaperSettings.setEnabled(false, in: defaults)
        precondition(!configuration().enabled && configuration().video == video && configuration().visibleVideo == nil)
        let replacement = NagramiXChatVideoWallpaper(dimming: 0.0)
        let replacementStage = try staging(replacement)
        do {
            try NagramiXChatWallpaperSettings.apply(video: replacement, staging: replacementStage, in: defaults)
            preconditionFailure("Applied video with the toggle disabled")
        } catch {
            precondition(configuration().video == video && files.fileExists(atPath: replacementStage.path))
        }
        NagramiXChatWallpaperSettings.setEnabled(true, in: defaults)
        try NagramiXChatWallpaperSettings.apply(video: replacement, staging: replacementStage, in: defaults)
        precondition(configuration().visibleVideo == replacement)
        precondition(!files.fileExists(atPath: NagramiXChatWallpaperSettings.directory(for: video).path))
        NagramiXChatWallpaperSettings.clearVideo(ifCurrent: video.id, in: defaults)
        precondition(configuration().visibleVideo == replacement)
        NagramiXChatWallpaperSettings.clearVideo(ifCurrent: replacement.id, in: defaults)
        precondition(configuration().enabled && configuration().video == nil)
        precondition(!files.fileExists(atPath: NagramiXChatWallpaperSettings.directory(for: replacement).path))
        print("Fresh ON, legacy migration, OFF, draft effects, replacement and conditional native reset passed")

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
        print("Pause and resume retain the same video and respect seek completion")
    }
}
