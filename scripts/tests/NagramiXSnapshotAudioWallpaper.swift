import Foundation
#if canImport(CoreGraphics)
import CoreGraphics
#endif

private enum Mode { case system, explicit }
private enum Kind {
    case play, record(Bool, Bool, Bool)
    var isPlay: Bool { if case .play = self { return true }; return false }
}
private final class Clock {
    var pending: [() -> Void] = []
    func after(_ delay: Double, _ job: @escaping () -> Void) {
        precondition(delay == 2)
        pending.append(job)
    }
    func fire() { pending.removeFirst()() }
}
private final class Events {
    var values: [Bool] = []
    func copyItems() -> [(Bool) -> Void] { [{ self.values.append($0) }] }
}
private enum Options { case notifyOthersOnDeactivation }
private enum Port { case none }
private final class AVAudioSession {
    static let session = AVAudioSession()
    static func sharedInstance() -> AVAudioSession { session }
    var fails = false
    var notified: [Bool] = []
    var resets = 0
    func setActive(_ active: Bool, options: [Options]) throws {
        precondition(!active)
        notified.append(!options.isEmpty)
        if fails { throw CocoaError(.fileWriteUnknown) }
    }
    func overrideOutputAudioPort(_ port: Port) throws { resets += 1 }
    func setPreferredInput(_ input: Int?) throws { precondition(input == nil) }
}
private func managedAudioSessionLog(_ message: String) {}
private final class Audio {
    let queue = Clock(), isActiveSubscribers = Events(), isPlaybackActiveSubscribers = Events()
    var currentTypeAndOutputMode: (Kind, Mode)? = (.play, .system)
    var nagramiXReleaseGeneration: UInt64 = 0
    var nagramiXReleasePending = false, callKitAudioSessionIsActive = false
    var repairedReceiverForMedia = false, isActiveValue = true
    var holders = [Int]()
    var deactivateTimer: Timer?
    // RELEASE
    func release() { applyNone() }
    func acquire() {
        // CANCEL
    }
}

private enum Rendering { case alwaysTemplate }
private final class UIImage {
    static var reads = 0
    let cgImage: (bytesPerRow: Int, height: Int)? = (16, 8)
    let name: String
    init(_ name: String) { self.name = name }
    init?(contentsOfFile path: String) {
        precondition(!Thread.isMainThread)
        Self.reads += 1
        self.name = path
    }
    func preparingForDisplay() -> UIImage? { precondition(!Thread.isMainThread); return self }
    func withRenderingMode(_ rendering: Rendering) -> UIImage { self }
}
private func pool<T>(_ body: () -> T) -> T { body() }
// LOAD
private struct NagramiXChatVideoWallpaper {
    let blurred = false, dimming = 0.1
    func file(in url: URL) -> URL { url.appendingPathComponent("movie") }
    func poster(in url: URL) -> URL { url.appendingPathComponent("poster") }
}
private enum NagramiXChatWallpaperSettings {
    static func directory(for video: NagramiXChatVideoWallpaper) -> URL { URL(fileURLWithPath: "/tmp") }
}
private final class Wallpaper {
    var posterRequest: DispatchWorkItem?
    var posterRevision: UInt64 = 0
    var file: URL?, movieAvailable = false, isHidden = false
    var videoPosition = CGPoint.zero
    let posterView = UIImageView(), blurView = UIImageView(), shade = UIImageView()
    func stopVideo() {}
    func updateMotion() { precondition(Thread.isMainThread) }
    // SHOW
}

