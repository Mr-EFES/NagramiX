// Exercise the real segment writer and export decisions using bounded AV
// adapters. Apple API type checking runs separately on the iPhoneOS SDK.
import Foundation

// Advance the capture and video clocks deterministically without sleeping.
final class ProcessInfo {
  static let processInfo = ProcessInfo()
  var systemUptime = 0.0
}

struct CMTime: Comparable {
  let seconds: Double
  static let zero = CMTime(seconds: 0), invalid = CMTime(seconds: Double.nan)
  var isNumeric: Bool { seconds.isFinite }
  init(value: Int, timescale: Int) { seconds = Double(value) / Double(timescale) }
  init(seconds: Double) { self.seconds = seconds }
  init(seconds: Double, preferredTimescale: Int32) {
    self.seconds = (seconds * Double(preferredTimescale)).rounded() / Double(preferredTimescale)
  }
  static func < (l: Self, r: Self) -> Bool { l.seconds < r.seconds }
}
struct CMTimeRange {
  var start: CMTime, duration: CMTime
  var isValid: Bool { start.isNumeric && duration.isNumeric && duration >= .zero }
  var isEmpty: Bool { duration == .zero }
}
func CMTimeRangeGetIntersection(_ a: CMTimeRange, otherRange: CMTimeRange) -> CMTimeRange {
  let start = max(a.start, otherRange.start)
  let end = min(CMTimeAdd(a.start, a.duration), CMTimeAdd(otherRange.start, otherRange.duration))
  return CMTimeRange(start: start, duration: max(.zero, CMTimeSubtract(end, start)))
}
func CMTimeAdd(_ a: CMTime, _ b: CMTime) -> CMTime { CMTime(seconds: a.seconds + b.seconds) }
func CMTimeSubtract(_ a: CMTime, _ b: CMTime) -> CMTime { CMTime(seconds: a.seconds - b.seconds) }
typealias CFString = String
enum RPSampleBufferType { case video, audioApp, audioMic }
struct CMSampleBuffer {
  var time: CMTime
  var orientation: Int
  var landscape = false
  var ready = true
  var voiceFrame: Int?
}
let noErr: Int32 = 0
struct CMSampleTimingInfo {
  static let invalid = CMSampleTimingInfo()
  var duration = CMTime.invalid
  var presentationTimeStamp = CMTime.invalid
  var decodeTimeStamp = CMTime.invalid
}
func CMSampleBufferGetNumSamples(_ s: CMSampleBuffer) -> Int { s.voiceFrame == nil ? 1 : 1600 }
func CMSampleBufferGetSampleTimingInfo(_ s: CMSampleBuffer, at index: Int,
                                      timingInfoOut: inout CMSampleTimingInfo) -> Int32 {
  precondition(index == 0)
  timingInfoOut = CMSampleTimingInfo(duration: CMTime(value: 1, timescale: 30 * CMSampleBufferGetNumSamples(s)),
                                    presentationTimeStamp: s.time, decodeTimeStamp: .invalid)
  return noErr
}
func CMSampleBufferCreateCopyWithNewTiming(allocator: Any?, sampleBuffer: CMSampleBuffer,
                                          sampleTimingEntryCount: Int, sampleTimingArray: inout CMSampleTimingInfo,
                                          sampleBufferOut: inout CMSampleBuffer?) -> Int32 {
  precondition(sampleTimingEntryCount == 1 && sampleTimingArray.presentationTimeStamp.isNumeric)
  precondition(sampleTimingArray.duration == CMTime(value: 1, timescale: 30 * CMSampleBufferGetNumSamples(sampleBuffer)),
               "Retiming PCM must preserve the duration of each individual sample")
  var copy = sampleBuffer
  copy.time = sampleTimingArray.presentationTimeStamp
  sampleBufferOut = copy
  return noErr
}
func CMSampleBufferDataIsReady(_ s: CMSampleBuffer) -> Bool { s.ready }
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
  private(set) var samples: [CMSampleBuffer] = []
  init(mediaType: AVMediaType, outputSettings: [String: Any]) { type = mediaType }
  func append(_ s: CMSampleBuffer) -> Bool {
    precondition(s.ready && isReadyForMoreMediaData)
    if let previous = samples.last { precondition(s.time > previous.time, "Non-monotonic sample") }
    samples.append(s)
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
  var start = CMTime.invalid, end = CMTime.invalid
  func startSession(atSourceTime: CMTime) { start = atSourceTime }
  func cancelWriting() {}
  func endSession(atSourceTime: CMTime) { end = atSourceTime }
  func finishWriting(completionHandler: @escaping () -> Void) {
    status = .completed
    completionHandler()
  }
}
class AVAssetTrack {
  enum Signal { case app, voice }
  var signal: Signal?
  var naturalSize = CGSize(width: 390, height: 844)
  var preferredTransform = CGAffineTransform.identity
  var timeRange = CMTimeRange(start: .zero, duration: CMTime(seconds: 1))

