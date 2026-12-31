@main struct ScreenshotPNGTest {
    static func main() throws {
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
