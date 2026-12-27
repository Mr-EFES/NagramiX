// SETTINGS_UNDO_TYPES

private struct UndoRawObject: PostboxCoding {
    let value: Int32

    init(_ value: Int32) { self.value = value }
    init(decoder: PostboxDecoder) { self.value = decoder.decodeInt32ForKey("v", orElse: -1) }
    func encode(_ encoder: PostboxEncoder) { encoder.encodeInt32(self.value, forKey: "v") }
}

fileprivate struct UndoThemeProbe: Codable {
    private enum Key: String, CodingKey { case theme = "t" }
    let token: Int32

    init(_ token: Int32) { self.token = token }

    func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: Key.self)
        try container.encode(PostboxEncoder().encodeObjectToRawData(UndoRawObject(self.token)), forKey: .theme)
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: Key.self)
        let raw = try container.decode(AdaptedPostboxDecoder.RawObjectData.self, forKey: .theme)
        self.token = UndoRawObject(decoder: PostboxDecoder(buffer: MemoryBuffer(data: raw.data))).value
    }
}

fileprivate struct UndoWallpaperProbe: Codable {
    private enum Key: String, CodingKey { case image = "i" }
    let images: [Int32]

    init(_ images: [Int32]) { self.images = images }

    func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: Key.self)
        try container.encode(self.images.map { PostboxEncoder().encodeObjectToRawData(UndoRawObject($0)) }, forKey: .image)
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: Key.self)
        let raw = try container.decode([AdaptedPostboxDecoder.RawObjectData].self, forKey: .image)
        self.images = raw.map { UndoRawObject(decoder: PostboxDecoder(buffer: MemoryBuffer(data: $0.data))).value }
    }
}

fileprivate struct UndoValueProbe: Codable { let value: Int }

func reproduceUndoEncodingTrap(mode: String) throws {
    struct LegacyNativeFields: Codable {
        let theme: UndoThemeProbe?
        let appearanceWallpapers: [Int64: UndoWallpaperProbe]?
    }
    let snapshot = mode == "undo-theme-crash"
        ? LegacyNativeFields(theme: UndoThemeProbe(7), appearanceWallpapers: nil)
        : LegacyNativeFields(theme: nil, appearanceWallpapers: [11: UndoWallpaperProbe([41, 52])])
    print("SETTINGS_UNDO_JSON_REPRO \(mode)")
    fflush(stdout)
    _ = try JSONEncoder().encode(snapshot)
}

func checkSettingsUndoSnapshot() throws {
    let preferences = ["notifications": ["local": Data([1, 2])]]
    let snapshot = NagramiXUndoState(preferences: preferences, theme: NagramiXUndoPostbox(UndoThemeProbe(7)),
        appearanceWallpapers: [11: NagramiXUndoPostbox(UndoWallpaperProbe([41, 52])),
                               Int64.max: NagramiXUndoPostbox(UndoWallpaperProbe([63]))],
        icon: "test", wallpaperEnabled: true, video: nil, calls: false, recording: nil,
        inApp: UndoValueProbe(value: 41), global: UndoValueProbe(value: 42))
    let encoded = try JSONEncoder().encode(snapshot)
    let restored = try JSONDecoder().decode(NagramiXUndoState.self, from: encoded)
    precondition(restored.theme?.value.token == 7)
    precondition(restored.appearanceWallpapers?[11]?.value.images == [41, 52])
    precondition(restored.appearanceWallpapers?[Int64.max]?.value.images == [63])
    precondition(restored.preferences == preferences && restored.wallpaperEnabled == true && restored.icon == "test")
    precondition(restored.calls == false && restored.inApp?.value == 41 && restored.global?.value == 42)

    let legacy = Data(#"{"preferences":{"notifications":{"local":"AQI="}},"inApp":{"value":41},"global":{"value":42}}"#.utf8)
    let older = try JSONDecoder().decode(NagramiXUndoState.self, from: legacy)
    precondition(older.theme == nil && older.appearanceWallpapers == nil && older.preferences == preferences)
    precondition(older.inApp?.value == 41 && older.global?.value == 42)

    let invalid = Data(#"{"preferences":{},"theme":{"t":2}}"#.utf8)
    do {
        _ = try JSONDecoder().decode(NagramiXUndoState.self, from: invalid)
        preconditionFailure("Unexpected native undo data was accepted")
    } catch is DecodingError {
    }
    print("Settings undo passed native theme and image wallpapers, and existing JSON notification snapshots")
}
