import Foundation
#if canImport(CryptoKit)
import CryptoKit
#else
// The Linux fixture supplies a content identity for the same streaming calls.
private struct SHA256 {
    private var bytes = Data()
    mutating func update(data: Data) { self.bytes.append(data) }
    func finalize() -> Data { self.bytes }
}
#endif

struct StringCodingKey: CodingKey, ExpressibleByStringLiteral {
    let stringValue: String
    let intValue: Int? = nil
    init(stringValue: String) { self.stringValue = stringValue }
    init?(intValue: Int) { return nil }
    init(stringLiteral: String) { self.init(stringValue: stringLiteral) }
}

// WALLPAPER_SETTINGS

struct LocalResource: Equatable {
    let id: EngineMediaResource.Id
}

enum MediaResourceReference {
    enum WallpaperReference { case slug(String) }

    case standalone(resource: LocalResource)
    case wallpaper(wallpaper: WallpaperReference?, resource: LocalResource)

    var resource: LocalResource {
        switch self {
        case let .standalone(resource), let .wallpaper(_, resource): return resource
        }
    }
}

struct PhotoRepresentation {
    let resource: LocalResource
}

typealias TelegramMediaImageRepresentation = PhotoRepresentation

func largestImageRepresentation(_ images: [PhotoRepresentation]) -> PhotoRepresentation? {
    return images.first
}

enum TelegramWallpaper {
    struct Gradient { let colors: [UInt32]; let settings: WallpaperSettings }
    struct File {
        let id: Int64
        let slug: String
        let file: PhotoRepresentation
        let settings: WallpaperSettings
        var isPattern = false
        var isDark = false
    }

    case builtin(WallpaperSettings)
    case color(UInt32)
    case gradient(Gradient)
    case file(File)
    case image([PhotoRepresentation], WallpaperSettings)
    case emoticon(String)

    var settings: WallpaperSettings? {
        switch self {
        case let .builtin(settings), let .image(_, settings): return settings
        case let .gradient(value): return value.settings
        case let .file(value): return value.settings
        case .color, .emoticon: return nil
        }
    }

    var isPattern: Bool {
        if case let .file(value) = self { return value.isPattern }
        return false
    }
}

struct EngineMediaResource {
    struct Id: Hashable {
        let stringRepresentation: String
    }

    struct ResourceData {
        let bytes: Data
        var isComplete = true
        var canRead = true
        func reader() -> Reader? { self.canRead ? Reader(bytes: self.bytes) : nil }
    }

    struct Reader {
        let bytes: Data
        var contentSize: Int64 { Int64(self.bytes.count) }
        func read(_ destination: UnsafeMutableRawPointer, count: Int, at offset: Int64) -> Int {
            let range = Int(offset)..<(Int(offset) + count)
            self.bytes.copyBytes(to: destination.assumingMemoryBound(to: UInt8.self), from: range)
            return count
        }
    }

    let id: Id
    init(_ resource: LocalResource) { self.id = resource.id }
}

// SETTINGS_KEY

struct ThemeGridControllerEntry {
    // ENTRY_ID

    let index: Int
    let wallpaper: TelegramWallpaper
    let isEditable: Bool
    let isSelected: Bool

    // ID_GETTER
    // ID_FUNCTION
}

// GRID_FUNCTIONS
// IMPORT_PAYLOAD
// IMPORT_FILES
// IMPORT_COMPARISON

private final class ImportStore {
    var contents: [EngineMediaResource.Id: Data] = [:]
    private var counter = 0

    func store(_ data: Data, label: String) -> LocalResource {
        let id = EngineMediaResource.Id(stringRepresentation: label)
        self.contents[id] = data
        return LocalResource(id: id)
    }

    func restorePhoto(_ value: NagramiXTransferWallpaper, media: NagramiXTransferImportFiles, section: NagramiXTransferSection = .wallpapers) throws -> TelegramWallpaper {
        guard case let .photo(file, settings) = value else { throw NagramiXTransferError.invalidArchive }
        // IMPORT_PHOTO_BODY
    }

