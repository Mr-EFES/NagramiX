// Host types for the production row identity and pixel seam calculations.
private struct EngineMessage { typealias Index = Int }
private struct EngineRawMessage {
    let stableId: UInt32
    let stableVersion: UInt32
}
private struct UIImage {
    let size: CGSize
    let scale: CGFloat
}

// INSERT_LIVE_TYPES

@main
private struct LongScreenshotLiveTests {
    // INSERT_OBSERVED_KEY

    static func main() {
        let photo = UIImage(size: CGSize(width: 390, height: 311), scale: 3)
        let seam = ShotContinuation(height: 510, origin: 0)
        let live = ShotLiveRow(indices: [7, 8], versions: [3, 5], continuation: seam, image: photo)
        precondition(live.matches(live))
        precondition(!live.matches(.init(indices: [8, 7], versions: [3, 5], continuation: seam, image: photo)))
        precondition(!live.matches(.init(indices: [7, 8], versions: [3, 6], continuation: seam, image: photo)))
        precondition(!live.matches(.init(indices: [7, 8], versions: [3, 5], continuation: nil, image: photo)))
        precondition(!live.matches(.init(indices: [7, 8], versions: [3, 5], continuation: seam,
            image: UIImage(size: photo.size, scale: 2))))
        precondition(!live.matches(.init(indices: [7, 8], versions: [3, 5], continuation: seam,
            image: UIImage(size: CGSize(width: 390, height: 310), scale: 3))))
        for scale: CGFloat in [2, 3] {
            for origin: CGFloat in [-72, 0, 100, 1 / scale] {
                let continuation = ShotContinuation(height: 510, origin: origin)
                let end = continuation.joinedHeight(body: 510, captured: 311, scale: scale)!
                precondition(abs(end * scale - (510 + origin) * scale) < 0.0001)
                precondition(continuation.joinedHeight(body: 520, captured: 311, scale: scale) == nil)
                precondition(continuation.joinedHeight(body: 510, captured: 800, scale: scale) == nil)
            }
        }
        let theme = NSObject()
        let other = NSObject()
        let a = EngineRawMessage(stableId: 1, stableVersion: 3)
        let b = EngineRawMessage(stableId: 2, stableVersion: 4)
        let c = EngineRawMessage(stableId: 3, stableVersion: 5)
        func key(_ message: EngineRawMessage, after: EngineRawMessage = c, read: Bool = false,
                 width: CGFloat = 390, scale: CGFloat = 3, style: NSObject = theme) -> String {
            return observedKey(a, message, after, read: read, presentation: ObjectIdentifier(style), width: width, scale: scale)
        }
        let edited = EngineRawMessage(stableId: 2, stableVersion: 5)
        let keys = [key(b), key(edited), key(b, after: a), key(b, read: true), key(b, width: 430),
                    key(b, scale: 2), key(b, style: other)]
        precondition(Set(keys).count == keys.count)
        print("Long screenshot live rows: seam, album order, revision, appearance, scale and neighbours passed")
    }
}
