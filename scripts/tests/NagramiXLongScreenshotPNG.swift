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
        let corrupt = url.appendingPathExtension("bad")
        defer { try? FileManager.default.removeItem(at: corrupt) }
        var copy = try Data(contentsOf: url)
        copy[77] ^= 0x80
        try copy.write(to: corrupt)
        let damaged = try ShotPNGWriter.verify(corrupt, width: width, height: height)
        precondition(!damaged)
        try copy.prefix(48).write(to: corrupt)
        let truncated = try ShotPNGWriter.verify(corrupt, width: width, height: height)
        precondition(!truncated)
    }
}
