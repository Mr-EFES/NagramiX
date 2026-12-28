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

private enum Subject { case `default`, edit, bot, gift }
private enum NXScreenRecording { static var busy = false }
private struct Chat { let nxCanRecord: Bool }

private func attachments(_ native: [AttachmentButtonType], enabled: Bool = true,
                         includeScreenRecording: Bool = true, attachmentOnly: Bool = false,
                         isEditingMessage: Bool = false, subject: Subject = .default) -> [AttachmentButtonType] {
    var buttons = native
    let strongSelf = Chat(nxCanRecord: enabled)
    // INSERT_RECORDING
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
        let result = attachments(native)
        precondition(result == [.gallery, .gift, .file, .location, .todo, .audio, .screenRecording, .contact, .richText])
        precondition(Set(result.map { $0.key }).count == result.count)
        precondition(attachments([.gallery, .audio, .file]) == [.gallery, .audio, .screenRecording, .file])
        precondition(attachments([.gallery, .file]) == [.gallery, .file])
        precondition(attachments(native, enabled: false) == native)
        precondition(attachments(native, includeScreenRecording: false) == native)
        precondition(attachments(native, attachmentOnly: true) == native)
        precondition(attachments(native, isEditingMessage: true) == native)
        for subject in [Subject.bot, .edit, .gift] {
            precondition(attachments(native, subject: subject) == native)
        }
        NXScreenRecording.busy = true
        precondition(attachments(native) == native)
        NXScreenRecording.busy = false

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
        print("Recording attachment: placement, off/restricted, tap/hold/drag, discard and dismissal passed")
    }
}
