import Foundation

// Only the file and presentation boundaries are simulated.
final class TempBox {
    static let shared = TempBox()
    var pending = false
    var attempts = 0
    func tempFile(fileName: String) -> (path: String, id: Int) {
        precondition(!pending)
        pending = true
        attempts += 1
        return (fileName, attempts)
    }
    func dispose(_ file: (path: String, id: Int)) {
        precondition(pending && file.id == attempts && !ManagedFile.open)
        pending = false
    }
}

final class ManagedFile {
    enum Mode { case readwrite }
    enum Failure { case denied, full, partial, none }
    static var failure = Failure.none
    static var open = false
    static var bytes = 0
    init?(queue: Any?, path: String, mode: Mode) {
        Self.bytes = 0
        if Self.failure == .denied { errno = EACCES; return nil }
        Self.open = true
    }
    func write(_ data: UnsafeRawPointer, count: Int) -> Int {
        precondition(Self.open)
        if Self.failure == .full { errno = ENOSPC; return -1 }
        if Self.failure == .partial && Self.bytes > 0 { return count - 1 }
        Self.bytes += count
        return count
    }
    func _unsafeClose() { precondition(Self.open); Self.open = false }
}

enum defaultPresentationStrings {
    static let nagramiXArchiveStorageNoSpace = "full"
    static let nagramiXArchiveStorageRetry = "retry"
    static func nagramiXLocalized(_ key: String) -> String { "write" }
}
final class UIAlertAction {
    enum Style { case `default` }
    let callback: (UIAlertAction) -> Void
    init(title: String, style: Style, handler: @escaping (UIAlertAction) -> Void) {
        precondition(title == "retry")
        self.callback = handler
    }
}
final class Transition {
    var done: ((Bool) -> Void)?
    func animate(alongsideTransition: Any?, completion: @escaping (Bool) -> Void) -> Bool {
        done = completion
        return true
    }
}
final class UIAlertController {
    enum Style { case alert }
    let message: String
    let transitionCoordinator: Transition? = Transition()
    var retry: UIAlertAction!
    init(title: String?, message: String, preferredStyle: Style) { self.message = message }
    func addAction(_ action: UIAlertAction) { retry = action }
}
final class Root {
    var presentedViewController: UIAlertController?
    func present(_ controller: UIAlertController, animated: Bool) {
        precondition(presentedViewController == nil)
        presentedViewController = controller
    }
    func retry() {
        let alert = presentedViewController!
        alert.retry.callback(alert.retry)
        precondition(alert.transitionCoordinator?.done != nil)
        presentedViewController = nil
        alert.transitionCoordinator?.done?(true)
    }
}
final class Window { let rootViewController: Root? = Root() }

@main final class Launch {
    let window: Window? = Window()
    var isActiveValue = false
    var pendingLaunch: (() -> Void)?
    var launchWriteError: CocoaError?
    // INSERT_GATE

    static func main() {
        let launch = Launch()
        let root = launch.window!.rootViewController!
        var starts = 0
        launch.pendingLaunch = {
            starts += 1
            precondition(launch.pendingLaunch == nil)
            launch.resumeLaunchIfWritable()
        }
        ManagedFile.failure = .denied
        launch.resumeLaunchIfWritable()
        precondition(root.presentedViewController == nil && starts == 0)
        launch.isActiveValue = true
        // A modal can still be dismissing when the file check fails again.
        let previous = UIAlertController(title: nil, message: "old", preferredStyle: .alert)
        root.presentedViewController = previous
        launch.presentLaunchWriteFailure()
        precondition(root.presentedViewController === previous)
        root.presentedViewController = nil
        let timeout = Date().addingTimeInterval(3)
        while root.presentedViewController == nil && Date() < timeout {
            _ = RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.01))
        }
        precondition(root.presentedViewController?.message == "write")
        ManagedFile.failure = .full
        root.retry()
        precondition(root.presentedViewController?.message == "full" && starts == 0)
        ManagedFile.failure = .partial
        root.retry()
        precondition(root.presentedViewController?.message == "write" && starts == 0)
        ManagedFile.failure = .none
        root.retry()
        launch.resumeLaunchIfWritable()
        launch.presentLaunchWriteFailure()
        precondition(starts == 1 && root.presentedViewController == nil)
        precondition(TempBox.shared.attempts == 4 && !TempBox.shared.pending)
        precondition(ManagedFile.bytes == 1024 * 1024)
        let normal = Launch()
        normal.pendingLaunch = { starts += 1 }
        normal.resumeLaunchIfWritable()
        precondition(starts == 2 && TempBox.shared.attempts == 5 && !TempBox.shared.pending)
        print("Startup write gate: open failure, full disk, partial write, cleanup, activation and one-shot resume passed")
    }
}
