import Foundation

// The manager and the renderer clock are controlled boundaries. Both players execute the
// production V2 audio request, activation/deactivation, clock gate and playback commands.
final class Disposable {
    let dispose: () -> Void
    init(_ dispose: @escaping () -> Void) { self.dispose = dispose }
}
let EmptyDisposable = Disposable({})
struct Subscriber { func putCompletion() {} }
struct Signal { let start: (Subscriber) -> Disposable }
infix operator |>
func |> (signal: Signal, transform: (Signal) -> Signal) -> Signal { transform(signal) }
func runOn(_ queue: Queue) -> (Signal) -> Signal { { $0 } }
final class Queue {
    static let main = Queue()
    static func mainQueue() -> Queue { main }
    private var pending: [() -> Void] = []
    func async(_ action: @escaping () -> Void) { pending.append(action) }
    func drain() {
        while !pending.isEmpty { pending.removeFirst()() }
    }
}
enum SessionType { case ambient, play(mixWithOthers: Bool) }
struct Control {
    func setupAndActivate(synchronous: Bool, _ completion: (Bool) -> Void) { completion(true) }
}
struct ManagedAudioSessionClientParams {
    let audioSessionType: SessionType
    let activateImmediately: Bool
    let manualActivate: (Control) -> Void
    let deactivate: (Bool) -> Signal
    let headsetConnectionStatusChanged: (Bool) -> Void
    let availableOutputsChanged: ([Int], Int?) -> Void
}
final class Session {
    final class Holder {
        let params: ManagedAudioSessionClientParams
        init(_ params: ManagedAudioSessionClientParams) { self.params = params }
        func lose() { _ = params.deactivate(false).start(Subscriber()) }
        func acquire() { params.manualActivate(Control()) }
    }
    private(set) var holders: [Holder] = []
    private var active: Holder?
    func push(params: ManagedAudioSessionClientParams) -> Disposable {
        let holder = Holder(params)
        holders.append(holder)
        return Disposable { [weak self] in self?.holders.removeAll { $0 === holder } }
    }
    func settle() {
        if active !== holders.last {
            let previous = active
            active = holders.last
            previous?.lose()
            active?.acquire()
        }
        Queue.main.drain()
    }
}
struct Parts { var duration: Double? = 60 }
struct Time { var seconds: Double }
struct Clock {
    var position = 12.75
    func currentTime() -> Time { Time(seconds: position) }
}
enum MediaPlayerSeek { case automatic, none, start, timecode(Double) }
final class ChunkMediaPlayerV2 {
    static let endTolerance = 0.1
    let audioSessionManager: Session
    var isPlaying = false, isSoundEnabled = true, hasSound = true, hasAudioSession = false
    var keepAudioSessionWhilePaused = false, continuePlayingWithoutSoundOnLostAudioSession = false
    var isAmbientMode = false, stoppedAtEnd = false, hasClockMovedSinceSeek = false
    var audioSessionDisposable: Disposable?, nagramiXAudioSessionGeneration: UInt64 = 0
    var renderSynchronizer = Clock(), partsState = Parts(), pendingSeekTimestamp: Double?
    var baseRate = 1.0, rate = 0.0
    init(_ manager: Session) { audioSessionManager = manager }
    func updateInternalState() {
        // PRODUCTION_SESSION
        let duration = partsState.duration!, isBuffering = false
        // PRODUCTION_RATE
        rate = effectiveRate
    }
    func seek(timestamp: Double, play: Bool?) {
        renderSynchronizer.position = timestamp
        if let play { isPlaying = play }
        updateInternalState()
    }
    func resetMediaDataStarvation() {}
    // PRODUCTION_COMMANDS
}
func check(_ value: @autoclosure () -> Bool, _ why: String) {
    if !value() { FileHandle.standardError.write(Data((why + "\n").utf8)); exit(91) }
}
@main struct HandoffTests {
    static func main() {
        let session = Session()
        let first = ChunkMediaPlayerV2(session), second = ChunkMediaPlayerV2(session)
        first.play(); session.settle()
        check(first.rate == 1, "initial video must play")
        second.renderSynchronizer.position = 29.5
        for _ in 0..<8 {
            second.continuePlayingWithoutSound(seek: .none)
            check(first.rate == 1 && second.rate == 1, "silent preparation leaves the PiP video playing")
            first.pause()
            second.playOnceWithSound(playAndRecord: false, seek: .none)
            session.settle()
            check(first.rate == 0 && second.rate == 1, "second video acquires audio")
            let outgoing = session.holders.last!
            second.pause()
            first.playOnceWithSound(playAndRecord: false, seek: .none)
            session.settle()
            check(first.rate == 1 && second.rate == 0, "PiP Play must advance the first clock again")
            outgoing.acquire(); outgoing.lose()
            Queue.main.drain()
            check(first.rate == 1 && !second.hasAudioSession, "stale callbacks cannot take back audio")
            let active = session.holders.last
            first.play()
            check(active === session.holders.last && session.holders.count == 1, "repeated Play keeps one audio request")
        }
        check(first.renderSynchronizer.position == 12.75 && second.renderSynchronizer.position == 29.5,
              "handoff preserves both positions")

        first.pause(); second.play()
        let cancelled = session.holders.last!
        second.pause(); first.play()
        cancelled.acquire(); cancelled.lose()
        session.settle()
        check(first.rate == 1 && second.rate == 0 && session.holders.count == 1, "latest Play wins during activation")
        first.setKeepAudioSessionWhilePaused(true); first.pause()
        check(session.holders.count == 1 && first.rate == 0, "explicit retention keeps an acquired session on pause")
        second.play(); session.settle()
        check(!first.hasAudioSession && !first.isPlaying && session.holders.count == 1, "displaced paused client yields")
        second.pause(); session.settle()
        first.play(); session.settle()
        check(first.rate == 1, "retaining client can resume after displacement")
        first.setKeepAudioSessionWhilePaused(false)
        let interrupted = session.holders.last!
        interrupted.lose()
        session.settle()
        check(!first.isPlaying && first.rate == 0 && session.holders.isEmpty, "interruption stays paused until Play")
        second.hasSound = false; second.play()
        check(second.rate == 1 && session.holders.isEmpty, "a silent clip does not need audio focus")
        print("Two V2 clocks passed repeated handoffs, queued callbacks, retention, interruption and silent playback")
    }
}
