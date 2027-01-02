// Run the actual result controller's save and cleanup code. PhotoKit and
// UIViewController are the two boundaries. A denied or failed transfer must
// leave a usable file, including on an immediate retry.
private final class ResultHarness {
    final class View {
        var isUserInteractionEnabled = true
    }
    let view = View()
    let take: NXRecordingJournal
    let transient: Bool
    var failures = 0
    var closes = 0
    let strings = "en"
    var resolve: ((Bool) -> Void)?

    init(take: NXRecordingJournal, transient: Bool) {
        self.take = take
        self.transient = transient
    }

    func nxSaveRecording(_ url: URL, completion: @escaping (Bool) -> Void) {
        precondition(url == take.movie && FileManager.default.fileExists(atPath: url.path))
        resolve = completion
    }
    func nxRecordingFailure(_ text: String) { failures += 1 }
    func dismiss(animated: Bool) { closes += 1 }

    // TRANSFER_CALLBACKS

    func check() {
        saveVideo()
        precondition(!view.isUserInteractionEnabled && closes == 0)
        resolve?(false)
        precondition(view.isUserInteractionEnabled && failures == 1 && closes == 0)
        precondition(FileManager.default.fileExists(atPath: take.movie.path))
        saveVideo()
        resolve?(true)
        precondition(view.isUserInteractionEnabled && closes == 1)
    }
}

private enum NXScreenRecording {
    static func delete(_ take: NXRecordingJournal) -> Bool {
        do { try FileManager.default.removeItem(at: take.folder); return true }
        catch { return false }
    }
}

@main struct NXRecordingEditTests {
    private static func checkControls() {
        // Includes a short landscape column, small iPhones, and wide split views.
        for width: CGFloat in [274, 300, 355, 370, 373, 410, 748] {
            for rtl in [false, true] {
                let column = CGRect(x: 19, y: 44, width: width, height: 320)
                for requested: CGFloat in [64, 98, 222] {
                    let header = NXRecordingControlLayout.header(in: column, buttonWidth: requested, rtl: rtl)
                    precondition(header.cancel.size == header.done.size && header.title.midX == column.midX)
                    precondition((header.cancel.midX > header.done.midX) == rtl)
                    for button in [header.cancel, header.done] {
                        precondition(column.contains(button) && button.height >= 44 && button.width >= 44)
                        precondition(!button.intersects(header.title))
                    }
                }
                for height: CGFloat in [80, 88, 96] {
                    let bounds = CGRect(x: 0, y: 0, width: width, height: height)
                    for requested: CGFloat in [153, 241] {
                        let row = NXRecordingControlLayout.sound(in: bounds, buttonWidth: requested, valueWidth: 51, rtl: rtl)
                        for item in [row.action, row.value, row.level] {
                            precondition(bounds.contains(item) && item.height >= min(44, height / 2))
                        }
                        precondition(row.value.width >= 51 && row.action.width >= 153)
                        precondition((row.action.midX > row.value.midX) == rtl)
                        precondition(!row.action.intersects(row.value))
                        precondition(row.action.maxY <= row.level.minY && row.value.maxY <= row.level.minY)
                        precondition(row.level.minX == 14 && row.level.maxX == width - 14)
                    }
                }
            }
        }
        var edit = NXRecordingEdit(trim: 0 ... 17.35)
        edit.setSoundLevel(0.37)
        let beforeMute = edit
        edit.toggleSound()
        precondition(edit.silent && edit.volume == 0.37 && edit.audibleVolume == 0)
        edit.toggleSound()
        precondition(edit == beforeMute && NXRecordingEdit.volumePercent(edit.audibleVolume) == 37)
        edit.toggleSound()
        edit.setSoundLevel(0.8)
        precondition(!edit.silent && edit.audibleVolume == 0.8)
        edit.setSoundLevel(0)
        precondition(edit.silent && NXRecordingEdit.volumePercent(edit.audibleVolume) == 0)
        edit.toggleSound()
        precondition(!edit.silent && NXRecordingEdit.volumePercent(edit.audibleVolume) == 100)
        print("Recording controls: centered actions, two audio rows, LTR/RTL, mute, restore and live slider OK")
    }

