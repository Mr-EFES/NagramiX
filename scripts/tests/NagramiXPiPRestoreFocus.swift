func checkRestoredFocus() {
    for embedded in [false, true] {
        let first = GalleryLifecycleBoundary()
        first.item!.embedded = embedded
        first.pictureInPictureButtonPressed()
        finish(first)
        let second = first.anotherVideo(embedded: false)
        let video = second.videoNode!
        check(second.nagramiXStartAlongsidePiP(video, seek: .none), "prepare second gallery")
        second.deliver(.playing, sound: false)
        check(first.nagramiXAwaitingPause, "first yields before restore")
        let pauses = video.pauses
        first.expandPIP()
        DispatchQueue.main.run()
        check(video.pauses == pauses + 1, "successful restore pauses the covered video")
        first.acknowledgeClose()
        advance(0.1)
        first.isPaused = true
        first.installControls()
        let player = first.videoNode!
        let plays = player.plays
        first.footerContentNode.playbackControl?()
        check((embedded ? player.plays == plays + 1 : player.audible) && !first.nagramiXAwaitingPause,
              "restored Play resumes first")
        second.isPaused = true
        second.installControls()
        second.footerContentNode.playbackControl?()
        check(video.audible && !second.nagramiXAwaitingPause, "second can accept Play again")
        second.pictureInPictureButtonPressed()
        finish(second)
        check(second.context.sharedContext.mediaManager.currentPictureInPictureNode === second,
              "second can enter PiP with its own player")
        second.acknowledgeClose()
    }
    let first = GalleryLifecycleBoundary()
    first.pictureInPictureButtonPressed()
    finish(first)
    let other = first.anotherVideo(embedded: false)
    _ = other.nagramiXStartAlongsidePiP(other.videoNode!, seek: .none)
    let pauseOnSuccess = first.nagramiXPauseAfterRestore()
    other.videoNode = UniversalVideoNode()
    pauseOnSuccess?()
    check(other.videoNode!.pauses == 0, "late restore must not pause a recycled source")
    first.acknowledgeClose()
}
