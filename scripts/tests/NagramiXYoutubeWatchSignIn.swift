@main private enum YoutubeGalleryTests {
    static func main() {
        let builder = extractYoutubeVideoIdAndTimestamp(url: "https://youtu.be/b_uhOUMfp3k?si=example")!
        let gta = extractYoutubeVideoIdAndTimestamp(url: "https://youtube.com/watch?v=jNNCy9yE1HU")!
        precondition(builder.0 == "b_uhOUMfp3k" && gta.0 == "jNNCy9yE1HU")
        for event in ["signInRequired", "pageError"] {
            for hasVideoElement in [false, true] {
                let player = YoutubeEmbedImplementation(videoId: builder.0)
                var status: MediaPlayerStatus?
                var pages = 0
                player.openWatchPage = { id, _ in precondition(id == builder.0); pages += 1 }
                let web = WKWebView()
                player.setup(web, userContentController: WKUserContentController(), evaluateJavaScript: { _, _ in },
                             updateStatus: { status = $0 }, onPlaybackStarted: {})
                player.play()
                player.startupFailed()
                if hasVideoElement { player.watchEvent("ready", position: 0, duration: 0, revision: 0, canUsePiP: false) }
                precondition(player.availability == .watchLoading && player.availability.showsPoster)
                player.watchEvent(event, position: 0, duration: 0, revision: 0, canUsePiP: false)
                player.watchEvent("ready", position: 0, duration: 90, revision: 0, canUsePiP: true)
                player.play()
                player.pause()
                DispatchQueue.main.expire()
                precondition(!web.html.isEmpty)
                precondition(pages == 1 && player.availability == (event == "signInRequired" ? .signInRequired : .unavailable))
                precondition(player.availability.requiresExternalPlayback && player.availability.showsPoster)
                precondition(!player.availability.canPlayInPiP && !player.wantsPlayingPictureInPicture && status?.soundEnabled == false)
            }
        }

        for allowsPiP in [false, true] {
            let fallback = YoutubeEmbedImplementation(videoId: builder.0)
            var revision = 0
            fallback.sendWatchCommand = { _, _, value in revision = value }
            fallback.play()
            fallback.startupFailed()
            fallback.watchEvent("ready", position: 0, duration: 90, revision: 0, canUsePiP: allowsPiP)
            fallback.watchEvent("gesture", position: 0, duration: 90, revision: revision, canUsePiP: allowsPiP)
            precondition(fallback.availability.showsWatchControls && !fallback.availability.showsPoster)
            fallback.play()
            for position in [0.0, 0.3] {
                fallback.watchEvent("playing", position: position, duration: 90, revision: revision, canUsePiP: allowsPiP)
            }
            precondition(fallback.availability.isWatchPage && !fallback.availability.showsWatchControls)
            precondition(fallback.availability.hasPlayableVideo && fallback.availability.canPlayInPiP == allowsPiP)
            fallback.pause()
            fallback.seek(timestamp: 12)
            fallback.play()
            precondition(fallback.wantsPlayingPictureInPicture)
        }

        let player = YoutubeEmbedImplementation(videoId: gta.0)
        let web = WKWebView()
        player.openWatchPage = { _, _ in preconditionFailure("Playable embed unexpectedly left the gallery") }
        var started = 0
        player.setup(web, userContentController: WKUserContentController(), evaluateJavaScript: { _, _ in },
                     updateStatus: { _ in }, onPlaybackStarted: { started += 1 })
        let document = web.html.components(separatedBy: "window.nagramiXYoutubeDocument = \"")[1].components(separatedBy: "\"")[0]
        player.play()
        player.callback(url: URL(string: "embed://onReady?document=\(document)")!)
        for position in [0, 1] {
            player.callback(url: URL(string: "embed://onState?document=\(document)&transport=1&playback=1&duration=90&position=\(position)")!)
        }
        DispatchQueue.main.expire()
        precondition(started == 1 && player.availability == .playable && player.availability.canPlayInPiP)
        precondition(!player.availability.showsPoster && !player.availability.requiresExternalPlayback)
        print("Verified playable embed, PiP availability, poster and sign-in handoff from both reported URL formats")
    }
}