  static func source(_ signal: Signal, start: Double, duration: Double) -> AVAssetTrack {
    let track = AVAssetTrack()
    track.signal = signal
    track.timeRange = CMTimeRange(start: CMTime(seconds: start), duration: CMTime(seconds: duration))
    return track
  }
}
class AVMutableCompositionTrack: AVAssetTrack {
  var clips: [(Signal, CMTimeRange)] = []
  func insertTimeRange(_ r: CMTimeRange, of source: AVAssetTrack, at time: CMTime) throws {
    if let signal = source.signal {
      precondition(r.start >= source.timeRange.start && !r.isEmpty)
      precondition(CMTimeAdd(r.start, r.duration) <= CMTimeAdd(source.timeRange.start, source.timeRange.duration))
      clips.append((signal, CMTimeRange(start: time, duration: r.duration)))
    }
  }
}
class AVURLAsset {
  static var tail = false
  static var reads = [String]()
  static var audioParts: [[AVAssetTrack]]?
  static var loseAudio = false
  let url: URL
  init(url: URL, options: [String: Any]) {
    self.url = url
    Self.reads.append(url.lastPathComponent)
    if Self.audioParts == nil && url.lastPathComponent == "000000001.mov" && !Self.tail { isPlayable = false }
    if url.pathExtension == "mp4" {
      let count = (try? String(contentsOf: url, encoding: .utf8)) ?? "0"
      duration = CMTime(seconds: Double(count) ?? 0)
    }
  }
  var isPlayable = true
  var duration = CMTime(seconds: 1)
  func tracks(withMediaType: AVMediaType) -> [AVAssetTrack] {
    let t = AVAssetTrack()
    if url.pathExtension == "mp4" && withMediaType == .audio && Self.loseAudio { return [] }
    if let parts = Self.audioParts, url.pathExtension == "mov" {
      if withMediaType == .audio { return parts[Int(url.deletingPathExtension().lastPathComponent)!] }
      t.timeRange.start = CMTime(seconds: 0.25)
    } else if url.lastPathComponent == "000000001.mov" {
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
  var audio = [AVMutableCompositionTrack]()
  func addMutableTrack(withMediaType: AVMediaType, preferredTrackID: Int)
    -> AVMutableCompositionTrack?
  {
    let track = AVMutableCompositionTrack()
    if withMediaType == .audio { audio.append(track) }
    return track
  }
}
class AVMutableAudioMixInputParameters {
  let track: AVAssetTrack
  var volume: Float?
  init(track: AVAssetTrack) { self.track = track }
  func setVolume(_ value: Float, at: CMTime) {
    precondition(at == .zero)
    volume = value
  }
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
  static var last: AVAssetExportSession?
  let composition: AVMutableComposition
  var videoComposition: AVMutableVideoComposition?
  let preset: String
  var audioMix: AVMutableAudioMix?
  var outputURL: URL?
  var outputFileType: AVFileType?
  var status = State.completed
  init?(asset: AVMutableComposition, presetName: String) {
    composition = asset
    preset = presetName
  }
  // Evaluate the source contribution at a movie timestamp using the actual
  // edit list and gain assignments made by NXRecordingExport. No audio codec.
  func gain(_ signal: AVAssetTrack.Signal, at seconds: Double) -> Float {
    let time = CMTime(seconds: seconds)
    var result: Float = 0
    for track in composition.audio {
      let parameters = audioMix?.inputParameters.first(where: { $0.track === track })
      for (source, clip) in track.clips where signal == source {
        if time >= clip.start && time < CMTimeAdd(clip.start, clip.duration) {
          result += parameters?.volume ?? (audioMix == nil ? 1 : 0)
        }
      }
    }
    return result
  }
  func exportAsynchronously(completionHandler: @escaping () -> Void) {
    Self.last = self
    if let parts = AVURLAsset.audioParts {
      precondition(outputFileType == .mp4)
      try! Data(String(parts.count).utf8).write(to: outputURL!)
      completionHandler()
      return
    }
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
  static func checkAudioExport(in root: URL) throws {
    func assemble(_ parts: [[AVAssetTrack]], loseAudio: Bool = false) throws -> AVAssetExportSession {
      AVURLAsset.audioParts = parts
      AVURLAsset.loseAudio = loseAudio
      AVAssetExportSession.last = nil
      defer {
        AVURLAsset.audioParts = nil
        AVURLAsset.loseAudio = false
      }
      let take = try NXRecordingJournal.begin(in: root)
      for i in parts.indices { try Data("segment".utf8).write(to: take.reserve(i)) }
      let done = DispatchSemaphore(value: 0)
      NXRecordingExport.assemble(take) { success in
        precondition(success == !loseAudio)
        done.signal()
      }
      precondition(done.wait(timeout: .now() + 5) == .success)
      let remaining = try take.parts()
      precondition(remaining.count == (loseAudio ? parts.count : 0))
      precondition(FileManager.default.fileExists(atPath: take.movie.path) == !loseAudio)
      return AVAssetExportSession.last!
    }

    // Each segment's picture spans [0.25, 1.25). The app starts before it;
    // the voice starts halfway through the second picture and crosses a cut.
    let app = AVAssetTrack.source(.app, start: 0, duration: 1.5)
    let late = AVAssetTrack.source(.voice, start: 0.75, duration: 0.75)
    let early = AVAssetTrack.source(.voice, start: 0.25, duration: 0.25)
    let mixed = try assemble([[app], [app, late], [app, early], [app]])
    precondition(mixed.preset == AVAssetExportPresetHighestQuality)
    precondition(mixed.audioMix?.inputParameters.count == 2)
    for tick in 0..<32 {
      let time = Double(tick) / 8
      precondition(mixed.gain(.app, at: time) > 0, "App audio lost at a cut or mic toggle")
      let speaking = time >= 1.5 && time < 2.25
      precondition((mixed.gain(.voice, at: time) > 0) == speaking, "Voice dropped or shifted in MP4 composition")
    }
    let voiceOnly = try assemble([[], [late], [early]])
    precondition(voiceOnly.gain(.voice, at: 1.375) == 0 && voiceOnly.gain(.voice, at: 1.5) > 0)
    precondition(voiceOnly.gain(.voice, at: 2) > 0 && voiceOnly.gain(.voice, at: 2.25) == 0)
    precondition(voiceOnly.gain(.app, at: 2) == 0)
    _ = try assemble([[late]], loseAudio: true)
    print("PASS: MP4 edit list and gains for app + delayed microphone, microphone alone and missing output audio")
  }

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
    spool.setMicrophone(1)
    let beforeVideo = CMSampleBuffer(time: CMTime(seconds: 10), orientation: 1, voiceFrame: -1)
    precondition(!spool.appendMicrophone(beforeVideo, id: 1))
    spool.setMicrophone(nil)
    var expectedVoice = [Int]()
    for frame in 0..<180 {
      ProcessInfo.processInfo.systemUptime = 500 + Double(frame) / 30
      let orientation = [1, 6, 8, 3, 1, 1][frame / 30]
      let sample = CMSampleBuffer(
        time: CMTime(value: frame, timescale: 30), orientation: orientation, landscape: frame >= 150
      )
      if frame == 45 { spool.setMicrophone(2) }
      if frame == 105 { spool.setMicrophone(nil) }
      if frame == 148 { spool.setMicrophone(3) }
      // ReplayKit may still send .audioMic. It must not be recorded a second time.
      for type in [RPSampleBufferType.video, .audioApp, .audioMic] {
        precondition(spool.append(sample, type: type))
      }
      // The first capture clock is ten seconds ahead of ReplayKit. Reopening
      // the device changes epoch again but must not shift later voice packets.
      let mic = CMSampleBuffer(time: CMTime(value: frame + (frame < 148 ? 300 : 600), timescale: 30),
                               orientation: orientation, ready: frame != 160, voiceFrame: frame)
      ProcessInfo.processInfo.systemUptime += 1.0 / 120
      let writer = AVAssetWriter.writers.last!
      writer.inputs[2].isReadyForMoreMediaData = frame != 170
      let id = frame < 148 ? 2 : 3
      precondition(!spool.appendMicrophone(mic, id: id - 1), "Stale capture callback accepted")
      let active = (45..<105).contains(frame) || frame >= 148
      let expected = active && mic.ready && writer.inputs[2].isReadyForMoreMediaData
      precondition(spool.appendMicrophone(mic, id: id) == expected, "Wrong mic state at frame \(frame)")
      if expected { expectedVoice.append(frame) }
    }
    let drain = DispatchSemaphore(value: 0)
    spool.finish { clean in
      precondition(clean)
      drain.signal()
    }
    precondition(drain.wait(timeout: .now() + 5) == .success)
    precondition(!spool.appendMicrophone(beforeVideo, id: 3))
    let writers = AVAssetWriter.writers
    precondition(writers.count == 7 && writers.allSatisfy { $0.status == .completed })
    let videoTimes = writers.flatMap { $0.inputs[0].samples.map { $0.time } }
    let appTimes = writers.flatMap { $0.inputs[1].samples.map { $0.time } }
    precondition(videoTimes.count == 180 && appTimes == videoTimes)
    precondition(expectedVoice.count == 90)
    precondition(writers.flatMap { $0.inputs[2].samples.map { $0.voiceFrame! } } == expectedVoice)
    for writer in writers {
      for sample in writer.inputs[2].samples {
        precondition(sample.time >= writer.start && sample.time < writer.end)
        let expected = Double(sample.voiceFrame!) / 30 + 1.0 / 120
        precondition(abs(sample.time.seconds - expected) < 0.0001, "Mic clock was not aligned with ReplayKit")
      }
    }
    print(
      "PASS: 180 video/app frames, 90 mic buffers across rotations, stale callbacks, clock skew and back pressure"
    )
    try checkAudioExport(in: root)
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
