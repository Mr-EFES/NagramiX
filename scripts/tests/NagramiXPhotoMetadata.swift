import Foundation
#if canImport(ImageIO)
import ImageIO
import CoreGraphics
#endif

struct EngineRawMediaResourceId: Equatable { let value: String; init(_ value: String) { self.value = value } }
protocol EngineRawMediaResource {}
protocol TelegramMediaResource: EngineRawMediaResource {}

final class EnginePostboxEncoder {
    var values: [String: Any] = [:]
    func encodeString(_ value: String, forKey key: String) { self.values[key] = value }
    func encodeInt64(_ value: Int64, forKey key: String) { self.values[key] = value }
    func encodeInt32(_ value: Int32, forKey key: String) { self.values[key] = value }
    func encodeBool(_ value: Bool, forKey key: String) { self.values[key] = value }
    func encodeNil(forKey key: String) { self.values[key] = nil }
}

final class EnginePostboxDecoder {
    let values: [String: Any]
    init(_ values: [String: Any]) { self.values = values }
    func decodeStringForKey(_ key: String, orElse other: String) -> String { self.values[key] as? String ?? other }
    func decodeInt64ForKey(_ key: String, orElse other: Int64) -> Int64 { self.values[key] as? Int64 ?? other }
    func decodeOptionalInt32ForKey(_ key: String) -> Int32? { self.values[key] as? Int32 }
    func decodeBoolForKey(_ key: String, orElse other: Bool) -> Bool { self.values[key] as? Bool ?? other }
}

struct ChatMediaSendItem {
    enum Source {
        case libraryAsset(String, CGSize, Bool, Double)
        case image, imageFile, livePhoto, tempVideo, gifAsset, prebuilt
    }
    let source: Source
    var options = ChatMediaSendItemOptions()
}

private let defaultsSuite = CommandLine.arguments[2]
private let photoDefaults = UserDefaults(suiteName: defaultsSuite)!

private func segment(_ marker: UInt8, _ payload: Data) -> Data {
    let length = payload.count + 2
    return Data([0xff, marker, UInt8(length >> 8), UInt8(length & 255)]) + payload
}

private func checkJPEG(_ jpeg: Data, progressive: Bool) {
    let metadata = segment(0xe1, Data("Exif\0\0GPSLatitude=10; DateTimeOriginal=2026:02:09; Make=Camera".utf8))
        + segment(0xe1, Data("http://ns.adobe.com/xap/1.0/\0camera xmp".utf8))
        + segment(0xed, Data("Photoshop 3.0\0IPTC author".utf8))
        + segment(0xfe, Data("private comment".utf8))
        + segment(0xe0, Data("JFXX\0private thumbnail".utf8))
    let source = jpeg.prefix(2) + metadata + jpeg.dropFirst(2)
    let suspectedTrailingData = source + Data("extra trailing metadata".utf8)
    precondition(nagramiXStripJPEGMetadata(source) == jpeg)
    precondition(nagramiXStripJPEGMetadata(suspectedTrailingData) == jpeg)
    precondition(nagramiXStripJPEGMetadata(jpeg) == jpeg)
    precondition(nagramiXStripJPEGMetadata(Data(source.dropLast(2))) == nil)
    precondition(nagramiXStripJPEGMetadata(Data([255, 216, 255, 225, 0, 1, 255, 217])) == nil)
    precondition(nagramiXStripJPEGMetadata(Data([255, 216, 255, 225, 0, 40, 255, 217])) == nil)
    precondition(nagramiXStripJPEGMetadata(Data([255, 216, 255, 217])) == nil)
    precondition(nagramiXStripJPEGMetadata(Data("not a photo".utf8)) == nil)

    let renderingProfile = segment(0xe2, Data("ICC_PROFILE\0".utf8) + Data([1, 1]))
    let withProfile = jpeg.prefix(2) + renderingProfile + jpeg.dropFirst(2)
    precondition(nagramiXStripJPEGMetadata(withProfile) == withProfile)
    if progressive {
        let marker = Data([0xff, 0xda])
        let first = jpeg.range(of: marker)!
        let second = jpeg.range(of: marker, in: first.upperBound..<jpeg.endIndex)!
        let betweenScans = jpeg.prefix(second.lowerBound) + metadata + jpeg.dropFirst(second.lowerBound)
        precondition(nagramiXStripJPEGMetadata(betweenScans) == jpeg)
    }
}

