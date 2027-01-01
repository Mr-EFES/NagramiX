// Exercise the production stripe loop with numbered rows in place of UIKit.
// Detect gaps, overlaps, reordering and decoding the same tall tile twice.
private typealias ShotRange = NagramiXShotRange<Int>
private struct Atomic<T> {
    let value: T
    func with(_ read: (T) -> Bool) -> Bool { read(value) }
}
private func shotPool(_ draw: () throws -> Void) rethrows { try draw() }
private var destination: StripeBitmap?
private func UIGraphicsPushContext(_ context: StripeBitmap) { destination = context }
private func UIGraphicsPopContext() { destination = nil }
private struct Image {
    let start: Int
    let height: Int
    func draw(in rect: CGRect) {
        let bitmap = destination!
        precondition(abs(rect.width * bitmap.scale - CGFloat(bitmap.width)) < 0.0001)
        let origin = Int((rect.minY * bitmap.scale).rounded())
        precondition(abs(rect.minY * bitmap.scale - CGFloat(origin)) < 0.0001)
        precondition(abs(rect.height * bitmap.scale - CGFloat(height)) < 0.0001)
        for y in max(0, origin) ..< min(bitmap.height, origin + height) {
            let at = y * bitmap.bytesPerRow
            precondition(bitmap.data!.load(fromByteOffset: at, as: Int.self) == 0, "row drawn twice")
            bitmap.data!.storeBytes(of: start + y - origin + 1, toByteOffset: at, as: Int.self)
        }
    }
}
private final class StripeBitmap {
    let data: UnsafeMutableRawPointer?
    let width: Int
    let height: Int
    var scale: CGFloat = 0
    let bytesPerRow = MemoryLayout<Int>.stride
    init?(data: UnsafeMutableRawPointer?, width: Int, height: Int, bitsPerComponent: Int,
          bytesPerRow: Int, space: Int, bitmapInfo: Int) {
        precondition((1 ... 512).contains(height))
        self.width = width
        self.height = height
        let count = self.bytesPerRow * height
        self.data = UnsafeMutableRawPointer.allocate(byteCount: count, alignment: MemoryLayout<Int>.alignment)
        self.data?.initializeMemory(as: UInt8.self, repeating: 0, count: count)
    }
    deinit { data?.deallocate() }
    func translateBy(x: CGFloat, y: CGFloat) { precondition(x == 0 && y == CGFloat(height)) }
    func scaleBy(x: CGFloat, y: CGFloat) { precondition(y == -x); scale = x }
}
private final class ShotTile {
    let frame: CGRect
    private var contents: Image?
    init(_ top: CGFloat, start: Int, height: Int, scale: CGFloat) {
        self.frame = CGRect(x: 0, y: top, width: 390, height: CGFloat(height) / scale)
        self.contents = Image(start: start, height: height)
    }
    func image() -> Image? {
        defer { contents = nil }
        return contents
    }
}
private final class ShotPNGWriter {
    enum Failure: Error { case cancelled, encodingFailed, invalidImage }
    var next = 0
    func appendRGBA(_ pixels: UnsafeRawBufferPointer, rows: Int, bytesPerRow: Int) throws {
        for y in 0 ..< rows {
            next += 1
            precondition(pixels.load(fromByteOffset: y * bytesPerRow, as: Int.self) == next, "missing or reordered row")
        }
    }
}

@main
private struct StripeTest {
    // INSERT_STRIPES

    static func main() throws {
        for scale: CGFloat in [2, 3] {
            var tiles = [ShotTile(0, start: 0, height: 20, scale: scale)]
            var pixels = 0
            var y: CGFloat = 0
            for index in 0 ..< 1_000 {
                let height = [511, 1, 513, 105, 2733, 32, 113, 596][index % 8]
                tiles.append(ShotTile(y, start: pixels, height: height, scale: scale))
                pixels += height
                y += CGFloat(height) / scale
            }
            let size = ShotRange.PNGSize(width: Int(390 * scale), height: pixels)
            let writer = ShotPNGWriter()
            do {
                try writePNGStripes(tiles[1...], size: size, scale: scale, writer: writer, stopped: Atomic(value: true))
                preconditionFailure("cancelled export")
            } catch ShotPNGWriter.Failure.cancelled {}
            precondition(writer.next == 0)
            try writePNGStripes(tiles[1...], size: size, scale: scale, writer: writer, stopped: Atomic(value: false))
            precondition(writer.next == pixels)
        }
        print("PASS: PNG stripes at 2x and 3x, fractional offsets, single decode per tile, cancellation")
    }
}
