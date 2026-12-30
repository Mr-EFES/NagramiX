// Run the real preview resolver against small in-memory Telegram records.
// Paths encode the width of a locally decodable image. No device or network.
private enum EngineMessage { typealias Id = Int }
private enum EngineMediaResource { typealias Id = Int }
private struct EngineRawMediaResource { let id: Int }
private struct TelegramMediaImageRepresentation {
    let resource: EngineRawMediaResource
    var dimensions: (width: Int, height: Int) { (resource.id, resource.id) }
    init(_ width: Int) { resource = EngineRawMediaResource(id: width) }
}
private protocol EngineRawMedia {}
private struct TelegramMediaImage: EngineRawMedia {
    var representations: [TelegramMediaImageRepresentation]
    init(_ sizes: [Int]) { representations = sizes.map(TelegramMediaImageRepresentation.init) }
}
private struct TelegramMediaFile: EngineRawMedia {
    enum Attribute { case Sticker(String, String?, String?) }
    var isSticker = false
    var isVideoSticker = false
    var isAnimatedSticker = false
    var isStaticSticker = false
    var isVideo = false
    var isAnimated = false
    var isInstantVideo = false
    var attributes: [Attribute] = []
    var previewRepresentations: [TelegramMediaImageRepresentation] = []
    var resource = EngineRawMediaResource(id: 0)
    var videoCover: TelegramMediaImage?
}
private struct TelegramMediaWebpage: EngineRawMedia {
    struct Payload { let image: TelegramMediaImage?; let file: TelegramMediaFile? }
    enum Content { case Loaded(Payload), Pending }
    let content: Content
}
private struct MediaSpoilerMessageAttribute {}
private struct EngineRawMessageHistoryEntry {
    var message: Self { self }
    let id: Int
    var attributes: [Any] = []
    let media: [EngineRawMedia]
}

private typealias CFString = String
private typealias CFDictionary = [String: Any]
private typealias CFURL = URL
private let kCGImageSourceCreateThumbnailFromImageAlways = "downsample"
private let kCGImageSourceCreateThumbnailWithTransform = "orientation"
private let kCGImageSourceThumbnailMaxPixelSize = "limit"
private func CGImageSourceCreateWithURL(_ url: URL, _ options: Int?) -> Int? { Int(url.lastPathComponent) }
private func CGImageSourceCreateThumbnailAtIndex(_ source: Int, _ index: Int, _ options: CFDictionary) -> Int? {
    precondition(index == 0 && options["orientation"] as? Bool == true)
    return min(source, options["limit"] as! Int)
}
private struct UIImage {
    let cgImage: Int
    var size: CGSize { CGSize(width: cgImage, height: cgImage) }
}
private struct CMTime { let value: Int; let timescale: Int }
private struct AVURLAsset { let url: URL }
private final class AVAssetImageGenerator {
    let asset: AVURLAsset
    var appliesPreferredTrackTransform = false
    var maximumSize = CGSize.zero
    init(asset: AVURLAsset) { self.asset = asset }
    func copyCGImage(at time: CMTime, actualTime: Int?) throws -> Int {
        precondition(appliesPreferredTrackTransform && maximumSize.width == 1170)
        return Int(asset.url.lastPathComponent)!
    }
}

@main
private final class MediaTest {
    private var template: MediaTest { self }
    private var context: MediaTest { self }
    private var engine: MediaTest { self }
    private var resources: MediaTest { self }
    private var strings: MediaTest { self }
    private let Message_Photo = "photo"
    private let Message_Video = "video"
    private let Message_VideoMessage = "round"
    private let Message_Sticker = "sticker"
    private let width: CGFloat = 390
    private let snapshotScale: CGFloat = 3
    private var reads: [Int] = []
    private var cached: Set<Int> = [160, 320, 640, 720, 1280]
    private func completedResourcePath(id: Int) -> String? {
        reads.append(id)
        return cached.contains(id) ? "/fixture/\(id)" : nil
    }

    // INSERT_MEDIA_RESOLVER

    private func check() {
        let photo = TelegramMediaImage([640, 160, 1280])
        let movie = TelegramMediaFile(isVideo: true, isInstantVideo: true,
            previewRepresentations: [.init(160)], resource: .init(id: 720))
        let page = TelegramMediaWebpage(content: .Loaded(.init(image: TelegramMediaImage([320]), file: nil)))
        let sticker = TelegramMediaFile(isAnimatedSticker: true, attributes: [.Sticker("🎯", nil, nil)])
        let unavailable = TelegramMediaImage([960])
        let rows: [EngineRawMessageHistoryEntry] = [
            .init(id: 1, media: [photo]), .init(id: 2, media: [movie]), .init(id: 3, media: [page]),
            .init(id: 4, media: [sticker]), .init(id: 5, media: [unavailable]),
            .init(id: 6, attributes: [MediaSpoilerMessageAttribute()], media: [TelegramMediaImage([777])])
        ]
        let images = mediaPreviews(rows)
        precondition(images.map { $0.id } == [1, 2, 3, 4, 5])
        precondition(images.map { $0.thumbnail?.cgImage } == [1170, 720, 320, nil, nil])
        precondition(images.map { $0.label } == ["photo", "round", "photo", "🎯", "photo"])
        precondition(images[1].kind == .round && images[3].kind == .sticker)
        precondition(!reads.contains(777))
        cached.insert(960)
        precondition(mediaPreviews([rows[4]]).first?.thumbnail?.cgImage == 960)
        print("Media: largest cached photo, round video frame, web preview, sticker, late image and untouched spoiler passed")
    }
    static func main() { MediaTest().check() }
}
