// Exercise the real segment writer and export decisions using bounded AV
// adapters. Apple API type checking runs separately on the iPhoneOS SDK.
import Foundation

struct CMTime: Comparable {
  let seconds: Double
  static let zero = CMTime(seconds: 0), invalid = CMTime(seconds: Double.nan)
  var isNumeric: Bool { seconds.isFinite }
  init(value: Int, timescale: Int) { seconds = Double(value) / Double(timescale) }
  init(seconds: Double) { self.seconds = seconds }
  static func < (l: Self, r: Self) -> Bool { l.seconds < r.seconds }
}
struct CMTimeRange {
  var start: CMTime, duration: CMTime
  var isValid: Bool { true }
  var isEmpty: Bool { false }
}
func CMTimeRangeGetIntersection(_ a: CMTimeRange, otherRange: CMTimeRange) -> CMTimeRange {
  otherRange
}
func CMTimeAdd(_ a: CMTime, _ b: CMTime) -> CMTime { CMTime(seconds: a.seconds + b.seconds) }
func CMTimeSubtract(_ a: CMTime, _ b: CMTime) -> CMTime { CMTime(seconds: a.seconds - b.seconds) }
typealias CFString = String
enum RPSampleBufferType { case video, audioApp, audioMic }
struct CMSampleBuffer {
  var time: CMTime
  var orientation: Int
  var landscape = false
}
func CMSampleBufferDataIsReady(_ s: CMSampleBuffer) -> Bool { true }
func CMSampleBufferGetPresentationTimeStamp(_ s: CMSampleBuffer) -> CMTime { s.time }
func CMSampleBufferGetImageBuffer(_ s: CMSampleBuffer) -> Int? { s.landscape ? 2 : 1 }
func CMSampleBufferGetDuration(_ s: CMSampleBuffer) -> CMTime { CMTime(value: 1, timescale: 30) }
func CMGetAttachment(_ s: CMSampleBuffer, key: String, attachmentModeOut: Any?) -> Any? {
  NSNumber(value: s.orientation)
}
func CVPixelBufferGetWidth(_ v: Int) -> Int { v == 2 ? 844 : 390 }
func CVPixelBufferGetHeight(_ v: Int) -> Int { v == 2 ? 390 : 844 }
let RPVideoSampleOrientationKey = "orientation"
let AVVideoCodecKey = "codec"
let AVVideoWidthKey = "width"
let AVVideoHeightKey = "height"
let AVVideoCompressionPropertiesKey = "compression"
let AVVideoAverageBitRateKey = "rate"
let AVVideoMaxKeyFrameIntervalKey = "interval"
let AVVideoAllowFrameReorderingKey = "reorder"
let AVFormatIDKey = "format"
let AVSampleRateKey = "rate"
let AVNumberOfChannelsKey = "channels"
let AVEncoderBitRateKey = "encoderRate"
let AVURLAssetPreferPreciseDurationAndTimingKey = "precise"
let AVAssetExportPresetHighestQuality = "high"
let AVAssetExportPresetPassthrough = "original"
let kAudioFormatMPEG4AAC = 1
let kCMPersistentTrackID_Invalid = 0
#if canImport(CoreGraphics)
import CoreGraphics
#else
struct CGAffineTransform: Equatable {
  let a, b, c, d, tx, ty: CGFloat
  static let identity = CGAffineTransform(a: 1, b: 0, c: 0, d: 1, tx: 0, ty: 0)
}
#endif
enum AVVideoCodecType { case h264 }
enum AVMediaType { case video, audio }
enum AVFileType { case mov, mp4 }
enum State { case writing, completed, failed }
class AVAssetWriterInput {
  let type: AVMediaType
  var transform = CGAffineTransform.identity
  var expectsMediaDataInRealTime = false
  var isReadyForMoreMediaData = true
  var count = 0
  init(mediaType: AVMediaType, outputSettings: [String: Any]) { type = mediaType }
  func append(_ s: CMSampleBuffer) -> Bool {
    count += 1
    return true
  }
  func markAsFinished() {}
}
class AVAssetWriter {
  static var writers = [AVAssetWriter]()
  var inputs = [AVAssetWriterInput]()
  var movieFragmentInterval = CMTime.zero
  var status = State.writing
  init(outputURL: URL, fileType: AVFileType) throws { Self.writers.append(self) }
  func canAdd(_ input: AVAssetWriterInput) -> Bool { true }
  func add(_ input: AVAssetWriterInput) { inputs.append(input) }
  func startWriting() -> Bool { true }
  func startSession(atSourceTime: CMTime) {}
  func cancelWriting() {}
  func endSession(atSourceTime: CMTime) {}
  func finishWriting(completionHandler: @escaping () -> Void) {
    status = .completed
    completionHandler()
  }
}
class AVAssetTrack {
  var naturalSize = CGSize(width: 390, height: 844)
  var preferredTransform = CGAffineTransform.identity
  var timeRange = CMTimeRange(start: .zero, duration: CMTime(seconds: 1))
}
class AVMutableCompositionTrack: AVAssetTrack {
  func insertTimeRange(_ r: CMTimeRange, of: AVAssetTrack, at: CMTime) throws {}
}
class AVURLAsset {
  static var tail = false
  static var reads = [String]()
  let url: URL
  init(url: URL, options: [String: Any]) {
    self.url = url
    Self.reads.append(url.lastPathComponent)
    if url.lastPathComponent == "000000001.mov" && !Self.tail { isPlayable = false }
    if url.pathExtension == "mp4" {
      let count = (try? String(contentsOf: url, encoding: .utf8)) ?? "0"
      duration = CMTime(seconds: Double(count) ?? 0)
    }
  }
  var isPlayable = true
  var duration = CMTime(seconds: 1)
  func tracks(withMediaType: AVMediaType) -> [AVAssetTrack] {
    let t = AVAssetTrack()
    if url.lastPathComponent == "000000001.mov" {
      t.preferredTransform = NXRecordingGeometry(size: t.naturalSize, orientation: 6).transform
    }
    t.timeRange.duration = duration
    return [t]
  }
}
class AVAssetReaderTrackOutput {
  init(track: AVAssetTrack, outputSettings: [String: Any]?) {}
  var sent = false
  func copyNextSampleBuffer() -> CMSampleBuffer? {
    if sent { return nil }
    sent = true
    return CMSampleBuffer(time: .zero, orientation: 1)
  }
}
class AVAssetReader {
  var status = State.completed
  init(asset: AVURLAsset) throws {}
  func canAdd(_ i: AVAssetReaderTrackOutput) -> Bool { true }
  func add(_ i: AVAssetReaderTrackOutput) {}
  func startReading() -> Bool { true }
  func cancelReading() {}
}
class AVMutableComposition {
  func addMutableTrack(withMediaType: AVMediaType, preferredTrackID: Int)
    -> AVMutableCompositionTrack?
  { AVMutableCompositionTrack() }
}
class AVMutableAudioMixInputParameters {
  init(track: AVAssetTrack) {}
  func setVolume(_ value: Float, at: CMTime) {}
}
class AVMutableAudioMix {
  var inputParameters = [AVMutableAudioMixInputParameters]()
}
class AVMutableVideoComposition {
  var renderSize = CGSize.zero
  var frameDuration = CMTime.zero
  var instructions = [AVMutableVideoCompositionInstruction]()
}
class AVMutableVideoCompositionInstruction {
  var timeRange = CMTimeRange(start: .zero, duration: .zero)
  var layerInstructions = [AVMutableVideoCompositionLayerInstruction]()
}
class AVMutableVideoCompositionLayerInstruction {
  var transform = CGAffineTransform.identity
  init(assetTrack: AVAssetTrack) {}
  func setTransform(_ transform: CGAffineTransform, at: CMTime) { self.transform = transform }
}
class AVAssetExportSession {
  var videoComposition: AVMutableVideoComposition?
  let preset: String
  var audioMix: AVMutableAudioMix?
  var outputURL: URL?
  var outputFileType: AVFileType?
  var status = State.completed
  init?(asset: AVMutableComposition, presetName: String) { preset = presetName }
  func exportAsynchronously(completionHandler: @escaping () -> Void) {
    if AVURLAsset.tail {
      precondition(preset == AVAssetExportPresetHighestQuality)
      let video = videoComposition!
      precondition(video.renderSize == CGSize(width: 390, height: 844))
      precondition(video.instructions.count == 2)
      precondition(video.instructions[0].timeRange.start.seconds == 0)
      precondition(video.instructions[1].timeRange.start.seconds == 1)
      precondition(video.instructions[0].layerInstructions[0].transform == .identity)
      precondition(video.instructions[1].layerInstructions[0].transform.b > 0)
    } else {
      precondition(preset == AVAssetExportPresetPassthrough && videoComposition == nil)
    }
    try! Data((AVURLAsset.tail ? "2" : "1").utf8).write(to: outputURL!)
    completionHandler()
  }
}