    func storeLocal(_ bytes: Data) -> LocalResource {
        self.counter += 1
        return self.store(bytes, label: "import-\(self.counter)")
    }

    static func imageDimensions(_ data: Data) throws -> Int {
        guard !data.isEmpty else { throw NagramiXTransferError.invalidArchive }
        return 1
    }
}

private extension PhotoRepresentation {
    init(dimensions: Int, resource: LocalResource, progressiveSizes: [Int], immediateThumbnailData: Data?) {
        self.init(resource: resource)
    }
}

@main
struct WallpaperGridImportTest {
    static func main() async throws {
        let work = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
        let pixels = Data(repeating: 21, count: 160_000)
        let photo = work.appendingPathComponent("wallpaper.jpg")
        try pixels.write(to: photo)
        let settings = WallpaperSettings(blur: true, colors: [0x112233], intensity: 30, rotation: 45)
        let payload = NagramiXTransferWallpapers(originals: [:], active: .photo("asset-0", settings), enabled: false, video: nil)
        let manifest = NagramiXTransferManifest(created: Date(), account: 1, sections: [
            "wallpapers": .init(preferences: [:], payload: try JSONEncoder().encode(payload), files: ["asset-0"])
        ])
        let backup = work.appendingPathComponent("backup.zip")
        try NagramiXSettingsArchive.write(manifest, files: ["asset-0": photo], to: backup)
        let archive = try NagramiXSettingsArchive.read(backup)
        let recovered = try JSONDecoder().decode(NagramiXTransferWallpapers.self, from: archive.manifest.sections["wallpapers"]!.payload!)
        let media = NagramiXTransferImportFiles(archive: archive)
        let store = ImportStore()
        let original = PhotoRepresentation(resource: store.store(pixels, label: "gallery"))
        let originalWallpaper = TelegramWallpaper.image([original], settings)
        let remote = PhotoRepresentation(resource: store.store(pixels, label: "telegram"))
        let cloudWallpaper = TelegramWallpaper.file(.init(id: 54, slug: "forest", file: remote, settings: settings))
        let firstImport = try store.restorePhoto(recovered.active, media: media)
        let selected = try store.restorePhoto(recovered.active, media: media)
        let selectedId = ThemeGridControllerEntry.stableId(for: selected)
        precondition(selectedId != ThemeGridControllerEntry.stableId(for: firstImport))
        precondition(selected.settings == settings)

        var motion = settings
        motion.motion = true
        var blur = settings
        blur.blur = false
        var intensity = settings
        intensity.intensity = 31
        var rotation = settings
        rotation.rotation = 90
        let variants = [motion, blur, intensity, rotation].map { TelegramWallpaper.image([original], $0) }
        let variantIds = variants.map(ThemeGridControllerEntry.stableId(for:))
        precondition(Set(variantIds).count == variants.count)
        var blue = settings
        blue.colors = [0x0000ff]
        let tinted = TelegramWallpaper.file(.init(id: 54, slug: "forest", file: remote, settings: blue))
        let pattern = TelegramWallpaper.file(.init(id: 55, slug: "pattern", file: remote, settings: settings, isPattern: true))
        let otherBytes = Data(repeating: 24, count: pixels.count)
        let differentPhoto = TelegramWallpaper.image([PhotoRepresentation(resource: store.store(otherBytes, label: "other"))], settings)
        func matches(_ current: TelegramWallpaper, _ archived: NagramiXTransferWallpaper) async -> Bool {
            await nagramiXTransferWallpaperMatches(current, archived) { reference, name in
                guard let data = store.contents[reference.resource.id] else { return false }
                return (try? media.matchesPhoto(name, bytes: data)) ?? false
            }
        }

        // Reopening the exact same ZIP must compare photo bytes and rendering settings,
        // even though restoring it twice produced different local resource identifiers.
        let reopened = try NagramiXSettingsArchive.read(backup)
        let reopenedPayload = try JSONDecoder().decode(NagramiXTransferWallpapers.self, from: reopened.manifest.sections["wallpapers"]!.payload!)
        let sameRestoredPhoto = await matches(selected, reopenedPayload.active)
        let sameGalleryPhoto = await matches(originalWallpaper, reopenedPayload.active)
        let sameCloudPhoto = await matches(cloudWallpaper, reopenedPayload.active)
        let differentPhotoMatches = await matches(differentPhoto, reopenedPayload.active)
        let patternMatches = await matches(pattern, reopenedPayload.active)
        let patternBackup = NagramiXTransferWallpaper.pattern(.init(file: "asset-0", mime: "image/png", id: 55, slug: "pattern", dark: false, settings: settings))
        let samePattern = await matches(pattern, patternBackup)
        let changedPattern = await matches(pattern, .pattern(.init(file: "asset-0", mime: "image/png", id: 55,
            slug: "pattern", dark: true, settings: settings)))
        precondition(sameRestoredPhoto && sameGalleryPhoto && sameCloudPhoto)
        precondition(!differentPhotoMatches && !patternMatches && samePattern && !changedPattern)
        for variant in variants + [tinted] {
            let same = await matches(variant, reopenedPayload.active)
            precondition(!same)
        }
        let missing = TelegramWallpaper.image([PhotoRepresentation(resource: .init(id: .init(stringRepresentation: "missing")))], settings)
        let missingMatches = await matches(missing, reopenedPayload.active)
        precondition(!missingMatches)
        let themeAliases: [Int64: NagramiXTransferWallpaper] = [1: reopenedPayload.active, 2: reopenedPayload.active]
        let sameAliases = await nagramiXTransferWallpaperMapMatches([1: firstImport, 2: selected], [reopenedPayload.originals, themeAliases], matches: matches)
        let changedAlias = await nagramiXTransferWallpaperMapMatches([1: firstImport, 2: variants[0]], [reopenedPayload.originals, themeAliases], matches: matches)
        let extraWallpaper = await nagramiXTransferWallpaperMapMatches([1: firstImport, 2: selected, 3: differentPhoto], [reopenedPayload.originals, themeAliases], matches: matches)
        precondition(sameAliases && !changedAlias && !extraWallpaper)
        print("PASS: reopening the same ZIP leaves an identical photo unchanged after restore; different bytes, settings and extra theme wallpapers still differ")

        let library = [originalWallpaper, cloudWallpaper, firstImport, selected] + variants + [tinted, pattern, differentPhoto]
        let defaultWallpaper = cloudWallpaper
        let resources = themeGridUniqueWallpaperResources([selected, defaultWallpaper] + library)
        precondition(resources.count == 5)

        func entries(_ digests: [EngineMediaResource.Id: Data], deleted: Set<ThemeGridControllerEntry.StableId> = []) -> [ThemeGridControllerEntry] {
            return themeGridWallpaperEntries(selected: selected, defaultWallpaper: defaultWallpaper, wallpapers: library, deletedIds: deleted, digests: digests)
        }
        let initial = entries([:])
        precondition(initial.count == 11 && initial.filter(\.isSelected).map(\.stableId) == [selectedId])
        let digests = Dictionary(uniqueKeysWithValues: resources.map { resource in
            (resource.id, themeGridWallpaperDigest(.init(bytes: store.contents[resource.id]!))!)
        })
        let final = entries(digests)
        precondition(final.count == 8 && final.filter(\.isSelected).map(\.stableId) == [selectedId])
        precondition(final.first?.stableId == selectedId && final.first?.isEditable == false)
        precondition(final.map(\.index) == Array(final.indices))
        precondition(Set(variantIds).isSubset(of: Set(final.map(\.stableId))))
        precondition(entries(digests, deleted: [variantIds[0], selectedId]).filter(\.isSelected).map(\.stableId) == [selectedId])
        precondition(entries(digests, deleted: [variantIds[0]]).count == final.count - 1)
        precondition(themeGridWallpaperDigest(.init(bytes: pixels, isComplete: false)) == nil)
        precondition(themeGridWallpaperDigest(.init(bytes: pixels, canRead: false)) == nil)
        precondition(store.contents[themeGridWallpaperResource(selected)!.id] == pixels)
        print("ZIP imported twice: one selected photo across local and cloud entries; distinct settings, photos and patterns kept")
    }
}