    static func main() throws {
        checkControls()
        let original = NXRecordingEdit(trim: 0 ... 24)
        var edit = original
        edit.trim = NXRecordingEdit.drag(edit.trim, start: true, to: 3, within: original.trim)
        edit.trim = NXRecordingEdit.drag(edit.trim, start: false, to: 21, within: original.trim)
        precondition(edit.trim == 3 ... 21 && original.trim == 0 ... 24)
        precondition(NXRecordingEdit.drag(edit.trim, start: true, to: 99, within: original.trim).lowerBound == 20.9)
        edit.muted = true
        precondition(edit.silent)
        edit.muted = false
        edit.volume = 0
        precondition(edit.silent)
        edit.volume = 0.6
        precondition(!edit.silent)
        let size = CGSize(width: 1080, height: 1920)
        for ratio: CGFloat in [1, 0.8, 9.0 / 16.0] {
            edit.crop = NXRecordingEdit.bounded(NXRecordingEdit.unit, ratio: ratio * size.height / size.width)
            let rect = edit.pixels(size)
            precondition(abs(rect.width / rect.height - ratio) < 0.002)
            precondition(CGRect(origin: .zero, size: size).contains(rect))
            precondition(Int(rect.height) % 2 == 0 && Int(rect.width) % 2 == 0)
        }
        let a = CGRect(x: 0.25, y: 0.5, width: 0.5, height: 0.125)
        let b = CGRect(x: 0.25, y: 0.25, width: 0.5, height: 0.125)
        var layer = NXRecordingEdit.Layer(kind: .region, rect: a, range: 8 ... 14)
        layer.solid = true
        layer.motion(true, at: 8)
        layer.place(b, at: 14)
        layer.place(a, at: 11)
        layer.place(b, at: 11)
        precondition(layer.keys.map(\.time) == [8, 11, 14])
        precondition(layer.position(7) == a && layer.position(9.5).minY == 0.375 && layer.position(16) == b)
        edit.layers.append(layer)
        edit.layers.append(.init(kind: .avatar, rect: b, range: original.trim))
        edit.layers.append(.init(kind: .name, rect: a, range: original.trim))
        for kind in [NXRecordingEdit.Kind.arrow, .box, .oval, .marker, .caption] {
            edit.layers.append(.init(kind: kind, rect: a, range: 9 ... 10))
        }
        precondition(edit.layers.filter { $0.mask && $0.range.contains(7) }.count == 2)
        precondition(edit.layers.filter { $0.range.contains(10) }.count == 8)
        layer.motion(false, at: 10)
        precondition(layer.keys.isEmpty && layer.position(12) == edit.layers[0].position(10))
        let temp = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: temp) }
        let other = temp.appendingPathComponent("account-2")
        let here = temp.appendingPathComponent("account-1")
        let receipt = NXRecordingReceipt(namespace: 0, id: 21)
        try receipt.write(in: here)
        try receipt.write(in: here)
        try Data().write(to: here.appendingPathComponent("sent_0_invalid"))
        precondition(NXRecordingReceipt.list(in: here) == [receipt])
        precondition(NXRecordingReceipt.list(in: other).isEmpty)
        let takes = try NXRecordingJournal.list(in: here)
        precondition(takes.isEmpty)
        for transient in [true, false] {
            for partial in [true, false] {
                let take = try NXRecordingJournal.begin(in: here)
                try Data("movie".utf8).write(to: take.export)
                try take.publish(verified: { _ in true }, removeParts: !partial)
                let controller = ResultHarness(take: take, transient: transient)
                controller.check()
                precondition(FileManager.default.fileExists(atPath: take.movie.path) == (!transient || partial))
            }
        }
        print("Photos failure, retry, temporary / kept / partial recording cleanup OK")
        print("Recording editor: trim, audio, crop, moving masks, annotations, receipt isolation OK")
    }
}
