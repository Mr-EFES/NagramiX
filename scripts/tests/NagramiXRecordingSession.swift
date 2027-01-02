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
}
typealias CMSampleBuffer = Int
enum RPSampleBufferType { case video, audioApp, audioMic }
enum AVMediaType { case audio }
class AVCaptureDevice {
    static var answer: ((Bool) -> Void)?
    static func requestAccess(for type: AVMediaType, completionHandler: @escaping (Bool) -> Void) {
        answer = completionHandler
    }
    static func `default`(for type: AVMediaType) -> AVCaptureDevice? { AVCaptureDevice() }
}
class AVCaptureDeviceInput { init(device: AVCaptureDevice) throws {} }
class AVCaptureOutput {}
class AVCaptureConnection {}
protocol AVCaptureAudioDataOutputSampleBufferDelegate: AnyObject {
    func captureOutput(_ output: AVCaptureOutput, didOutput sampleBuffer: CMSampleBuffer, from connection: AVCaptureConnection)
}
class AVCaptureAudioDataOutput: AVCaptureOutput {
    weak var delegate: AVCaptureAudioDataOutputSampleBufferDelegate?
    var queue: DispatchQueue?
    func setSampleBufferDelegate(_ delegate: AVCaptureAudioDataOutputSampleBufferDelegate?, queue: DispatchQueue?) {
        self.delegate = delegate
        self.queue = queue
    }
    // Keep an already dispatched callback alive past stopRunning().
    func delivery() -> (CMSampleBuffer) -> Void {
        let target = delegate!, samples = queue!
        return { sample in
            samples.sync { target.captureOutput(self, didOutput: sample, from: AVCaptureConnection()) }
        }
    }
}
class AVCaptureSession {
    static var active: AVCaptureAudioDataOutput?
    var usesApplicationAudioSession = false
    var automaticallyConfiguresApplicationAudioSession = true
    var output: AVCaptureAudioDataOutput?
    func canAddInput(_ input: AVCaptureDeviceInput) -> Bool { true }
    func addInput(_ input: AVCaptureDeviceInput) {}
    func canAddOutput(_ output: AVCaptureAudioDataOutput) -> Bool { true }
    func addOutput(_ output: AVCaptureAudioDataOutput) { self.output = output }
    func startRunning() {
        precondition(usesApplicationAudioSession && !automaticallyConfiguresApplicationAudioSession)
        DispatchQueue.main.async {
            precondition(Self.active == nil)
            Self.active = self.output
        }
    }
    func stopRunning() {
        precondition(output?.delegate == nil)
        DispatchQueue.main.async {
            precondition(Self.active === self.output)
            Self.active = nil
        }
    }
}
class Disposable {
    var disposed = false
    func dispose() { precondition(!disposed); disposed = true }
}
class SessionProbe {
    enum Kind { case record(speaker: Bool, video: Bool, withOthers: Bool) }
    enum Result { case single(Void) }
    var holders = [Disposable]()
    var activate: ((Bool) -> Void)?
    var deactivate: ((Bool) -> Result)?
    func push(audioSessionType: Kind, once: Bool, activate: @escaping (Bool) -> Void,
              deactivate: @escaping (Bool) -> Result) -> Disposable {
        guard case .record(_, _, true) = audioSessionType, once else { preconditionFailure() }
        self.activate = activate
        self.deactivate = deactivate
        let holder = Disposable()
        holders.append(holder)
        return holder
    }
}
struct MediaManager { let audioSession = SessionProbe() }
struct SharedContext { let mediaManager = MediaManager() }
struct AccountContext { let sharedContext = SharedContext() }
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
    var onSample: ((CMSampleBuffer, RPSampleBufferType, Error?) -> Void)?
    func startCapture(handler: @escaping (CMSampleBuffer, RPSampleBufferType, Error?) -> Void, completionHandler: @escaping (Error?) -> Void) {
        onSample = handler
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
    static weak var current: NXRecordingSpool?
    var id: Int?
    var writes = [CMSampleBuffer]()
    var appPackets = 0
    init(_ take: NXRecordingJournal) { self.take = take; Self.current = self }
    func append(_ buffer: CMSampleBuffer, type: RPSampleBufferType) -> Bool {
        if type == .audioApp { appPackets += 1 }
        return true
    }
    func setMicrophone(_ id: Int?) { self.id = id }
    func appendMicrophone(_ buffer: CMSampleBuffer, id: Int) -> Bool {
        guard self.id == id, buffer > 0 else { return false }
        writes.append(buffer)
        return true
    }
    func finish(_ done: @escaping (Bool) -> Void) {
        precondition(id == nil)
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
    var live = false, pending = false
    func microphone(enabled: Bool, pending: Bool = false) {
        precondition(!enabled || !pending)
        self.live = enabled
        self.pending = pending
    }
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
    let context = AccountContext()
    var expectedError: Bool?
    func nxRecordingError(microphoneDenied: Bool = false) {
        precondition(expectedError == microphoneDenied, "unexpected recording error")
        expectedError = nil
    }
    func requestLayout(transition: Transition) {}
}

// NX_RECORDING_MICROPHONE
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
    static func checkMicrophone(_ session: NXScreenRecording, _ chat: ChatControllerImpl) {
        let bar = chat.nagramiXRecordingBar!
        let audio = chat.context.sharedContext.mediaManager.audioSession
        let spool = NXRecordingSpool.current!
        let recorder = RPScreenRecorder.shared()
        func check(after delay: Double = 0) {
            session.checkMicrophone(now: ProcessInfo.processInfo.systemUptime + delay)
        }
        func request() -> (Bool) -> Void {
            AVCaptureDevice.answer = nil
            bar.mic!()
            precondition(!bar.live && bar.pending)
            return AVCaptureDevice.answer!
        }
        func authorize() {
            let count = audio.holders.count
            request()(true)
            wait { audio.holders.count == count + 1 }
            precondition(!bar.live && bar.pending && spool.id == nil)
        }
        func start() -> (Int) -> Void {
            authorize()
            audio.activate!(true)
            wait { AVCaptureSession.active != nil }
            precondition(!recorder.isMicrophoneEnabled && spool.id != nil)
            return AVCaptureSession.active!.delivery()
        }
        func off() {
            wait { AVCaptureSession.active == nil && !bar.pending && !bar.live }
            precondition(spool.id == nil && audio.holders.allSatisfy { $0.disposed })
            precondition(recorder.isRecording && recorder.onStop == nil)
        }
        chat.expectedError = true
        request()(false)
        wait { chat.expectedError == nil }
        off()
        let delayed = request()
        bar.mic!()
        delayed(true)
        authorize()
        precondition(audio.holders.count == 1)
        let staleActivation = audio.activate!
        bar.mic!()
        staleActivation(true)
        off()

        let old = start()
        let oldID = spool.id
        let oldDeactivation = audio.deactivate!
        recorder.onSample!(1, .audioApp, nil)
        old(0) // Simulate back pressure at the writer.
        check()
        precondition(spool.appPackets == 1 && spool.writes.isEmpty && !bar.live && bar.pending)
        old(1)
        check()
        precondition(bar.live && !bar.pending && spool.writes == [1])
        bar.mic!()
        off()
        let next = start()
        precondition(spool.id != oldID)
        old(2)
        _ = oldDeactivation(false)
        check()
        precondition(!bar.live && spool.writes == [1])
        next(3)
        check()
        precondition(bar.live && spool.writes == [1, 3])
        _ = audio.deactivate!(false)
        off()

        let stalled = start()
        stalled(4)
        check()
        precondition(bar.live)
        check(after: 1.5)
        precondition(!bar.live && bar.pending)
        chat.expectedError = false
        check(after: 4)
        off()
        precondition(chat.expectedError == nil)
        let live = start()
        live(5)
        check()
        precondition(bar.live && spool.writes == [1, 3, 4, 5])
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
                checkMicrophone(session, chat)
                phone()
                session.backgrounded()
                wait { AVCaptureSession.active == nil }
                precondition(chat.context.sharedContext.mediaManager.audioSession.holders.allSatisfy { $0.disposed })
                expected = .call
            case .manual:
                chat.nagramiXRecordingBar?.mic?()
                let late = AVCaptureDevice.answer!
                chat.nagramiXRecordingBar?.stop?()
                late(true)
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
            precondition(AVCaptureSession.active == nil && chat.context.sharedContext.mediaManager.audioSession.holders.allSatisfy { $0.disposed })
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
        print("PASS: mic consent, late permission, app-only sound, write confirmation, OFF/ON, stale callbacks, deactivation, stall and call cleanup")
        print("PASS: production coordinator with simulated call during startup, audio interruption, capture failure, microphone plus background, manual stop, background and duplicate callback")
    }
}
