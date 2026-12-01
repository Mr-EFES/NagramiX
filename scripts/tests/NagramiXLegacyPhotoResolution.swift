struct CMVideoDimensions: Equatable {
    let width: Int32
    let height: Int32
}

func CMVideoFormatDescriptionGetDimensions(_ dimensions: CMVideoDimensions) -> CMVideoDimensions {
    return dimensions
}

struct Format {
    let formatDescription: CMVideoDimensions
    let supportedMaxPhotoDimensions: [CMVideoDimensions]
}

struct Device {
    let uniqueID: String
    let activeFormat: Format
}

class AVCaptureInput {}

final class AVCaptureDeviceInput: AVCaptureInput {
    let device: Device

    init(_ device: Device) {
        self.device = device
    }
}

enum MediaType { case video, audio }

struct Port {
    let mediaType: MediaType
    let input: AVCaptureInput
}

struct Connection {
    let inputPorts: [Port]
}

final class PhotoOutput {
    var attached: Connection?
    var maxPhotoDimensions = CMVideoDimensions(width: 0, height: 0) {
        didSet { writes += 1 }
    }
    private(set) var writes = 0
    var isHighResolutionCaptureEnabled = false

    func connection(with _: MediaType) -> Connection? {
        return attached
    }
}

struct CameraDevice {
    let videoDevice: Device?
    let photoDimensions: CMVideoDimensions?
}

enum CaptureMode { case photo, video }

final class CameraOutput {
    var captureMode: CaptureMode? = .photo
    var hasHighResolutionPhoto = false
    let photoOutput = PhotoOutput()

    // UPDATE_PHOTO_RESOLUTION
}

@main
struct LegacyPhotoResolutionTests {
    static func main() {
        let standard = CMVideoDimensions(width: 1920, height: 1080)
        let high = CMVideoDimensions(width: 4032, height: 3024)
        let zero = CMVideoDimensions(width: 0, height: 0)
        let format = Format(formatDescription: standard, supportedMaxPhotoDimensions: [zero, high, standard])
        let front = Device(uniqueID: "front", activeFormat: format)
        let back = Device(uniqueID: "back", activeFormat: format)
        let selected = CameraDevice(videoDevice: back, photoDimensions: high)
        let camera = CameraOutput()

        camera.updatePhotoResolution(device: selected)
        precondition(camera.photoOutput.writes == 0)
        camera.photoOutput.attached = Connection(inputPorts: [Port(mediaType: .video, input: AVCaptureDeviceInput(front))])
        camera.updatePhotoResolution(device: selected)
        precondition(camera.photoOutput.writes == 0 && !camera.hasHighResolutionPhoto)

        let reducedFormat = Format(formatDescription: standard, supportedMaxPhotoDimensions: [standard])
        let reduced = Device(uniqueID: back.uniqueID, activeFormat: reducedFormat)
        camera.photoOutput.attached = Connection(inputPorts: [Port(mediaType: .video, input: AVCaptureDeviceInput(reduced))])
        camera.updatePhotoResolution(device: selected)
        precondition(camera.photoOutput.writes == 0)

        camera.photoOutput.attached = Connection(inputPorts: [Port(mediaType: .video, input: AVCaptureDeviceInput(back))])
        camera.updatePhotoResolution(device: CameraDevice(videoDevice: back, photoDimensions: zero))
        precondition(camera.photoOutput.writes == 0)
        camera.updatePhotoResolution(device: selected)
        camera.updatePhotoResolution(device: selected)
        precondition(camera.photoOutput.writes == 1 && camera.photoOutput.maxPhotoDimensions == high && camera.hasHighResolutionPhoto)

        camera.captureMode = .video
        camera.updatePhotoResolution(device: selected)
        camera.updatePhotoResolution(device: selected)
        precondition(camera.photoOutput.writes == 2 && camera.photoOutput.maxPhotoDimensions == standard && !camera.hasHighResolutionPhoto)
        print("Verified unavailable, mismatched and valid camera formats, plus photo-to-video reset")
    }
}