private struct Color { func withAlphaComponent(_ value: CGFloat) -> CGFloat { value } }
private struct Theme {
    struct Appearance { let overallDarkAppearance = true }
    let theme = Appearance()
    func nagramiXMaterialTint(theme: Theme) -> Color? { Color() }
}
private let maskInset: CGFloat = 1
private class UIImageView {
    var isHidden = false, alpha: CGFloat = 0
    var frame = CGRect.zero, mask: UIImageView?, image: UIImage?
    var backgroundColor: CGFloat?, tintColor: CGFloat?
    weak var parent: UIImageView?
    var child: UIImageView?
    init(image: UIImage? = nil) { self.image = image }
    func insertSubview(_ view: UIImageView, at index: Int) { self.child = view; view.parent = self }
    func removeFromSuperview() { parent?.child = nil }
}
private enum CATransaction {
    static func begin() {}
    static func setDisableActions(_ value: Bool) {}
    static func commit() {}
}
private final class NagramiXGlassBubbleBackgroundNode { let layer = UIImageView() }
private final class Bubble {
    var backgroundContent: AnyObject?
    var overrideMask = false, isHidden = false, tearBands = [Int]()
    var hasImage: Bool { backgroundContent != nil }
    var theme: Theme? = Theme(), currentType: Theme? = Theme()
    var maskView: UIImageView? = UIImageView(image: UIImage("tail"))
    let bounds = CGRect(x: 0, y: 0, width: 120, height: 44)
    let view = UIImageView(), fillOpacity: CGFloat = 0.57
    // SHOT
}

@main private struct Test {
    static func main() throws {
        let session = AVAudioSession.session
        let a = Audio()
        session.fails = true
        a.release()
        a.release()
        precondition(a.queue.pending.count == 1 && session.notified == [true])
        precondition(a.isPlaybackActiveSubscribers.values == [false])
        session.fails = false
        a.queue.fire()
        precondition(session.notified == [true, true] && session.resets == 1)
        for scenario in 0...4 {
            let b = Audio()
            b.currentTypeAndOutputMode = (.record(false, false, true), .system)
            session.fails = true
            b.release()
            let attempts = session.notified.count
            if scenario == 0 { b.acquire() }
            if scenario == 1 { b.holders = [1] }
            if scenario == 2 { b.callKitAudioSessionIsActive = true }
            if scenario == 3 { session.fails = false }
            b.queue.fire()
            precondition(session.notified.count == attempts + (scenario >= 3 ? 1 : 0))
            precondition(session.notified.last == false && b.queue.pending.isEmpty && session.resets == 1)
        }
        let row = Bubble()
        let glass = NagramiXGlassBubbleBackgroundNode()
        row.backgroundContent = glass
        for n in 0..<32 {
            row.maskView?.image = UIImage("merge-\(n)")
            row.nagramiXPrepareScreenshot(hasBubbleImage: false)
            precondition(row.view.backgroundColor == nil)
            row.nagramiXRenderSnapshotLayer {
                precondition(glass.layer.isHidden && row.view.child?.image === row.maskView?.image)
                precondition(row.view.child?.frame == row.bounds.insetBy(dx: -1, dy: -1))
            }
            precondition(!glass.layer.isHidden && row.view.child == nil)
        }
        row.overrideMask = true
        row.nagramiXRenderSnapshotLayer { precondition(!glass.layer.isHidden && row.view.child == nil) }
        row.overrideMask = false
        row.backgroundContent = nil
        row.view.mask = row.maskView
        row.nagramiXPrepareScreenshot(hasBubbleImage: true)
        precondition(row.view.backgroundColor == nil)
        row.nagramiXPrepareScreenshot(hasBubbleImage: false)
        precondition(row.view.backgroundColor == row.fillOpacity)

        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        try Data().write(to: root.appendingPathComponent("movie"))
        let one = Wallpaper(), two = Wallpaper(), cancelled = Wallpaper()
        let video = NagramiXChatVideoWallpaper()
        for view in [one, two, cancelled] { view.show(video, staging: root) }
        cancelled.show(nil)
        let deadline = Date().addingTimeInterval(3)
        while (one.posterRequest != nil || two.posterRequest != nil) && Date() < deadline {
            _ = RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.01))
        }
        precondition(one.movieAvailable && !one.isHidden && two.posterView.image === one.posterView.image)
        precondition(cancelled.posterView.image == nil && cancelled.isHidden && UIImage.reads == 1)
        print("Nonblocking audio release, exclusive/mixed routes, new holders, native bubble fallback, off-main poster and cancellation passed")
    }
}
