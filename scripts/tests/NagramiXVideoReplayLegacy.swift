import Foundation
@main struct LegacyReplayTests {
    static func main() {
        for sound in [false, true] {
            for finished in [false, true] {
                let core = Core()
                core.enableSound = sound
                core.stoppedAtEnd = finished
                core.state = .paused(MediaPlayerLoadedState(finished ? 30 : 29))
                if sound { core.continuePlayingWithoutSound(seek: .none) }
                else { core.playOnceWithSound(playAndRecord: false, seek: .none) }
                let wanted = finished ? 0.0 : 29.0
                if core.seeks != [wanted] {
                    FileHandle.standardError.write(Data("legacy replay must distinguish ended video and partial pause\n".utf8)); exit(91)
                }
            }
        }
        print("Legacy replay preserves 29/30 seconds and restarts completed muted/unmuted videos")
    }
}
