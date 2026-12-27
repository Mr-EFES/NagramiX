// Keep the production tile replacement and dispatch order. Only the screen
// and PNG encoder are substituted with distinguishable bytes in this test.
#if os(Linux)
private func autoreleasepool<T>(invoking work: () -> T) -> T { work() }
#endif
private struct UIImage {
    let payload: Data
    func pngData() -> Data? { self.payload }
    init(_ data: Data) { self.payload = data }
    init?(contentsOfFile path: String) {
        guard let bytes = try? Data(contentsOf: URL(fileURLWithPath: path)) else { return nil }
        self.payload = bytes
    }
}
private final class UIImageView {
    weak var superview: UIImageView?
    var image: UIImage?
}
private final class Surface {
    let canvas = UIImageView()
    func detach() { canvas.superview = nil }
}
private enum ShotHierarchy {
    static func image(_ canvas: UIImageView, scale: CGFloat, afterLayout: Bool) -> UIImage? {
        precondition(scale == 3 && afterLayout)
        return canvas.image
    }
}
private struct Flag {
    let value: Bool
    func with(_ read: (Bool) -> Bool) -> Bool { read(value) }
}
private struct Directory { let folder: URL }

// INSERT_TILE

@main
private final class FreezeTest {
    private var staged: [Int: Surface] = [:]
    private let files = Directory(folder: FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString))
    private let io = DispatchQueue(label: "FreezeTest")
    private let stopped = Flag(value: false)
    private let valid = true
    private let snapshotScale: CGFloat = 3
    private var tiles: [ShotTile] = []
    private var previewGeneration = 0
    private func fail() { preconditionFailure("Atomic tile write failed") }
    private func load(_ range: Range<Int>, for view: UIImageView) {
        precondition(range.count == 1)
        view.image = self.tiles[range.lowerBound].image()
    }

    // INSERT_FREEZE

    private func exercise() throws {
        try FileManager.default.createDirectory(at: files.folder, withIntermediateDirectories: false)
        defer { try? FileManager.default.removeItem(at: files.folder) }
        let original = Data([0, 0, 0])
        let updated = Data([218, 29, 224])
        let date = Date()
        let frame = CGRect(x: 0, y: 120, width: 390, height: 240)
        let view = UIImageView()
        for index in 0 ..< 2 {
            let url = files.folder.appendingPathComponent("\(index).png")
            try original.write(to: url)
            tiles.append(ShotTile(url: url, frame: frame, date: date))
            let surface = Surface()
            staged[index] = surface
            surface.canvas.superview = view
            if index == 0 { surface.canvas.image = UIImage(updated) }
        }
        let oldURL = tiles[0].url
        freeze(0, from: UIImageView())
        precondition(tiles[0].url == oldURL && staged.count == 2)
        io.suspend()
        freeze(0, from: view)
        precondition(tiles[0].url != oldURL && tiles[0].image() == nil)
        precondition(tiles[0].date == date && tiles[0].frame == frame && view.image?.payload == updated)
        freeze(0, from: view)
        precondition(previewGeneration == 1)
        io.resume()
        let exported = io.sync { tiles[0].image()?.payload }
        precondition(exported == updated && !FileManager.default.fileExists(atPath: oldURL.path))
        freeze(1, from: view)
        precondition(view.image?.payload == original && previewGeneration == 1 && staged.isEmpty)
        print("Long screenshot tiles: reused view, queued export, atomic replacement and capture fallback passed")
    }
    static func main() throws { try FreezeTest().exercise() }
}
