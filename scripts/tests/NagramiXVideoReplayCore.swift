import Foundation
func check(_ value: @autoclosure () -> Bool, _ why: String) {
    if !value() { FileHandle.standardError.write(Data((why + "\n").utf8)); exit(91) }
}
struct Time { var seconds: Double }
final class Clock { var time = 0.0; func currentTime() -> Time { Time(seconds: time) } }
struct Parts { var duration: Double? = 30 }
enum MediaPlayerSeek { case automatic, none, start, timecode(Double) }
enum MediaPlayerActionAtEnd { case loop((() -> Void)?), stop, action(() -> Void), loopDisablingSound(() -> Void) }
final class ChunkMediaPlayerV2 {
    static let endTolerance = 0.1
    let renderSynchronizer = Clock()
    var partsState = Parts(), pendingSeekTimestamp: Double?
    var stoppedAtEnd = false, isPlaying = false, isSoundEnabled = true
    var actionAtEnd = MediaPlayerActionAtEnd.stop
    var seeks: [Double] = [], completions = 0, ticks = 0
    func resetMediaDataStarvation() {}
    func updateInternalState() {
        ticks += 1; check(ticks < 2000, "end handling cannot recurse indefinitely")
        let duration = partsState.duration ?? 0
        let timestampSeconds = renderSynchronizer.time
        let isTooShortToPlay = duration > 0 && duration <= Self.endTolerance
        // PRODUCTION_END
    }
    private func seek(timestamp: Double, play: Bool?, notify: Bool) {
        stoppedAtEnd = false; seeks.append(timestamp); renderSynchronizer.time = timestamp
        if let play { isPlaying = play }
        updateInternalState()
    }
    // PRODUCTION_METHODS
}
@main struct ReplayCoreTests {
    static func main() {
        for command in 0..<4 {
            let video = ChunkMediaPlayerV2()
            video.actionAtEnd = .action { video.completions += 1 }
            for run in 1...8 {
                video.renderSynchronizer.time = 29
                video.stoppedAtEnd = false
                video.play()
                check(video.renderSynchronizer.time == 29 && video.completions == run - 1, "29 seconds must resume without rewind")
                video.renderSynchronizer.time = 30
                video.updateInternalState()
                check(video.completions == run && !video.isPlaying, "end closes once")
                video.updateInternalState()
                check(video.completions == run, "paused end cannot notify twice")
                switch command {
                case 0: video.play()
                case 1: video.playOnceWithSound(playAndRecord: false, seek: .none)
                case 2: video.togglePlayPause(faded: false)
                default: video.continuePlayingWithoutSound(seek: .none)
                }
                check(video.renderSynchronizer.time == 0 && video.isPlaying, "end restart begins at zero")
            }
        }
        let partial = ChunkMediaPlayerV2()
        partial.renderSynchronizer.time = 29.75
        partial.playOnceWithSound(playAndRecord: false, seek: .none)
        check(partial.renderSynchronizer.time == 29.75 && partial.seeks.isEmpty, "partial pause preserves fractional seconds")
        partial.pause(); partial.renderSynchronizer.time = 30; partial.updateInternalState()
        check(!partial.stoppedAtEnd, "paused position cannot fire end actions")
        partial.play(); check(partial.renderSynchronizer.time == 0, "an end position restarts even before its old end event")
        partial.stoppedAtEnd = true
        partial.playOnceWithSound(playAndRecord: false, seek: .timecode(29))
        check(partial.renderSynchronizer.time == 29 && !partial.stoppedAtEnd, "explicit seek overrides a completed state")
        let preview = ChunkMediaPlayerV2()
        preview.actionAtEnd = .loop(nil)
        for _ in 0..<8 { preview.isPlaying = true; preview.renderSynchronizer.time = 30; preview.updateInternalState() }
        check(preview.renderSynchronizer.time == 0 && preview.isPlaying, "chat preview continues looping")
        let tiny = ChunkMediaPlayerV2(); tiny.partsState.duration = 0.05; tiny.actionAtEnd = .loop(nil)
        tiny.play(); check(!tiny.isPlaying, "tiny video ends without recursive looping")
        let pending = ChunkMediaPlayerV2(); pending.pendingSeekTimestamp = 0; pending.stoppedAtEnd = true
        pending.play(); check(pending.seeks.isEmpty, "in-flight rewind cannot be restarted by queued Play")
        print("V2 replay: 32 completed sessions, partial pause, seek, preview loops and pending rewind passed")
    }
}
