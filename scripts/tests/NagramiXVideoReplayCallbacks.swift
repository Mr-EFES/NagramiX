final class CallbackQueue {
    var current = false, jobs: [() -> Void] = []
    func isCurrent() -> Bool { current }
    func async(_ action: @escaping () -> Void) { jobs.append(action) }
    func drain() { let saved = jobs; jobs = []; saved.forEach { $0() } }
}
enum Queue { static let queue = CallbackQueue(); static func mainQueue() -> CallbackQueue { queue } }
final class CompletionBoundary {
    // PRODUCTION_COUNTER
    var notifications = 0
    func performActionAtEnd() { notifications += 1 }
    func newPlayback() { _ = nagramiXPlaybackCommandId.modify { $0 &+ 1 } }
    func action() -> () -> Void {
        // PRODUCTION_ACTION
        return action
    }
}
@main struct CallbackTests {
    static func main() {
        let node = CompletionBoundary(), action = CompletionBoundary()
        let end = node.action()
        for run in 1...8 {
            end(); node.newPlayback(); Queue.queue.drain()
            if node.notifications != run - 1 {
                FileHandle.standardError.write(Data("previous end callback cannot finish a restarted video\n".utf8)); exit(91)
            }
            end(); Queue.queue.drain()
            precondition(node.notifications == run)
        }
        Queue.queue.current = true
        action.action()(); precondition(action.notifications == 1)
        print("Completion generations reject stale end notifications and deliver real native/HLS ends")
    }
}
