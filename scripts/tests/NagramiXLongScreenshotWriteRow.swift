// Isolate the production row writer from chat history and navigation for iPhoneOS type checking.
private final class ShotRowProbe {
    private let io = DispatchQueue(label: "test.screenshot.writer")
    private let files = ShotFiles()!
    private let stopped = Atomic<Bool>(value: false)
    private let thumbnails = NSCache<NSString, UIImage>()
    private var cancelled: Bool { self.stopped.with { $0 } }
    private let background: UIImage
    private var partial: (image: UIImage, continuation: ShotContinuation?)?
    private let snapshotScale, width, height: CGFloat
    private var tiles: [ShotTile] = []
    private var edges: [CGFloat] = [0]
    private var busy = true
    private var onChange: (() -> Void)?

    init(background: UIImage) {
        self.background = background
        self.snapshotScale = background.scale
        self.width = background.size.width
        self.height = background.size.height
    }

    private func fail() {}
    private func pump() {}
    private var screenHeight: CGFloat { self.height }
    private var screenPreview: UIImage? { self.background }
    private var initialEnd: Int? { self.tiles.indices.last }
    private var valid: Bool { !self.cancelled }
    private func selection(_ first: Int, _ count: Int) -> [ShotTile] {
        Array(self.tiles[first ..< first + count])
    }
    // INSERT_SCREEN
    // INSERT_WRITE_ROW
}
