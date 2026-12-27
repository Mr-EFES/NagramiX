import Foundation

struct Legacy: Codable, Equatable {
    let n: Int32
    let b: Int64
    let text: String
    let ok: Bool
    let data: Data
    let array: [Int32]
}

struct Scalar<T: Codable>: Codable {
    let value: T

    init(_ value: T) { self.value = value }

    init(from decoder: Decoder) throws {
        self.value = try decoder.singleValueContainer().decode(T.self)
    }

    func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()
        try container.encode(self.value)
    }
}

struct DateEntry: Codable { let date: Date }

// Decodable implementations may probe a scalar, then fall back to keyed data.
struct ScalarFallback: Decodable {
    enum Keys: String, CodingKey { case legacy }
    let value: Int32

    init(from decoder: Decoder) throws {
        if let value = try? decoder.singleValueContainer().decode(Int32.self) {
            self.value = value
        } else {
            self.value = try decoder.container(keyedBy: Keys.self).decode(Int32.self, forKey: .legacy)
        }
    }
}

@main struct Tests {
    static func main() throws {
        let mode = CommandLine.arguments.last!
        if mode == "legacy" {
            let value = Legacy(n: -12, b: Int64.max, text: "привет", ok: true,
                               data: Data([1, 2, 3]), array: [4, 7])
            let encoder = PostboxEncoder()
            encoder.encode(value, forKey: "o")
            let decoder = PostboxDecoder(buffer: MemoryBuffer(data: encoder.makeData()))
            precondition(decoder.decode(Legacy.self, forKey: "o") == value)
            print(encoder.makeData().map { String(format: "%02x", $0) }.joined())
            return
        }
        if mode == "crash" {
            print("DATE_SINGLE_VALUE_REPRO")
            fflush(stdout)
            _ = try AdaptedPostboxEncoder().encode(DateEntry(date: Date(timeIntervalSinceReferenceDate: 12)))
            return
        }
        if mode == "undo-theme-crash" || mode == "undo-wallpaper-crash" {
            try reproduceUndoEncodingTrap(mode: mode)
            return
        }

        var count = 0
        func check(_ condition: Bool, _ why: String) {
            if !condition {
                print("FAIL " + why)
                exit(91)
            }
            count += 1
        }
        func round<T: Codable & Equatable>(_ value: T) throws {
            let data = try AdaptedPostboxEncoder().encode(Scalar(value))
            let decoded = try AdaptedPostboxDecoder().decode(Scalar<T>.self, from: data)
            check(decoded.value == value, "root scalar roundtrip \(T.self)")
            let encoder = PostboxEncoder()
            encoder.encode(Scalar(value), forKey: "o")
            let decoder = PostboxDecoder(buffer: MemoryBuffer(data: encoder.makeData()))
            let nested = decoder.decode(Scalar<T>.self, forKey: "o")
            check(nested?.value == value, "nested scalar roundtrip \(T.self)")
        }

        let legacyFallback = PostboxEncoder()
        legacyFallback.encodeInt32(42, forKey: "legacy")
        let fallback = try AdaptedPostboxDecoder().decode(ScalarFallback.self, from: legacyFallback.makeData())
        check(fallback.value == 42, "scalar probe can fall back to existing keyed data")
        let wrongContainer: Decoder = _AdaptedPostboxDecoder(data: Data(), contentType: .int32Array)
        do {
            _ = try wrongContainer.singleValueContainer()
            check(false, "array is not a scalar object")
        } catch { check(true, "array is not a scalar object") }

        for value in [Date(timeIntervalSinceReferenceDate: 0),
                      Date(timeIntervalSinceReferenceDate: -123.125),
                      Date(timeIntervalSinceReferenceDate: 999999999)] { try round(value) }
        try round(UUID(uuidString: "12345678-1234-5678-90ab-1234567890ab")!)
        try round(URL(string: "https://example.com/путь?q=one")!)
        for value in [Int.min, 0, Int.max] { try round(value) }
        for value in [Int8.min, 0, Int8.max] { try round(value) }
        for value in [Int16.min, 0, Int16.max] { try round(value) }
        for value in [Int32.min, 0, Int32.max] { try round(value) }
        for value in [Int64.min, 0, Int64.max] { try round(value) }
        for value in [UInt.min, 1, UInt.max] { try round(value) }
        for value in [UInt8.min, 1, UInt8.max] { try round(value) }
        for value in [UInt16.min, 1, UInt16.max] { try round(value) }
        for value in [UInt32.min, 1, UInt32.max] { try round(value) }
        for value in [UInt64.min, 1, UInt64.max] { try round(value) }
        for value in [false, true] { try round(value) }
        for value in ["", "\u{FEFF}emoji🙂", "русский"] { try round(value) }
        for value in [Float.leastNonzeroMagnitude, -0, Float.greatestFiniteMagnitude] { try round(value) }
        for value in [Double.leastNonzeroMagnitude, -0, Double.greatestFiniteMagnitude] { try round(value) }
        try round(Data([0, 255, 1]))
        try round(Optional<Date>.none)
        try round(Optional(Date(timeIntervalSinceReferenceDate: 0)))
        try round([Date(timeIntervalSinceReferenceDate: 1), Date(timeIntervalSinceReferenceDate: 2)])

        let bad = PostboxEncoder()
        bad.encodeInt64(1000, forKey: "v")
        do {
            _ = try AdaptedPostboxDecoder().decode(Int8.self, from: bad.makeData())
            check(false, "narrow signed overflow rejected")
        } catch { check(true, "narrow signed overflow rejected") }
        let negative = PostboxEncoder()
        negative.encodeInt64(-1, forKey: "v")
        do {
            _ = try AdaptedPostboxDecoder().decode(UInt8.self, from: negative.makeData())
            check(false, "narrow unsigned overflow rejected")
        } catch { check(true, "narrow unsigned overflow rejected") }
        do {
            _ = try AdaptedPostboxDecoder().decode(Date.self, from: Data())
            check(false, "missing scalar throws instead of trapping")
        } catch { check(true, "missing scalar throws instead of trapping") }
        let date = try AdaptedPostboxEncoder().encode(DateEntry(date: Date(timeIntervalSinceReferenceDate: 3)))
        let entry = try AdaptedPostboxDecoder().decode(DateEntry.self, from: date)
        check(entry.date.timeIntervalSinceReferenceDate == 3, "Foundation single-value encoding no longer traps")
        print("Postbox scalar checks: \(count)")
        try checkSettingsUndoSnapshot()
    }
}