// PRODUCTION_MEDIA
@main struct RecordingMediaTests {
  static func main() throws {
    let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    defer { try? FileManager.default.removeItem(at: root) }
    let portrait = CGSize(width: 390, height: 844)
    let landscape = CGSize(width: 844, height: 390)
    for orientation in 1...8 {
      for size in [portrait, landscape] {
        let geometry = NXRecordingGeometry(size: size, orientation: orientation)
        for target in [portrait, landscape] {
          let fit = geometry.fit(in: target)
          let extent = geometry.displaySize
          precondition(
            abs(
              abs(fit.a) + abs(fit.b)
                - min(target.width / extent.width, target.height / extent.height)) < 0.00001)
          for x in [CGFloat.zero, size.width] {
            for y in [CGFloat.zero, size.height] {
              let u = fit.a * x + fit.c * y + fit.tx
              let v = fit.b * x + fit.d * y + fit.ty
              precondition(
                u >= -0.00001 && v >= -0.00001 && u <= target.width + 0.00001
                  && v <= target.height + 0.00001)
            }
          }
        }
      }
    }
    let spool = NXRecordingSpool(try NXRecordingJournal.begin(in: root))
    for frame in 0..<180 {
      let orientation = [1, 6, 8, 3, 1, 1][frame / 30]
      let sample = CMSampleBuffer(
        time: CMTime(value: frame, timescale: 30), orientation: orientation, landscape: frame >= 150
      )
      spool.setMicrophone(frame >= 90)
      for type in [RPSampleBufferType.video, .audioApp, .audioMic] {
        precondition(spool.append(sample, type: type))
      }
    }
    let drain = DispatchSemaphore(value: 0)
    spool.finish { clean in
      precondition(clean)
      drain.signal()
    }
    precondition(drain.wait(timeout: .now() + 5) == .success)
    let writers = AVAssetWriter.writers
    precondition(writers.count == 7 && writers.allSatisfy { $0.status == .completed })
    for i in 0...2 {
      precondition(writers.map { $0.inputs[i].count }.reduce(0, +) == (i == 2 ? 90 : 180))
    }
    print(
      "PASS: 180 frames across rotations and resize, sound and mic, 32 aspect-fit cases, no clipped corners"
    )
    let take = try NXRecordingJournal.begin(in: root)
    try take.mark(.call)
    for i in [0, 1] { try Data("recording".utf8).write(to: take.reserve(i)) }
    let segments = try take.parts()
    precondition(take.contiguous(segments), "Enumerated parts must match reserved recording indices")
    for available in [false, true] {
      let sem = DispatchSemaphore(value: 0)
      AVURLAsset.reads = []
      AVURLAsset.tail = available
      NXRecordingExport.assemble(take) { success in
        precondition(success, "Recording export failed with readable tail = \(available)")
        precondition(take.isPartial != available, "Unexpected partial status with readable tail = \(available)")
        let bytes = try! String(contentsOf: take.movie, encoding: .utf8)
        precondition(bytes == (available ? "2" : "1"))
        precondition(AVURLAsset.reads.contains("000000001.mov"))
        let remaining = try! take.parts()
        precondition(remaining.count == (available ? 0 : 2))
        sem.signal()
      }
      precondition(sem.wait(timeout: .now() + 5) == .success)
    }
    print(
      "PASS: temporarily unreadable last part, warning, retry rereads original, one complete replacement"
    )
  }
}
