import Foundation
#if canImport(CoreGraphics)
import CoreGraphics
#endif

// The picker and dismissal animation are the UIKit boundary of this host test.
public struct AttachMenuBot {
    let shortName: String
    let peer: Peer
    struct Peer { let id: Int }
}
// BUTTON_TYPES
// RECORDING_TOUCH
// PAPERCLIP_ORDER

private enum Subject { case `default`, edit, bot, gift }
private enum NXScreenRecording { static var busy = false }
private struct Chat { let nxCanRecord: Bool }

private func attachments(_ native: [AttachmentButtonType], enabled: Bool = true,
                         fromPaperclip: Bool = true, attachmentOnly: Bool = false,
                         isEditingMessage: Bool = false, subject: Subject = .default) -> [AttachmentButtonType] {
    var buttons = native
    let strongSelf = Chat(nxCanRecord: enabled)
    // APPLY_ORDER
    return buttons
}

private protocol Picker: AnyObject {
    func requestDismiss(completion: @escaping () -> Void)
}
private final class PickerProbe: Picker {
    var confirm: (() -> Void)?
    func requestDismiss(completion: @escaping () -> Void) { confirm = completion }
}
private final class Sheet {
    // CONTROLLER_ACTION
    var finish: (() -> Void)?
    func dismiss(animated: Bool, completion: @escaping () -> Void) {
        precondition(animated)
        finish = completion
    }
}
private final class Panel {
    // PANEL_ACTION
}
private final class Node {
    let panel = Panel()
    var isDismissing = false
    var currentControllers = [Picker]()
    weak var controller: Sheet?

    init() {
        // HANDLE_ACTION
    }
}

@main private enum RecordingAttachmentTests {
    static func main() {
        let native: [AttachmentButtonType] = [.gallery, .gift, .file, .location, .todo, .audio, .contact, .richText]
        let expected: [AttachmentButtonType] = [.gallery, .file, .richText, .screenRecording, .audio, .contact, .todo, .gift, .location]
        let withoutRecording = expected.filter { $0 != .screenRecording }
        let result = attachments(native)
        precondition(result == expected)
        precondition(Set(result.map { $0.key }).count == result.count)
        precondition(attachments([.gallery, .audio, .file]) == [.gallery, .file, .screenRecording, .audio])
        precondition(attachments([.gallery, .file]) == [.gallery, .file])
        precondition(attachments(native, enabled: false) == withoutRecording)
        precondition(attachments(native, fromPaperclip: false) == native)
        precondition(attachments(native, attachmentOnly: true) == native)
        precondition(attachments(native, isEditingMessage: true) == native)
        for subject in [Subject.bot, .edit, .gift] {
            precondition(attachments(native, subject: subject) == native)
        }
        NXScreenRecording.busy = true
        precondition(attachments(native) == withoutRecording)
        NXScreenRecording.busy = false

        // All subsets of the standard actions, including chats that cannot send contacts or gifts.
        for mask in 0..<(1 << native.count) {
            let available = native.indices.filter { mask & (1 << $0) != 0 }.map { native[$0] }
            let off = attachments(available, enabled: false)
            let on = attachments(available)
            precondition(off == withoutRecording.filter { available.contains($0) })
            precondition(on.filter { $0 != .screenRecording } == off)
            precondition(on == expected.filter { available.contains($0 == .screenRecording ? .audio : $0) })
        }
        let bots: [AttachmentButtonType] = [.app(AttachMenuBot(shortName: "B", peer: .init(id: 2))),
                                            .app(AttachMenuBot(shortName: "A", peer: .init(id: 1)))]
        let extra: [AttachmentButtonType] = [.money, .quickReply, .poll] + bots
        let extended: [AttachmentButtonType] = [.gallery, .gift, .file, .money, .location, .quickReply,
                                               .poll, .todo, .audio, .contact, .richText] + bots
        let ordered = Array(expected.prefix(6)) + extra + Array(expected.suffix(3))
        precondition(attachments(extended) == ordered)
        precondition(attachments(extended, enabled: false) == ordered.filter { $0 != .screenRecording })

        precondition(AttachmentRecordingTouch(itemId: AttachmentButtonType.audio.key, time: 0) == nil)
        var touch = AttachmentRecordingTouch(itemId: AttachmentButtonType.screenRecording.key, time: 1)!
        touch.moved(by: CGPoint(x: 2, y: 1))
        precondition(touch.action(at: 1.15) == .start)
        precondition(touch.action(at: 1.5) == .history)
        touch.moved(by: CGPoint(x: -36, y: 0))
        touch.moved(by: .zero)
        precondition(touch.action(at: 1.2) == nil && touch.action(at: 2) == nil)

        let node = Node(), sheet = Sheet(), first = PickerProbe(), second = PickerProbe()
        node.controller = sheet
        var actions: [AttachmentRecordingAction] = []
        sheet.recordingAction = { actions.append($0) }
        node.currentControllers = [first]
        node.panel.recordingAction(.start)
        precondition(first.confirm != nil && sheet.finish == nil && actions.isEmpty)
        node.currentControllers = [second]
        first.confirm?()
        precondition(sheet.finish == nil)
        for action in [AttachmentRecordingAction.start, .history] {
            let count = actions.count
            node.panel.recordingAction(action)
            second.confirm?()
            precondition(sheet.finish != nil && actions.count == count)
            sheet.finish?()
            sheet.finish = nil
            let deadline = Date().addingTimeInterval(1)
            while actions.count == count && Date() < deadline {
                RunLoop.main.run(until: Date().addingTimeInterval(0.01))
            }
            precondition(actions.count == count + 1 && actions.last == action)
        }
        precondition(actions == [.start, .history])
        print("Paperclip: 256 button subsets on/off, bots, restricted routes, tap/hold/drag and dismissal passed")
    }
}
