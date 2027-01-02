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

// Collect the real prepareMedia requests. Each test row uses its ID as the peer.
private extension Int {
    var peerId: Int { self }
}
private enum MediaResourceReference { case standalone(resource: EngineRawMediaResource) }
private enum UserLocation { case peer(Int) }
private enum ContentType { case other }
private struct Request {
    let resource: Int
    func start() -> Int { resource }
}
private final class DisposableSet {
    var started: [Int] = []
    func add(_ id: Int) { started.append(id) }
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
    private func completedResourcePath(id: Int, pathExtension: String? = nil) -> String? {
        reads.append(id)
        return cached.contains(id) ? "/fixture/\(id)" : nil
    }

    private var fetches: MediaTest { self }
    private var downloads: DisposableSet?
    private var peers: [Int] = []
    private func set(_ requests: DisposableSet?) { downloads = requests }
    private func fetch(reference: MediaResourceReference, userLocation: UserLocation, userContentType: ContentType) -> Request {
        switch userLocation { case let .peer(peer): peers.append(peer) }
        switch reference { case let .standalone(resource): return Request(resource: resource.id) }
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
        precondition(images.map { $0.ready } == [true, true, true, false, false])
        let small = TelegramMediaImage([160])
        precondition(!mediaPreviews([.init(id: 7, media: [small])])[0].ready)
        let posterOnly = TelegramMediaFile(isVideo: true, isInstantVideo: true,
            previewRepresentations: [.init(160)], resource: .init(id: 4096))
        let poster = mediaPreviews([.init(id: 10, media: [posterOnly])])[0]
        precondition(poster.ready && poster.thumbnail?.cgImage == 160)
        let withCover = TelegramMediaFile(isVideo: true, isInstantVideo: true,
            previewRepresentations: [.init(320)], resource: .init(id: 4096), videoCover: small)
        precondition(mediaPreviews([.init(id: 11, media: [withCover])])[0].thumbnail?.cgImage == 320)
        let covered = TelegramMediaFile(isVideo: true, previewRepresentations: [.init(320)], resource: .init(id: 720))
        precondition(mediaPreviews([.init(id: 8, media: [covered])])[0].thumbnail?.cgImage == 720)
        let remoteMovie = TelegramMediaFile(isVideo: true, previewRepresentations: [.init(240), .init(800)],
            resource: .init(id: 4096), videoCover: TelegramMediaImage([480, 1920, 1200]))
        let remoteSticker = TelegramMediaFile(isSticker: true, isStaticSticker: true, resource: .init(id: 512))
        let remotePage = TelegramMediaWebpage(content: .Loaded(.init(image: TelegramMediaImage([240]), file: nil)))
        let remote = mediaPreviews([.init(id: 9, media: [remoteMovie, remoteSticker, remotePage])])
        prepareMedia(images + remote)
        precondition(downloads?.started == [960, 1200, 512, 240])
        precondition(peers == [5, 9, 9, 9])
        // No movie original, hidden spoiler or previously available image is requested.
        cached.insert(960)
        prepareMedia(mediaPreviews(rows))
        precondition(downloads?.started.isEmpty == true)
        precondition(mediaPreviews([rows[4]]).first?.thumbnail?.cgImage == 960)
        print("Media: largest cached photo, round video frame, web preview, sticker, cover-only fetch, late image and untouched spoiler passed")
    }
    static func main() { MediaTest().check() }
}
