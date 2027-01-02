@main struct ScreenshotPNGTest {
    // A real 101-screen file without allocating a 1.2 GB backing image.
    // Encode the scanline number in every pixel so a skipped or repeated row is detectable.
    static func panorama(_ url: URL) throws {
        let width = 1170
        let height = 2532 * 101
        guard FileManager.default.createFile(atPath: url.path, contents: nil) else {
            preconditionFailure("Could not create the panorama fixture")
        }
        let file = try FileHandle(forWritingTo: url)
        let writer = try ShotPNGWriter(file: file, width: width, height: height)
        var stripe = [UInt32](repeating: 0, count: width * 512)
        for top in stride(from: 0, to: height, by: 512) {
            let count = min(512, height - top)
            for row in 0 ..< count {
                let color = (0xff000000 | UInt32(top + row)).littleEndian
                for x in 0 ..< width { stripe[row * width + x] = color }
            }
            try stripe.withUnsafeBytes { try writer.appendRGBA($0, rows: count, bytesPerRow: width * 4) }
        }
        try writer.finish()
        try file.close()
        let verified = try ShotPNGWriter.verify(url, width: width, height: height)
        precondition(verified)
        var next = 0
        try NXShotPNGReader.read(url, cancelled: { false }) { w, h, top, rows, rgba in
            precondition(w == width && h == height && top == next)
            precondition(rows == min(512, 524288 / width, height - top) && rgba.count == width * rows * 4)
            rgba.withUnsafeBytes { bytes in
                for row in 0 ..< rows {
                    let offset = ((row + 1) * width - 1) * 4
                    precondition(bytes.loadUnaligned(fromByteOffset: offset, as: UInt32.self).littleEndian == 0xff000000 | UInt32(top + row))
                }
            }
            next += rows
        }
        precondition(next == height)
    }

    static func reject(_ url: URL) throws {
        do {
            try NXShotPNGReader.read(url, cancelled: { false }) { _, _, _, _, _ in }
            preconditionFailure("An incomplete or damaged document must not be accepted")
        } catch ShotPNGWriter.Failure.invalidImage {}
    }

    static func main() throws {
        if CommandLine.arguments.count == 3 { try panorama(URL(fileURLWithPath: CommandLine.arguments[2])) }
        let url = URL(fileURLWithPath: CommandLine.arguments[1])
        let width = 17
        let height = 20_001
        let bytesPerRow = width * 4 + 12
        guard FileManager.default.createFile(atPath: url.path, contents: nil) else {
            preconditionFailure("Could not create the PNG fixture")
        }
        let file = try FileHandle(forWritingTo: url)
        let writer = try ShotPNGWriter(file: file, width: width, height: height)
        do {
            try writer.finish()
            preconditionFailure("An incomplete PNG must be rejected")
        } catch ShotPNGWriter.Failure.invalidImage {}

        var state: UInt32 = 0x13495a77
        for top in stride(from: 0, to: height, by: 113) {
            let rows = min(113, height - top)
            var pixels = [UInt8](repeating: 0xaa, count: bytesPerRow * rows)
            for row in 0..<rows {
                for byte in 0..<(width * 4) {
                    state = 1_664_525 &* state &+ 1_013_904_223
                    pixels[row * bytesPerRow + byte] = UInt8(truncatingIfNeeded: state >> 24)
                }
            }
            try pixels.withUnsafeBytes { try writer.appendRGBA($0, rows: rows, bytesPerRow: bytesPerRow) }
        }
        try writer.finish()
        try file.close()
        let verified = try ShotPNGWriter.verify(url, width: width, height: height)
        let mismatched = try ShotPNGWriter.verify(url, width: width + 1, height: height)
        precondition(verified && !mismatched)
        var next = 0
        state = 0x13495a77
        try NXShotPNGReader.read(url, cancelled: { false }) { w, h, top, rows, rgba in
            precondition(w == width && h == height && top == next && rgba.count == width * rows * 4)
            for byte in rgba {
                state = 1_664_525 &* state &+ 1_013_904_223
                precondition(byte == UInt8(truncatingIfNeeded: state >> 24))
            }
            next += rows
        }
        precondition(next == height)
        var delivered = 0
        do {
            try NXShotPNGReader.read(url, cancelled: { delivered > 0 }) { _, _, _, _, _ in delivered += 1 }
            preconditionFailure("The decoder ignored cancellation")
        } catch ShotPNGWriter.Failure.cancelled { precondition(delivered == 1) }
        let corrupt = url.appendingPathExtension("bad")
        defer { try? FileManager.default.removeItem(at: corrupt) }
        var copy = try Data(contentsOf: url)
        try copy.dropLast().write(to: corrupt)
        try reject(corrupt)
        try (copy + Data([1])).write(to: corrupt)
        try reject(corrupt)
        copy[77] ^= 0x80
        try copy.write(to: corrupt)
        try reject(corrupt)
        let damaged = try ShotPNGWriter.verify(corrupt, width: width, height: height)
        precondition(!damaged)
        try copy.prefix(48).write(to: corrupt)
        try reject(corrupt)
        let truncated = try ShotPNGWriter.verify(corrupt, width: width, height: height)
        precondition(!truncated)
    }
}
