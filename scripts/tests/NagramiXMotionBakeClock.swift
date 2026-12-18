import Foundation

private var clockSamples = ArraySlice<UInt64>()
private let CLOCK_THREAD_CPUTIME_ID = 16

private func clock_gettime_nsec_np(_ clock: Int) -> UInt64 {
    precondition(clock == CLOCK_THREAD_CPUTIME_ID && !clockSamples.isEmpty)
    return clockSamples.removeFirst()
}

private func CACurrentMediaTime() -> Double { 1.0 }

private struct MotionTimeline {
    struct Vertex { let t: Double; let channels: [CGFloat] }
    let beginTime: Double
    let vertices: [Vertex]
}

private struct MotionBakeRecording {
    let offsets: [CGFloat]
    func remove() {}
}

private struct MotionBakeLayerRecorder {
    init(roots: [Int], captures: Int, vertexCount: Int, excludedSubtrees: [Int]) {}
    func copy(vertex: Int, from: Int) {}
    func capture(vertex: Int) {}
    func recording(on timeline: MotionTimeline) -> MotionBakeRecording {
        return MotionBakeRecording(offsets: timeline.vertices.map { $0.channels[0] })
    }
}

// MOTION_BAKE_TIMING

private final class ClockProbe {
    enum Mode { case record }
    let roots: () -> [Int] = { [] }
    let excludedSubtrees: () -> [Int] = { [] }
    let captures = 0
    var recording: MotionBakeRecording?
    var lastCost: (vertices: Int, passes: Int, milliseconds: Double, cpuMilliseconds: Double)?
    var lastCostBreakdown: (pass: Double, capture: Double, install: Double)?

    func kinks() -> [CGFloat] { [] }
    func inputKey(_ offset: CGFloat) -> CGFloat { offset }
    func pass(_ offset: CGFloat, _ mode: Mode) -> Bool { true }
    func install(_ recording: MotionBakeRecording) { self.recording = recording }
    func removeRecording(applyingAt offset: CGFloat) { preconditionFailure("Expected two distinct animation vertices") }

    // MOTION_BAKE_RECORD

    func measure(_ samples: [UInt64]) -> (pass: Double, capture: Double, install: Double, total: Double) {
        clockSamples = samples[...]
        self.record(.init(beginTime: 1, vertices: [.init(t: 0, channels: [0]), .init(t: 0.1, channels: [60])]))
        precondition(clockSamples.isEmpty && self.recording?.offsets == [0, 60])
        precondition(self.lastCost?.vertices == 2 && self.lastCost?.passes == 2)
        let parts = self.lastCostBreakdown!
        return (parts.pass, parts.capture, parts.install, self.lastCost!.cpuMilliseconds)
    }
}

@main
struct NagramiXMotionBakeClockTest {
    static func main() {
        let probe = ClockProbe()
        let normal = probe.measure([100, 110, 120, 125, 130, 140, 147, 150, 159, 165])
        precondition(abs(normal.pass - 20e-6) < 1e-12 && abs(normal.capture - 12e-6) < 1e-12
            && abs(normal.install - 9e-6) < 1e-12 && abs(normal.total - 65e-6) < 1e-12)

        let reversedCapture = probe.measure([100, 110, 120, 119, 130, 140, 147, 150, 159, 165])
        precondition(abs(reversedCapture.capture - 7e-6) < 1e-12)
        let invalidClock = probe.measure([100, 110, 109, 0, 0, 120, 119, 150, 149, 99])
        precondition(invalidClock.pass == 0 && invalidClock.capture == 0 && invalidClock.install == 0 && invalidClock.total == 0)
        let wrappedCapture = probe.measure([100, 110, UInt64.max - 1, 1, 130, 140, 147, 150, 159, 165])
        precondition(abs(wrappedCapture.capture - 7e-6) < 1e-12)
        let accumulated = probe.measure([1, 1, 1, .max, 1, 1, .max, 1, 1, .max])
        precondition(accumulated.capture.isFinite && accumulated.capture > Double(UInt64.max) / 1e6)
        print("PASS: animation installed with reversed, zero, wrapped and extreme CPU samples; ordinary timing retained")
    }
}