private func checkResource() {
    let legacy = PhotoLibraryMediaResource(decoder: EnginePostboxDecoder(["i": "asset", "uid": Int64(17), "q": Int32(77)]))
    precondition(legacy.removePhotoMetadata == nil && legacy.quality == 77)
    precondition(legacy.id.value == "ph-asset-17")
    for strip in [true, false] {
        let queued = PhotoLibraryMediaResource(localIdentifier: "asset", uniqueId: 17, quality: 77, forceHd: true, removePhotoMetadata: strip)
        let encoder = EnginePostboxEncoder()
        queued.encode(encoder)
        let decoded = PhotoLibraryMediaResource(decoder: EnginePostboxDecoder(encoder.values))
        precondition(decoded.removePhotoMetadata == strip && decoded.quality == 77 && decoded.forceHd)
        precondition(decoded.isEqual(to: queued) && decoded.id != legacy.id)
        let otherPolicy = PhotoLibraryMediaResource(localIdentifier: "asset", uniqueId: 17, quality: 77, forceHd: true, removePhotoMetadata: !strip)
        precondition(!decoded.isEqual(to: otherPolicy) && decoded.id != otherPolicy.id)
    }
}

private func checkOptions() {
    let items = [
        ChatMediaSendItem(source: .libraryAsset("photo", CGSize(width: 640, height: 480), false, 0)),
        ChatMediaSendItem(source: .image), ChatMediaSendItem(source: .imageFile),
        ChatMediaSendItem(source: .libraryAsset("video", .zero, true, 5)), ChatMediaSendItem(source: .prebuilt),
        ChatMediaSendItem(source: .livePhoto),
    ]
    for maximum in [false, true] {
        for strip in [true, false] {
            var settings = NagramiXMediaSettings.default
            settings.highQualityPhotos = maximum
            settings.sendLargePhotos = false
            settings.photoQuality = 73
            settings.removePhotoMetadata = strip
            let result = nagramiXPhotoSendOptions(items: items, global: ChatMediaSendGlobalOptions(grouping: true), settings: settings)
            for index in [0, 1, 2, 5] {
                precondition(result.items[index].options.nagramiXRemovePhotoMetadata == strip)
                precondition(result.items[index].options.nagramiXPhotoQuality == (maximum ? 100 : 73))
            }
            precondition(result.global.forceHd == maximum)
            for index in [3, 4] {
                precondition(result.items[index].options.nagramiXRemovePhotoMetadata == nil)
            }
        }
    }
}

#if canImport(ImageIO)
private func checkImageIO(_ jpeg: Data) {
    let source = CGImageSourceCreateWithData(jpeg as CFData, nil)!
    let image = CGImageSourceCreateImageAtIndex(source, 0, nil)!
    let taggedData = NSMutableData()
    let destination = CGImageDestinationCreateWithData(taggedData as CFMutableData, "public.jpeg" as CFString, 1, nil)!
    let properties: [String: Any] = [
        kCGImagePropertyTIFFDictionary as String: [kCGImagePropertyTIFFMake as String: "FixtureCamera"],
        kCGImagePropertyExifDictionary as String: [kCGImagePropertyExifDateTimeOriginal as String: "2026:02:09 10:11:12"],
        kCGImagePropertyGPSDictionary as String: [
            kCGImagePropertyGPSLatitude as String: 41.5, kCGImagePropertyGPSLatitudeRef as String: "N",
            kCGImagePropertyGPSLongitude as String: 17.2, kCGImagePropertyGPSLongitudeRef as String: "E"
        ]
    ]
    CGImageDestinationAddImage(destination, image, properties as CFDictionary)
    precondition(CGImageDestinationFinalize(destination))
    let tagged = taggedData as Data
    let clean = nagramiXStripJPEGMetadata(tagged)!
    let cleanedSource = CGImageSourceCreateWithData(clean as CFData, nil)!
    let cleanedImage = CGImageSourceCreateImageAtIndex(cleanedSource, 0, nil)!
    precondition(cleanedImage.width == image.width && cleanedImage.height == image.height)
    let cleanProperties = CGImageSourceCopyPropertiesAtIndex(cleanedSource, 0, nil) as! [String: Any]
    precondition(cleanProperties[kCGImagePropertyGPSDictionary as String] == nil)
    precondition(nagramiXPhotoCaptureMetadata(cleanedSource) == nil)

    let capture = nagramiXPhotoCaptureMetadata(CGImageSourceCreateWithData(tagged as CFData, nil)!)!
    let restored = nagramiXJPEGWithPhotoCaptureMetadata(clean, metadata: capture)
    precondition(restored != clean)
    let restoredSource = CGImageSourceCreateWithData(restored as CFData, nil)!
    precondition(nagramiXPhotoCaptureMetadata(restoredSource) != nil)
    print("ImageIO: real tagged JPEG cleaned and capture tags restored on explicit opt-out")
}
#endif

