// Replace the marker below with block(menu, "private extension ChatControllerImpl {")
// from ChatInterfaceStateContextMenus.swift. The filename recognizer, message
// policy, Telegram storage and UIKit are bounded adapters in this fixture.
#if canImport(Glibc)
import Glibc
#else
import Darwin
#endif

private var checks = 0
private func check(_ value: Bool, _ reason: String) {
    guard value else { print("FAIL Files \(reason)"); exit(91) }
    checks += 1
}

struct TelegramMediaFile {
    var nxIsLongShotPNG = true, isVoice = false, isMusic = false
    var fileId = 1
    var version = 0
}
struct MessageId { var peerId = 19 }
struct MessageFlags {
    var isSending = false, failed = false
    enum Flag { case Failed }
    func contains(_ flag: Flag) -> Bool { failed }
}
struct EngineRawMessage {
    var media: [Any] = [TelegramMediaFile()]
    var id = MessageId()
    var flags = MessageFlags()
    var ordinary = true, allowed = true
}
func nagramiXCanProcessOrdinaryMessage(_ m: EngineRawMessage) -> Bool { m.ordinary }
enum NagramiXLongShotBridge { static func allowed(_ m: EngineRawMessage) -> Bool { m.allowed } }

enum Outcome { case `default` }
struct UIImage { let bundleImageName: String }
struct Theme { var contextMenu = MenuTheme() }
struct MenuTheme { var primaryColor = 3 }
func generateTintedImage(image: UIImage?, color: Int) -> UIImage? { image }
final class Menu {
    var dismissed = false
    func dismiss(completion: (() -> Void)?) { dismissed = true; completion?() }
}
struct ContextMenuActionItem {
    let text: String
    let icon: (Theme) -> UIImage?
    let action: (Menu?, @escaping (Outcome) -> Void) -> Void
}
enum ContextMenuItem { case action(ContextMenuActionItem) }

final class MetaDisposable {
    var current: MetaDisposable?
    func set(_ next: MetaDisposable?) { current = next }
}
enum Root { case root }
enum Target { case window(Root) }
struct MessageReference { init(_ m: EngineRawMessage) {} }
enum FileReference { case message(message: MessageReference, media: TelegramMediaFile) }
struct ChatLocation { var peerId: Int? = 19 }
struct State { var copyProtectionEnabled = false, myCopyProtectionEnabled = false }
final class Context {
    var engine = Engine()
    var exported: [Int] = []
    var picker: (() -> Void)?
}
struct Engine { var messages = Messages() }
struct Messages {
    var live = [EngineRawMessage()]
    func nagramiXLocalMessages(_ ids: [MessageId]) -> Signal { Signal(data: live) }
}
struct Signal {
    let data: [EngineRawMessage]
    func startStrict(next: @escaping ([EngineRawMessage]) -> Void) -> MetaDisposable {
        next(data)
        return MetaDisposable()
    }
}
infix operator |>
func |> (a: Signal, b: (Signal) -> Signal) -> Signal { b(a) }
func deliverOnMainQueue(_ a: Signal) -> Signal { a }

func nagramiXSaveCopiedMediaToFiles(
    context: Context, fileReference: FileReference, present: @escaping (String, Any?) -> Void
) -> MetaDisposable {
    switch fileReference {
    case let .message(_, media): context.exported.append(media.version)
    }
    context.picker = { present("picker", nil) }
    return MetaDisposable()
}

final class ChatControllerImpl {
    var chatLocation = ChatLocation()
    var nagramiXReadHistoryDisabled = false, nagramiXHiddenChatSession = false
    var presentationInterfaceState = State()
    var saveMediaDisposable: MetaDisposable?
    var context = Context()
    var presented = 0
    func present(_ item: String, in target: Target, with args: Any?) { presented += 1 }
}

// INSERT_LONG_SHOT_SAVE

@main
struct FilesTest {
    static func main() {
        let chat = ChatControllerImpl()
        var message = EngineRawMessage()
        func menu() -> ContextMenuActionItem? {
            guard case let .action(item)? = chat.nxLongShotSaveAction(message, title: "Files") else { return nil }
            return item
        }
        func tap(_ controller: Menu?) {
            guard let item = menu() else { check(false, "missing action"); return }
            var finished = false
            item.action(controller, { _ in finished = true })
            check(controller?.dismissed ?? finished, "dismiss before export")
        }
        check(menu()?.text == "Files", "localized title")
        check(menu()?.icon(Theme())?.bundleImageName == "Chat/Context Menu/File", "document icon")
        chat.chatLocation.peerId = 7
        check(menu() == nil, "wrong chat")
        chat.chatLocation.peerId = 19
        chat.nagramiXHiddenChatSession = true
        check(menu() == nil, "hidden chat")
        chat.nagramiXHiddenChatSession = false
        chat.nagramiXReadHistoryDisabled = true
        check(menu() == nil, "read-only preview")
        chat.nagramiXReadHistoryDisabled = false
        chat.presentationInterfaceState.copyProtectionEnabled = true
        check(menu() == nil, "peer protection")
        chat.presentationInterfaceState.copyProtectionEnabled = false
        chat.presentationInterfaceState.myCopyProtectionEnabled = true
        check(menu() == nil, "own protection")
        chat.presentationInterfaceState.myCopyProtectionEnabled = false
        message.flags.isSending = true
        check(menu() == nil, "sending")
        message.flags.isSending = false
        message.flags.failed = true
        check(menu() == nil, "failed")
        message.flags.failed = false
        message.media = [TelegramMediaFile(nxIsLongShotPNG: false)]
        check(menu() == nil, "unrelated file")
        message.media = [TelegramMediaFile(isMusic: true)]
        check(menu() == nil, "no music duplicate")
        message.media = [TelegramMediaFile(isVoice: true)]
        check(menu() == nil, "no voice duplicate")
        message = EngineRawMessage()
        chat.context.engine.messages.live = []
        tap(Menu())
        check(chat.context.exported.isEmpty, "deleted document")
        chat.context.engine.messages.live = [EngineRawMessage(media: [TelegramMediaFile(fileId: 42)])]
        tap(nil)
        check(chat.context.exported.isEmpty, "changed document")
        chat.context.engine.messages.live = [EngineRawMessage(ordinary: false)]
        tap(Menu())
        check(chat.context.exported.isEmpty, "ordinary message policy")
        chat.context.engine.messages.live = [EngineRawMessage(allowed: false)]
        tap(Menu())
        check(chat.context.exported.isEmpty, "long screenshot policy")
        chat.context.engine.messages.live = [EngineRawMessage(media: [TelegramMediaFile(version: 7)])]
        tap(Menu())
        check(chat.context.exported == [7], "export current live resource")
        chat.presentationInterfaceState.copyProtectionEnabled = true
        chat.context.picker?()
        check(chat.presented == 0, "policy changed before picker")
        chat.presentationInterfaceState.copyProtectionEnabled = false
        tap(nil)
        chat.context.picker?()
        check(chat.context.exported == [7, 7] && chat.presented == 1, "picker presented")
        print("Long screenshot Files checks \(checks)")
    }
}
