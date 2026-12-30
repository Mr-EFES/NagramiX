// Foundation-only harness for the production NXScreenRecording coordinator.
// Apple callbacks are delivered explicitly, on demand, in adversarial orders.
// It exercises the session state machine, not codecs or actual device capture.
import Foundation

enum RPRecordingErrorCode: Int { case activePhoneCall = -42, userDeclined = -1 }
protocol RPScreenRecorderDelegate: AnyObject {}
protocol CXCallObserverDelegate: AnyObject {}
class RPPreviewViewController {}
struct CXCall { let hasEnded: Bool }
class CXCallObserver {
    var calls = [CXCall]()
    static var instance: CXCallObserver?
    weak var delegate: CXCallObserverDelegate?
    func setDelegate(_ value: CXCallObserverDelegate?, queue: DispatchQueue?) {
        delegate = value
        Self.instance = self
    }
}
let AVAudioSessionInterruptionTypeKey = "kind"
class AVAudioSession {
    enum InterruptionType: UInt { case began = 1 }
    static func sharedInstance() -> AVAudioSession { AVAudioSession() }
    func requestRecordPermission(_ answer: (Bool) -> Void) { answer(true) }
}
struct UIScreen { static let main = UIScreen(); var isCaptured = false }
enum UIBackgroundTaskIdentifier { case invalid, ongoing }
class UIApplication {
    enum State { case active, inactive, background }
    static let shared = UIApplication()
    var applicationState = State.active
    var pending = 0
    func beginBackgroundTask(withName: String, expirationHandler: @escaping () -> Void) -> UIBackgroundTaskIdentifier {
        pending += 1
        return .ongoing
    }
    func endBackgroundTask(_ task: UIBackgroundTaskIdentifier) { pending -= 1 }
}
class RPScreenRecorder {
    static let instance = RPScreenRecorder()
    static func shared() -> RPScreenRecorder { instance }
    var isRecording = false, isAvailable = true, isMicrophoneEnabled = false
    weak var delegate: RPScreenRecorderDelegate?
    var waitForSystem = false
    var attempts = 0
    var onStart: ((Error?) -> Void)?
    var onStop: ((Error?) -> Void)?
    func startCapture(handler: @escaping (Int, Int, Error?) -> Void, completionHandler: @escaping (Error?) -> Void) {
        attempts = 0
        onStart = completionHandler
        onStop = nil
    }
    func stopCapture(_ callback: @escaping (Error?) -> Void) {
        attempts += 1
        if !waitForSystem { precondition(attempts == 1) }
        onStop = callback
        if !waitForSystem { isRecording = false }
    }
}
class NXRecordingSpool {
    static var finishes = 0
    static var lastTake: NXRecordingJournal?
    let take: NXRecordingJournal
    init(_ take: NXRecordingJournal) { self.take = take }
    func append(_ buffer: Int, type: Int) -> Bool { true }
    func setMicrophone(_ enabled: Bool) {}
    func finish(_ done: @escaping (Bool) -> Void) {
        Self.finishes += 1
        Self.lastTake = take
        try! Data("part".utf8).write(to: take.part(0))
        done(true)
    }
}
enum NXRecordingExport {
    static let queue = DispatchQueue(label: "test")
    static var exports = 0
    static func assemble(_ take: NXRecordingJournal, completion: @escaping (Bool) -> Void) {
        precondition(FileManager.default.fileExists(atPath: take.part(0).path))
        exports += 1
        completion(true)
    }
}
class View {
    var window: Int? = 1
    var subviews = [View]()
    func addSubview(_ view: View) { subviews.append(view) }
    func removeFromSuperview() {}
}
enum Style { case dark, light }
class NXRecordingBar: View {
    init(strings: String) {}
    var mic: (() -> Void)?
    var stop: (() -> Void)?
    var overrideUserInterfaceStyle = Style.dark
    var retryVisible = false
    func stopping(failed: Bool) { retryVisible = failed }
    func microphone(enabled: Bool) {}
    func update(seconds: Int) {}
}
enum NXRecordingLibrary { static func changed() {} }
class NXRecordingResult {
    var retry: (() -> Void)?
    enum Presentation { case overFullScreen, crossDissolve }
    var overrideUserInterfaceStyle = Style.dark
    var modalPresentationStyle = Presentation.overFullScreen
    var modalTransitionStyle = Presentation.crossDissolve
    init(take: NXRecordingJournal, strings: String) {}
}
class Root {
    var presentations = 0
    func present(_ sheet: NXRecordingResult, animated: Bool, completion: () -> Void) {
        presentations += 1
        completion()
    }
}
func isTopmostChatController(_ chat: ChatControllerImpl) -> Bool { true }
class ChatControllerImpl {
    enum Transition { case immediate }
    var nxCanRecord = true
    var nxRecordingPresenter: Root? = Root()
    var nxRecordingRoot: URL? = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
    var audioRecorderValue: Int?
    var videoRecorderValue: Int?
    var nagramiXRecordingBar: NXRecordingBar?
    var overlay: View?
    func nxMountRecordingBar(_ bar: NXRecordingBar) -> Bool {
        let controls = View()
        controls.addSubview(bar)
        overlay = controls
        nagramiXRecordingBar = bar
        return true
    }
    func nxDismissRecordingBar() { overlay = nil }
    func nxConfigure(_ result: NXRecordingResult) {}
    let presentationData = (strings: "en", theme: Theme())
    struct Theme { var overallDarkAppearance = true }
    var viewIfLoaded: View? = View()
    var view: View { viewIfLoaded! }
    func nxRecordingError() { preconditionFailure("unexpected recording error") }
    func requestLayout(transition: Transition) {}
}