@main struct PhotoMetadataTests {
    static func main() {
        let key = "nagramix.photos.removeMetadata"
        switch CommandLine.arguments[1] {
        case "fresh":
            photoDefaults.removePersistentDomain(forName: defaultsSuite)
            precondition(photoDefaults.object(forKey: key) == nil)
            precondition(NagramiXMediaSettings.current.removePhotoMetadata)
            let baseline = Data(base64Encoded: "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAUEBAUEAwUFBAUGBgUGCA4JCAcHCBEMDQoOFBEVFBMRExMWGB8bFhceFxMTGyUcHiAhIyMjFRomKSYiKR8iIyL/2wBDAQYGBggHCBAJCRAiFhMWIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiL/wAARCAAMABADASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDxTRPAayRh5IwFAySRXc6b4Giwu21AJ6Bhkn8B/jXo2kaXaraQHywQAzYPqBx/Ou003TLZ/M3JnG305Jx/j9OBXNLNKVHDwXJdtauyd/d5uu2jW2t79NDzeGeKMQ2tz//Z")!
            let progressive = Data(base64Encoded: "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAUEBAUEAwUFBAUGBgUGCA4JCAcHCBEMDQoOFBEVFBMRExMWGB8bFhceFxMTGyUcHiAhIyMjFRomKSYiKR8iIyL/2wBDAQYGBggHCBAJCRAiFhMWIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiIiL/wgARCAAMABADASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAABQb/xAAVAQEBAAAAAAAAAAAAAAAAAAADBP/aAAwDAQACEAMQAAABiXaNopv/xAAaEAABBQEAAAAAAAAAAAAAAAADAAECBBES/9oACAEBAAEFAg0NYdFkIUeRjiv/xAAWEQEBAQAAAAAAAAAAAAAAAAAFAAP/2gAIAQMBAT8BMU0v/8QAGxEAAgEFAAAAAAAAAAAAAAAAAQIRAAMEIfD/2gAIAQIBAT8BOUqWxromv//EABcQAQEBAQAAAAAAAAAAAAAAAAABITL/2gAIAQEABj8C2OUxX//EABoQAAICAwAAAAAAAAAAAAAAAAABESFRcZH/2gAIAQEAAT8hVJQVI7Fd5j1lg//aAAwDAQACAAMAAAAQi//EABYRAQEBAAAAAAAAAAAAAAAAAAEAMf/aAAgBAwEBPxBCbf/EABoRAQADAAMAAAAAAAAAAAAAAAERITEAQXH/2gAIAQIBAT8QCbqWwM+mUmXM9Vz/xAAeEAEAAgIBBQAAAAAAAAAAAAABABEhMdFRYXGBsf/aAAgBAQABPxAgQBapKdAXQLX0cxjogUPUMfZtzXZla58YJ//Z")!
            checkJPEG(baseline, progressive: false)
            checkJPEG(progressive, progressive: true)
            checkOptions()
            checkResource()
            #if canImport(ImageIO)
            checkImageIO(baseline)
            #endif
            var settings = NagramiXMediaSettings.current
            settings.removePhotoMetadata = false
            settings.highQualityPhotos = false
            settings.photoQuality = 81
            NagramiXMediaSettings.update(settings)
            precondition(photoDefaults.synchronize())
        case "read-off":
            var settings = NagramiXMediaSettings.current
            precondition(!settings.removePhotoMetadata && settings.outgoingPhotoQuality == 81)
            settings.removePhotoMetadata = true
            NagramiXMediaSettings.update(settings)
            precondition(photoDefaults.synchronize())
        case "read-on":
            precondition(NagramiXMediaSettings.current.removePhotoMetadata)
            precondition(NagramiXMediaSettings.current.outgoingPhotoQuality == 81)
            photoDefaults.removePersistentDomain(forName: defaultsSuite)
        default:
            preconditionFailure("Unknown scenario")
        }
    }
}
