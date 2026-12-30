// Keep the production page buffer, page breaks, drawing order and finish path.
// Only the graphics sink is substituted. CI separately checks the iOS API calls.
private typealias ShotRange = NagramiXShotRange<Int>
private struct ImageProbe {
    let width: Int
    let height: Int
    let id: Int
}
private struct UIImage { let cgImage: ImageProbe? }
private struct ConsumerProbe {
    let data: NSMutableData
    init?(data: NSMutableData) { self.data = data }
}
private final class ContextProbe {
    static var drawn = 0
    static var pages = 0
    static var total: CGFloat = 0
    private var remaining: CGFloat = 0
    private let data: NSMutableData
    init?(consumer: ConsumerProbe, mediaBox: inout CGRect, _ options: Int?) {
        self.data = consumer.data
    }
    func beginPDFPage(_ dict: [String: Data]) {
        precondition(remaining == 0)
        var box = CGRect.zero
        let bytes = dict["bounds"]!
        _ = withUnsafeMutableBytes(of: &box) { bytes.copyBytes(to: $0) }
        precondition(box.width == 390 && box.height > 0 && box.height <= 6144)
        remaining = box.height
        Self.total += box.height
        Self.pages += 1
    }
    func draw(_ image: ImageProbe, in rect: CGRect) {
        precondition(image.id == Self.drawn && rect.width == 390 && rect.maxY == remaining)
        remaining = rect.minY
        Self.drawn += 1
    }
    func endPDFPage() { precondition(remaining == 0) }
    func closePDF() { self.data.append(Data([1, 2, 3])) }
}

// INSERT_SYSTEM_STREAM
// INSERT_DELIVERY

@main
private struct SystemPDFTests {
    static func main() {
        let empty = ShotSystemPDF(width: 390)!
        precondition(!empty.append(UIImage(cgImage: nil), frame: .zero))
        precondition(empty.finish(viewportHeight: 700, topOffset: 0) == nil)
        let stream = ShotSystemPDF(width: 390)!
        var y: CGFloat = 0
        for id in 0 ..< 20_000 {
            let h = id < 3 ? 800 : (id % 4 + 1) * 55
            let image = ImageProbe(width: 1170, height: h * 3, id: id)
            let frame = CGRect(x: 0, y: y, width: 390, height: CGFloat(h))
            precondition(stream.append(UIImage(cgImage: image), frame: frame))
            y = frame.maxY
            if id == 2 { precondition(ContextProbe.pages == 1 && ContextProbe.drawn == 2) }
        }
        let result = stream.finish(viewportHeight: 700, topOffset: 50)!
        precondition(result.0 == Data([1, 2, 3]))
        precondition(result.1 == CGRect(x: 0, y: 850, width: 390, height: 700))
        precondition(ContextProbe.total == y && ContextProbe.drawn == 20_000)
        precondition(stream.finish(viewportHeight: 700, topOffset: 50) == nil)
        precondition(!ShotRange.needsPageBreak(height: 6144, pixels: 8_000_000))
        precondition(ShotRange.needsPageBreak(height: 6145, pixels: 1))
        precondition(ShotRange.needsPageBreak(height: 1, pixels: 8_000_001))
        precondition(ShotRange.preferNative(still: nil, native: 320))
        precondition(ShotRange.preferNative(still: 24, native: 320))
        precondition(!ShotRange.preferNative(still: 640, native: 320))
        precondition(!ShotRange.preferNative(still: nil, native: 24))
        precondition(!ShotRange.preferNative(still: nil, native: nil))
        var replies: [Data] = []
        for id: UInt8 in [1, 2] {
            let reply = Delivery { replies.append($0) }
            reply.resolve(Data([id]))
            reply.resolve(Data([3]))
        }
        precondition(replies == [Data([1]), Data([2])])
        print("System PDF: 20,000 contiguous rows, bounded pages, first viewport, single delivery and preview priority passed")
    }
}
