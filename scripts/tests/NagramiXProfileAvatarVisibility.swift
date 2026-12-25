import Foundation
import SwiftSignalKit

// Model only the delivered image. The loading, timing and cancellation operators are SwiftSignalKit.
private typealias UIImage = Int
// PROFILE_AVATAR_IMAGE

private func spin(_ duration: TimeInterval) {
    RunLoop.main.run(until: Date().addingTimeInterval(duration))
}

private func waitUntil(_ condition: () -> Bool) {
    let deadline = Date().addingTimeInterval(4.0)
    while !condition() && Date() < deadline {
        spin(0.01)
    }
    precondition(condition(), "The profile avatar did not load")
}

@main
struct TestProfileAvatarVisibility {
    static func main() {
        var fallbackRequests = 0
        let fallback = Signal<UIImage?, NoError> { subscriber in
            fallbackRequests += 1
            subscriber.putNext(2)
            subscriber.putCompletion()
            return EmptyDisposable
        }

        var images: [UIImage] = []
        func observe(_ thumbnail: Signal<UIImage?, NoError>) -> Disposable {
            return firstProfileAvatarImage(thumbnail, fallback: fallback).start(next: { image in
                images.append(image!)
            })
        }

        let cached = observe(.single(1))
        precondition(images == [1])
        spin(0.7)
        precondition(fallbackRequests == 0)
        cached.dispose()

        images.removeAll()
        let failed = observe(.single(nil))
        precondition(images.isEmpty)
        waitUntil { images == [2] }
        precondition(fallbackRequests == 1)
        failed.dispose()

        var thumbnailCancelled = false
        let stalled = Signal<UIImage?, NoError> { subscriber in
            subscriber.putNext(nil)
            return ActionDisposable { thumbnailCancelled = true }
        }
        images.removeAll()
        let recovered = observe(stalled)
        waitUntil { images == [2] && thumbnailCancelled }
        precondition(fallbackRequests == 2)
        recovered.dispose()

        images.removeAll()
        let stale = observe(stalled)
        stale.dispose()
        let replacement = observe(.single(3))
        spin(0.7)
        precondition(images == [3] && fallbackRequests == 2)
        replacement.dispose()
        print("Profile avatar loading: cached thumbnail, failed thumbnail, stalled thumbnail and cancelled request passed")
    }
}
