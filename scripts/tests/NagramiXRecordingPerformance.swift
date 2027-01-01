// Foundation-only probes. The editor methods and caches come from the overlay.
// AVFoundation, UIKit, and real display ticks still require the device tests.
private final class SharedDisplayLinkDriver {
    static let shared = SharedDisplayLinkDriver()
    final class Link {
        var callback: ((CGFloat) -> Void)?
        func invalidate() { callback = nil }
    }
    var links: [Link] = []
    func add(_ callback: @escaping (CGFloat) -> Void) -> Link {
        let link = Link()
        link.callback = callback
        links.append(link)
        return link
    }
    func tick() {
        let current = links
        links.removeAll()
        for link in current { link.callback?(1 / 60) }
    }
}

private struct UIImage {
    struct Pixels {
        let bytesPerRow = 240 * 4
        let height = 240
    }
    var cgImage: Pixels? = Pixels()
}

private struct CMTime: Equatable {
    let seconds: Double
    let preferredTimescale: Int
    static let zero = CMTime(seconds: 0, preferredTimescale: 1)
}

private final class Player {
    var seeks: [Double] = []
    func pause() {}
    func seek(to: CMTime, toleranceBefore: CMTime, toleranceAfter: CMTime) {
        precondition(toleranceBefore == .zero && toleranceAfter == .zero && to.preferredTimescale == 60000)
        seeks.append(to.seconds)
    }
}

private final class Editor {
    enum Tool { case trim, blur }
    var tool = Tool.trim
    var active: Int?
    var reviewing = false
    var edit = NXRecordingEdit(trim: 0 ... 100)
    let full = 0.0 ... 100.0
    var position = 0.0
    let updates = NXRecordingUpdates()
    let player = Player()
    var renders = 0, displays = 0
    func updateComposition() { renders += 1 }
    func display() { displays += 1 }
    func checkpoint() {}
    func commit() {
        updates.cancel()
        updateComposition()
        seek(position)
    }
    // PREVIEW_METHODS

    func check() {
        let driver = SharedDisplayLinkDriver.shared
        for frame in 0 ..< 100 {
            for n in 0 ..< 100 {
                scrub(Double(frame) + Double(n) / 100, handle: nil, ended: false)
                requestPreview(seek: false, composition: true)
            }
            precondition(driver.links.count == 1)
            driver.tick()
            precondition(displays == frame + 1 && renders == displays && player.seeks.count == displays)
            precondition(player.seeks.last == Double(frame) + 0.99)
        }
        scrub(0.1, handle: nil, ended: false)
        scrub(12.345, handle: nil, ended: true)
        driver.tick()
        precondition(player.seeks.count == 101 && player.seeks.last == 12.345)
        edit.layers.append(.init(kind: .avatar, rect: NXRecordingEdit.unit, range: 0 ... 100))
        active = 0
        tool = .blur
        scrub(7.5, handle: true, ended: false)
        scrub(9.25, handle: true, ended: true)
        driver.tick()
        precondition(edit.layers[0].range.lowerBound == 9.25 && player.seeks.last == 9.25)
        precondition(player.seeks.count == 102 && renders == 101)
        scrub(11, handle: nil, ended: false)
        updates.cancel()
        driver.tick()
        precondition(player.seeks.count == 102)
    }
}

@main private struct Check {
    // ARTWORK

    static func main() throws {
        Editor().check()
        let layer = NXRecordingEdit.Layer(kind: .caption, rect: NXRecordingEdit.unit, range: 0 ... 10)
        var moved = layer
        moved.rect.origin.x = 0.25
        moved.motion(true, at: 2)
        precondition(sameArtwork(layer, moved))
        for change in 0 ... 7 {
            var changed = moved
            switch change {
            case 0: changed.kind = .arrow
            case 1: changed.rect.size.width /= 2
            case 2: changed.flipX.toggle()
            case 3: changed.flipY.toggle()
            case 4: changed.text = "X"
            case 5: changed.weight = 1
            case 6: changed.color += 1
            default: changed.background.toggle()
            }
            precondition(!sameArtwork(layer, changed))
        }
        let cache = NXRecordingPosters()
        precondition(cache.queue.maxConcurrentOperationCount == 1)
        let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: file) }
        var decodes = 0
        func decode() -> NXRecordingPosters.Poster {
            decodes += 1
            return .init(UIImage(), seconds: decodes)
        }
        try Data([1]).write(to: file)
        for _ in 0 ..< 100 {
            precondition(cache.poster(at: file, decode: decode)?.seconds == 1)
        }
        try Data([2]).write(to: file, options: .atomic)
        precondition(cache.poster(at: file, decode: decode)?.seconds == 2)
        try Data([3]).write(to: file, options: .atomic)
        let raced = cache.poster(at: file) {
            try! Data([4]).write(to: file, options: .atomic)
            return decode()
        }
        precondition(raced == nil && cache.poster(at: file, decode: decode)?.seconds == 4)
        try FileManager.default.removeItem(at: file)
        precondition(cache.poster(at: file, decode: decode) == nil && decodes == 4)
        print("Recording preview: 10000 moves, 100 ticks, exact final seek, mask range, artwork reuse, poster hit, replacement and deletion passed")
    }
}