// NX_RECORDING_SESSION

@main struct RecordingSessionTests {
    final class RecoveryProbe {
        weak var chat: ChatControllerImpl?
        var enqueued = false
    }

    static func checkClosingChatDuringRecovery() {
        let probe = RecoveryProbe()
        NXRecordingExport.queue.suspend()
        defer { NXRecordingExport.queue.resume() }
        var chat: ChatControllerImpl? = ChatControllerImpl()
        probe.chat = chat
        NXScreenRecording.recoverIfNeeded(in: chat!)
        DispatchQueue.main.async { probe.enqueued = true }
        wait { probe.enqueued }
        chat = nil
        precondition(probe.chat == nil, "Pending recording recovery retained a closed chat")
    }

    enum Event: CaseIterable { case earlyCall, audioFirst, replayKitOnly, micAndBackground, manual, background }
    static func wait(for condition: () -> Bool) {
        let deadline = Date().addingTimeInterval(5)
        while !condition() && Date() < deadline {
            RunLoop.main.run(until: Date().addingTimeInterval(0.01))
        }
        precondition(condition())
    }
    static func main() throws {
        checkClosingChatDuringRecovery()
        let chat = ChatControllerImpl()
        let root = chat.nxRecordingRoot!
        defer { try? FileManager.default.removeItem(at: root) }
        let recorder = RPScreenRecorder.shared()
        for (index, event) in Event.allCases.enumerated() {
            NXScreenRecording.begin(in: chat)
            let session = recorder.delegate as! NXScreenRecording
            let observer = CXCallObserver.instance!
            func phone() { session.callObserver(observer, callChanged: CXCall(hasEnded: false)) }
            if event == .earlyCall { phone() }
            recorder.isRecording = true
            recorder.onStart?(nil)
            if event == .earlyCall {
                wait { recorder.onStop != nil }
                precondition(chat.nagramiXRecordingBar == nil)
            } else {
                wait { chat.nagramiXRecordingBar != nil }
            }
            precondition(!recorder.isMicrophoneEnabled)
            let expected: NXRecordingJournal.Reason
            switch event {
            case .earlyCall:
                expected = .call
            case .audioFirst:
                session.interruption(Notification(name: Notification.Name("test"), userInfo: ["kind": UInt(1)]))
                wait { recorder.onStop != nil }
                phone()
                expected = .call
            case .replayKitOnly:
                recorder.isRecording = false
                session.screenRecorder(recorder, didStopRecordingWith: nil, error: NSError(domain: "RP", code: RPRecordingErrorCode.activePhoneCall.rawValue))
                expected = .call
            case .micAndBackground:
                precondition(chat.view.subviews.isEmpty && chat.overlay?.subviews.count == 1)
                chat.nagramiXRecordingBar?.mic?()
                wait { recorder.isMicrophoneEnabled }
                phone()
                session.backgrounded()
                expected = .call
            case .manual:
                chat.nagramiXRecordingBar?.stop?()
                expected = .stopped
            case .background:
                session.backgrounded()
                expected = .interrupted
            }
            if event != .replayKitOnly {
                wait { recorder.onStop != nil }
                precondition(NXRecordingSpool.finishes == index + 1)
                recorder.onStop?(nil)
                recorder.onStop?(nil)
            }
            wait { !NXScreenRecording.busy && UIApplication.shared.pending == 0 }
            precondition(!recorder.isMicrophoneEnabled && chat.nagramiXRecordingBar == nil && chat.overlay == nil)
            precondition(NXRecordingSpool.finishes == index + 1 && NXRecordingExport.exports == index + 1)
            precondition(chat.nxRecordingPresenter?.presentations == index + 1)
            let list = try NXRecordingJournal.list(in: root)
            precondition(list.count == index + 1 && list.allSatisfy { $0.wasShown })
            precondition(NXRecordingSpool.lastTake?.reason == expected, "event \(event) got \(String(describing: NXRecordingSpool.lastTake?.reason))")
        }
        // The delegate may be the only event before consent resolves.
        NXScreenRecording.begin(in: chat)
        let early = recorder.delegate as! NXScreenRecording
        early.callObserver(CXCallObserver.instance!, callChanged: CXCall(hasEnded: false))
        early.screenRecorder(recorder, didStopRecordingWith: nil, error: nil)
        wait { !NXScreenRecording.busy }
        let staleStart = recorder.onStart
        for sendDelegate in [true, false] {
            recorder.waitForSystem = true
            NXScreenRecording.begin(in: chat)
            let current = recorder.delegate as! NXScreenRecording
            recorder.isRecording = true
            recorder.onStart?(nil)
            wait { chat.nagramiXRecordingBar != nil }
            staleStart?(nil)
            RunLoop.main.run(until: Date().addingTimeInterval(0.03))
            precondition(recorder.onStop == nil)
            let before = NXRecordingExport.exports
            let shown = chat.nxRecordingPresenter!.presentations
            current.callObserver(CXCallObserver.instance!, callChanged: CXCall(hasEnded: false))
            wait { recorder.onStop != nil && NXRecordingExport.exports == before + 1 && UIApplication.shared.pending == 0 }
            if sendDelegate { RunLoop.main.run(until: Date().addingTimeInterval(2.1)) }
            precondition(NXScreenRecording.busy && chat.nxRecordingPresenter!.presentations == shown)
            recorder.isRecording = false
            if sendDelegate { current.screenRecorder(recorder, didStopRecordingWith: nil, error: nil) }
            wait { !NXScreenRecording.busy }
            precondition(chat.nxRecordingPresenter!.presentations == shown + 1)
            precondition(NXRecordingExport.exports == before + 1 && NXRecordingSpool.finishes == before + 1)
        }
        // A failed stop is not a successful capture close. Save the media
        // independently but hold the session and result until system confirmation.
        let prior = NXRecordingExport.exports
        let presented = chat.nxRecordingPresenter!.presentations
        NXScreenRecording.begin(in: chat)
        recorder.isRecording = true
        recorder.onStart?(nil)
        wait { chat.nagramiXRecordingBar != nil }
        let bar = chat.nagramiXRecordingBar!
        bar.stop?()
        let staleStop = recorder.onStop!
        staleStop(NSError(domain: "RP", code: -1))
        wait { bar.retryVisible && NXRecordingExport.exports == prior + 1 }
        precondition(NXScreenRecording.busy && chat.nagramiXRecordingBar === bar)
        precondition(chat.nxRecordingPresenter!.presentations == presented)
        wait { recorder.attempts == 2 }
        staleStop(nil)
        recorder.onStop?(NSError(domain: "RP", code: -1))
        wait { bar.retryVisible }
        bar.stop?()
        bar.stop?()
        precondition(recorder.attempts == 3 && !bar.retryVisible)
        recorder.onStop?(nil)
        RunLoop.main.run(until: Date().addingTimeInterval(0.05))
        precondition(NXScreenRecording.busy && chat.nagramiXRecordingBar === bar)
        recorder.isRecording = false
        wait { !NXScreenRecording.busy }
        precondition(chat.nagramiXRecordingBar == nil && chat.nxRecordingPresenter!.presentations == presented + 1)
        precondition(NXRecordingSpool.finishes == prior + 1 && NXRecordingExport.exports == prior + 1)
        print("PASS: stop failure, visible controls, one automatic and explicit retry, stale success, confirmed closure")
        print("PASS: terminal notification before start, stale start, late delegate and missing stop callback")
        print("PASS: production coordinator with simulated call during startup, audio interruption, capture failure, microphone plus background, manual stop, background and duplicate callback")
    }
}
