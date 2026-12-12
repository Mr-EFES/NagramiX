import Foundation

private struct ChatInputContent: Equatable {
    var text = "Публикация с форматированием и ссылкой"
    var emojiId = 42
}

private final class CustomEmojiAttribute: NSObject {
    let fileId: Int

    init(fileId: Int) {
        self.fileId = fileId
    }
}

private struct ChatTextInputState {
    var content: ChatInputContent

    var inputText: NSAttributedString {
        NSAttributedString(string: content.text, attributes: [
            NSAttributedString.Key("CustomEmoji"): CustomEmojiAttribute(fileId: content.emojiId)
        ])
    }
}

private enum Message {
    case message(String, Int, Int, Int, Int, Int, Int, Int, Int, Int)
}

private struct LegacyAssetPickerEnqueueMessage {
    let message: Message
}

// The caption serializer is covered by the attachment round-trip checks. Here
// the picker supplies a media message with its caption already serialized.
private func nagramiXPickerCaptionMessages(_ items: [LegacyAssetPickerEnqueueMessage], caption: NSAttributedString?) -> [LegacyAssetPickerEnqueueMessage] {
    return items
}

private final class ChatProbe {
    struct InterfaceState {
        var editMessage: Int?
        var composeInputState: ChatTextInputState
    }
    struct Presentation {
        var interfaceState: InterfaceState
    }
    struct Display {
        struct Panel {
            let inputTextState: ChatTextInputState
        }
        let textInputPanelNode: Panel?
    }

    let presentationInterfaceState: Presentation
    let chatDisplayNode: Display
    var clearCount = 0

    init(compose: ChatInputContent, visible: ChatInputContent? = nil, editing: Bool = false) {
        self.presentationInterfaceState = Presentation(interfaceState: InterfaceState(
            editMessage: editing ? 1 : nil,
            composeInputState: ChatTextInputState(content: compose)
        ))
        self.chatDisplayNode = Display(textInputPanelNode: visible.map { Display.Panel(inputTextState: ChatTextInputState(content: $0)) })
    }

    func clearInputText() {
        clearCount += 1
    }

    func prepare(draftAtSelection: ChatTextInputState, items: [LegacyAssetPickerEnqueueMessage], pickedCaption: NSAttributedString? = nil, attachmentOnly: Bool = false, previous: Bool = false) {
        let inputText = attachmentOnly ? NSAttributedString(string: "") : draftAtSelection.inputText
        let map: ([LegacyAssetPickerEnqueueMessage], NSAttributedString?) -> [LegacyAssetPickerEnqueueMessage]
        if previous {
            map = /* PREVIOUS CAPTION MAP */
        } else {
            map = /* FIXED CAPTION MAP */
        }
        precondition(map(items, pickedCaption).count == items.count)
    }
}

@main struct PickerCaptionDraftChecks {
    static func main() {
        let original = ChatInputContent()
        let draft = ChatTextInputState(content: original)
        let captioned = [LegacyAssetPickerEnqueueMessage(message: .message(original.text, 0, 0, 0, 0, 0, 0, 0, 0, 0))]
        let bare = [LegacyAssetPickerEnqueueMessage(message: .message("", 0, 0, 0, 0, 0, 0, 0, 0, 0))]

        let previous = ChatProbe(compose: original, visible: original)
        previous.prepare(draftAtSelection: draft, items: captioned, previous: true)
        precondition(previous.clearCount == 0)
        print("Previous picker retained the sent caption when rebuilding its emoji attributes")

        let unchanged = ChatProbe(compose: original, visible: original)
        unchanged.prepare(draftAtSelection: draft, items: captioned)
        precondition(unchanged.clearCount == 1)

        let changed = ChatInputContent(text: original.text + "\nПродолжение")
        let visibleChange = ChatProbe(compose: original, visible: changed)
        visibleChange.prepare(draftAtSelection: draft, items: captioned)
        precondition(visibleChange.clearCount == 0)

        let storedChange = ChatProbe(compose: changed)
        storedChange.prepare(draftAtSelection: draft, items: captioned)
        precondition(storedChange.clearCount == 0)

        let emojiChange = ChatProbe(compose: original, visible: ChatInputContent(emojiId: 55))
        emojiChange.prepare(draftAtSelection: draft, items: captioned)
        precondition(emojiChange.clearCount == 0)

        let editing = ChatProbe(compose: original, visible: original, editing: true)
        editing.prepare(draftAtSelection: draft, items: captioned)
        precondition(editing.clearCount == 0)

        let noItems = ChatProbe(compose: original)
        noItems.prepare(draftAtSelection: draft, items: [])
        precondition(noItems.clearCount == 0)

        let noCaption = ChatProbe(compose: original)
        noCaption.prepare(draftAtSelection: draft, items: bare)
        precondition(noCaption.clearCount == 0)

        let cleared = ChatProbe(compose: original, visible: original)
        cleared.prepare(draftAtSelection: draft, items: bare, pickedCaption: NSAttributedString(string: ""))
        precondition(cleared.clearCount == 1)

        let attachmentOnly = ChatProbe(compose: original)
        attachmentOnly.prepare(draftAtSelection: draft, items: bare, attachmentOnly: true)
        precondition(attachmentOnly.clearCount == 0)
        print("9 picker caption draft checks")
    }
}
