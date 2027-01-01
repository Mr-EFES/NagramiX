import Foundation
#if canImport(CoreGraphics)
import CoreGraphics
#endif
#if canImport(Glibc)
import Glibc
#else
import Darwin
#endif

// Actual production bodies replace the markers. These types bound UIKit,
// navigation, peer metadata, engine delivery and presentation-state IO.
var checks = 0
func check(_ value: Bool, _ label: String) {
    guard value else { fputs("FAIL avatar V2: \(label)\n", stderr); exit(91) }
    checks += 1
}
struct Settings { var previewMessages = true; var chatActionsOnHold = true }
enum NagramiXTabSettings {
    static var current = Settings()
    static var previewMessagesEnabled: Bool { current.previewMessages }
    static var chatActionsOnHoldEnabled: Bool { current.chatActionsOnHold }
}
class View { func convert(_ point: CGPoint, to view: View?) -> CGPoint { point } }
class Node { let view = View(); var isUserInteractionEnabled = false }
class ContextContainer: Node { var cancellations = 0; func cancelGesture() { cancellations += 1 } }
final class ContextGesture {}
final class TapRecognizer { var isEnabled = true; var cancelled = 0 { didSet {} } }
struct Topic { let id: Int64 }
extension Int64 { func toInt64() -> Int64 { self } }
struct Channel { let id: Int64; let isMonoForum: Bool }
enum EnginePeer: Equatable {
    case user(Int64), channel(Channel), community(Int64)
    init(_ peer: Self) { self = peer }
    var id: Int64 { switch self { case let .user(id), let .community(id): return id; case let .channel(c): return c.id } }
    static func == (a: Self, b: Self) -> Bool { a.id == b.id }
}
struct RenderedPeer { var peer: EnginePeer? }
struct PeerData { var peer: RenderedPeer; var displayAsMessage = false; var topForumTopicItems: [Topic] = [] }
enum Content { case peer(PeerData), loading }
enum ItemIndex { case chatList(Int), forum(Int, Int, Int64, Int, Int) }
enum Group: Equatable { case root, archive; func _asGroup() -> Self { self } }
typealias EnginePeerGroupId = Group
enum ListLocation { case chatList(groupId: Group), savedMessagesChats(peerId: Int64), forum }
final class Interaction {
    var inlineNavigationLocation: Int?; var isInlineMode = false
    var nagramiXOpenChatWithoutReadReceipts: ((ChatListItem) -> Void)?
    var activateChatPreview: ((ChatListItem, Int64?, Node, ContextGesture?, CGPoint?) -> Void)?
}
final class ChatListItem {
    var content: Content = .peer(PeerData(peer: RenderedPeer(peer: .user(7))))
    var editing = false, hasActiveRevealControls = false, useCommunityViewLayout = false
    var peerSelection: Bool?; var index: ItemIndex = .chatList(0)
    var chatListLocation: ListLocation = .chatList(groupId: .root)
    var interaction = Interaction()
}
final class Row {
    var item: ChatListItem?; let avatarNode = Node(); let contextContainer = ContextContainer()
    var avatarTapRecognizer: TapRecognizer? = TapRecognizer(); var compoundTextButtonNode: Node?
    var nagramiXHoldBeganOnAvatar = false
    var nagramiXNativeAvatarInteractionEnabled = false, nagramiXLastPreviewMessages = true
    var nagramiXLastActionsOnHold = true
    func hitTest(_ point: CGPoint, with event: Int?) -> View? { nil }
    var appliedActionsOnHold: Bool?
    func nagramiXApplyRevealSettings(actionsOnHold: Bool) { appliedActionsOnHold = actionsOnHold }
    // ELIGIBILITY
    // AVATAR_INTERACTION
    func activate(_ gesture: ContextGesture, _ location: CGPoint) {
        let body: (ContextGesture, CGPoint) -> Void = // ACTIVATION
        body(gesture, location)
    }
    func observeSettings() {
        let body: (Int) -> Void = // OBSERVER
        body(0)
    }
}
enum NoError: Error {}
infix operator |>: AdditionPrecedence
func |> <T,U>(value: T, f: (T) -> U) -> U { f(value) }
struct Signal<T,E: Error> {
    let subscribe: (@escaping (T) -> Void) -> Void
    static func single(_ value: T) -> Self { Self { $0(value) } }
    func startStandalone(next: @escaping (T) -> Void) { subscribe(next) }
}
func take<T,E>(_ count: Int) -> (Signal<T,E>) -> Signal<T,E> { { $0 } }
func deliverOnMainQueue<T,E>(_ value: Signal<T,E>) -> Signal<T,E> { value }
enum TelegramEngine { enum EngineData { enum Item { enum Peer { struct Peer { let id: Int64 } } } } }
final class DataEngine {
    var callbacks: [(EnginePeer?) -> Void] = []
    func get(_ item: TelegramEngine.EngineData.Item.Peer.Peer) -> Signal<EnginePeer?,NoError> { Signal { self.callbacks.append($0) } }
}
struct Engine { let data = DataEngine() }
struct Account { let peerId: Int64 = 1 }
struct ChatReplyThreadMessage: Equatable {
    let peerId: Int64, threadId: Int64
    let channelMessageId: Int64?; let isChannelPost: Bool, isForumPost: Bool, isMonoforumPost: Bool
    let maxMessage: Int64?, maxReadIncomingMessageId: Int64?, maxReadOutgoingMessageId: Int64?
    let unreadCount: Int; let initialFilledHoles: IndexSet
    enum Anchor { case automatic }; let initialAnchor: Anchor; let isNotAvailable: Bool
}
enum ChatLocation: Equatable {
    case peer(id: Int64), replyThread(ChatReplyThreadMessage), customChatContents
    var peerId: Int64? { switch self { case let .peer(id): return id; case let .replyThread(t): return t.peerId; case .customChatContents: return nil } }
}
struct ChatControllerParams { let nagramiXReadHistoryDisabled: Bool }
enum ControllerMode { case standard(Standard); enum Standard { case `default`, previewing } }
final class BoolPromise { var value = true; func set(_ value: Bool) { self.value = value } }
class Controller {}
final class NavigationController {
    var viewControllers: [Controller] = []
    func replaceControllersAndPush(controllers: [Controller], controller: Controller, animated: Bool, completion: () -> Void) {
        viewControllers = controllers + [controller]; completion()
    }
}
struct Filter { let id: Int32 }
final class ChatListV2PageInteractionHost {
    var chatListFilter: Filter? = Filter(id: 5)
    var nagramiXOpenChatWithoutReadReceipts: ((ChatListItem) -> Void)?
    func interaction() -> Interaction {
        let nodeInteraction = Interaction()
        // BRIDGE
        return nodeInteraction
    }
}
struct NavigateToChatControllerParams {
    enum Location {
        case peer(EnginePeer), replyThread(ChatReplyThreadMessage)
        var asChatLocation: ChatLocation { switch self { case let .peer(p): return .peer(id:p.id); case let .replyThread(t): return .replyThread(t) } }
    }
    enum Input { case text }; enum Keep { case always }
    let navigationController: NavigationController, chatController: ChatControllerImpl, context: Context, chatLocation: Location
    var chatLocationContextHolder: Int? = nil; var activateInput: Input? = nil
    let keepStack: Keep, useExisting: Bool; var parentGroupId: Group? = nil; var chatListFilter: Int32? = nil
    var pushController: ((Controller, Bool, @escaping () -> Void) -> Void)? = nil
    var completion: ((Controller?) -> Void)? = nil
    let forceOpenChat: Bool
}
final class Shared {
    var navigations: [NavigateToChatControllerParams] = []; var madeModes: [ControllerMode] = []
    var deferPush = false; var pushes: [() -> Void] = []
    func makeChatController(context: Context, chatLocation: ChatLocation, subject: Int?, botStart: Int?, mode: ControllerMode, params: ChatControllerParams?) -> ChatControllerImpl {
        madeModes.append(mode)
        let c = ChatControllerImpl(context:context,chatLocation:chatLocation)
        c.nagramiXReadHistoryDisabled = params?.nagramiXReadHistoryDisabled ?? false
        return c
    }
    func navigateToChatController(_ p: NavigateToChatControllerParams) {
        navigations.append(p)
        let push = {
            if let custom = p.pushController { custom(p.chatController, true, { p.completion?(p.chatController) }) }
            else { p.navigationController.viewControllers.append(p.chatController); p.completion?(p.chatController) }
        }
        if deferPush { pushes.append(push) } else { push() }
    }
}
final class Context { let account = Account(); let engine = Engine(); let sharedContext = Shared() }
final class Screen: Controller {
    let context = Context(); var navigationController: AnyObject?; var highlights = 0
    func clearRowHighlight() { highlights += 1 }
    func setup(_ host: ChatListV2PageInteractionHost) {
        // ROUTE
    }
}
struct MessageId: Equatable { let peerId: Int64; let id: Int32 }
struct Message { let id: MessageId }
typealias EngineRawMessage = Message
enum ChatInterfaceState { struct ReplyMessageSubject { let messageId: MessageId } }
struct InterfaceState {
    var reply: ChatInterfaceState.ReplyMessageSubject?
    func withUpdatedReplyMessageSubject(_ value: ChatInterfaceState.ReplyMessageSubject) -> Self { var s=self;s.reply=value;return s }
    func withUpdatedEditMessage(_ value: Int?) -> Self { self }
}
struct PresentationState {
    var renderedPeer: RenderedPeer?; var interface = InterfaceState(); var reply: Message?
    func updatedInterfaceState(_ f:(InterfaceState)->InterfaceState) -> Self { var s=self;s.interface=f(interface);return s }
    func updatedReplyMessage(_ m:Message)->Self { var s=self;s.reply=m;return s }
    func updatedEditMessageState(_ x:Int?)->Self { self }
    func updatedSearch(_ x:Int?)->Self { self }
    func updatedShowCommands(_ x:Bool)->Self { self }
}
final class DisplayNode { var focused = 0; func ensureInputViewFocused() { focused += 1 } }
final class Menu { var dismissed = 0; func dismiss(completion:()->Void) { dismissed += 1;completion() } }
final class ChatControllerImpl: Controller {
    let context:Context,chatLocation:ChatLocation
    var chatLocationContextHolder:Int?; var currentChatListFilter:Int32?; var navigationController:AnyObject?
    var nagramiXReadHistoryDisabled=false,nagramiXKeepFullChatAfterPreview=false
    var nagramiXPreviewCommitController:ChatControllerImpl?
    var nagramiXPendingPreviewReply:(location:ChatLocation,message:Message,subject:ChatInterfaceState.ReplyMessageSubject)?
    var presentationInterfaceState:PresentationState
    let canReadHistory=BoolPromise(),chatDisplayNode=DisplayNode(); var displayNode:Int { 0 }
    var currentContextController:Menu?
    init(context:Context,chatLocation:ChatLocation,chatLocationContextHolder:Int?=nil,chatListFilter:Int32?=nil) {
        self.context=context;self.chatLocation=chatLocation;self.chatLocationContextHolder=chatLocationContextHolder;self.currentChatListFilter=chatListFilter
        self.presentationInterfaceState=PresentationState(renderedPeer:chatLocation.peerId.map { RenderedPeer(peer:.user($0)) })
    }
    func updateChatPresentationInterfaceState(animated:Bool,interactive:Bool,saveInterfaceState:Bool,_ f:(PresentationState)->PresentationState) { presentationInterfaceState=f(presentationInterfaceState) }
    // COMMIT
    // STAGE_REPLY
}
final class WeakHost { weak var value: ChatListV2PageInteractionHost? }

@main struct Tests {
    static func main() {
        let screen=Screen(),host=ChatListV2PageInteractionHost(),nav=NavigationController()
        // The real page creates its interaction before setupRowActions binds it.
        let interaction=host.interaction(),item=ChatListItem(),row=Row()
        screen.navigationController=nav;nav.viewControllers=[screen];screen.setup(host)
        item.interaction=interaction;row.item=item
        row.nagramiXUpdateAvatarInteraction()
        check(row.avatarNode.isUserInteractionEnabled,"fresh ON enables avatar interaction without stories")
        var native=0;interaction.activateChatPreview={_,_,_,_,_ in native += 1}
        row.nagramiXHoldBeganOnAvatar=true;row.activate(ContextGesture(),.zero)
        check(screen.context.sharedContext.navigations.count==1,"active V2 bridge actually opens preview")
        let p=screen.context.sharedContext.navigations[0],preview=p.chatController
        check(preview.nagramiXReadHistoryDisabled && !preview.canReadHistory.value,"full route disables history receipts")
        if case .standard(.default)=screen.context.sharedContext.madeModes[0] { checks += 1 } else { check(false,"full conversation, not native peek") }
        check(p.forceOpenChat && !p.useExisting && p.chatListFilter==5,"forced separate preview preserves folder")
        check(p.parentGroupId == .root && screen.highlights==1 && native==0,"root route cancels native extraction")
        check(row.contextContainer.cancellations==1,"long hold cancels context extraction")
        NagramiXTabSettings.current.previewMessages=false;row.observeSettings()
        check(!row.nagramiXCanOpenAvatarWithoutReadReceipts && !row.avatarNode.isUserInteractionEnabled,"OFF immediately restores stock avatar hit testing")
        row.activate(ContextGesture(),.zero);check(native==1 && screen.context.sharedContext.navigations.count==1,"OFF retains exact native preview entry")
        row.nagramiXNativeAvatarInteractionEnabled=true;row.nagramiXUpdateAvatarInteraction()
        check(row.avatarNode.isUserInteractionEnabled,"stock story/community avatar remains interactive when OFF")
        row.nagramiXNativeAvatarInteractionEnabled=false
        NagramiXTabSettings.current.previewMessages=true;row.observeSettings()
        check(row.avatarNode.isUserInteractionEnabled,"ON takes effect without restarting row host")
        NagramiXTabSettings.current.chatActionsOnHold=false;row.observeSettings()
        check(row.appliedActionsOnHold == false,"turning off hold restores swipe actions")
        NagramiXTabSettings.current.chatActionsOnHold=true;row.observeSettings()
        check(row.appliedActionsOnHold == true,"turning hold back on disables swipe actions")
        row.nagramiXHoldBeganOnAvatar=false;row.activate(ContextGesture(),.zero);check(native==2,"outside avatar stays native")
        row.nagramiXHoldBeganOnAvatar=true;item.editing=true;row.activate(ContextGesture(),.zero);check(native==3,"editing never opens custom preview")
        item.editing=false;item.hasActiveRevealControls=true;check(!row.nagramiXCanOpenAvatarWithoutReadReceipts,"revealed row excluded")
        item.hasActiveRevealControls=false;interaction.isInlineMode=true;check(!row.nagramiXCanOpenAvatarWithoutReadReceipts,"inline picker excluded")
        interaction.isInlineMode=false;item.useCommunityViewLayout=true;check(!row.nagramiXCanOpenAvatarWithoutReadReceipts,"community layout unchanged")
        item.useCommunityViewLayout=false
        item.index = .forum(0,0,42,0,0);item.chatListLocation = .forum;interaction.nagramiXOpenChatWithoutReadReceipts?(item)
        if case let .replyThread(t)=screen.context.sharedContext.navigations.last!.chatLocation { check(t.peerId==7 && t.threadId==42 && !t.isMonoforumPost,"forum topic identity retained") } else { check(false,"forum route") }
        item.index = .chatList(0);item.chatListLocation = .savedMessagesChats(peerId:99)
        interaction.nagramiXOpenChatWithoutReadReceipts?(item);check(screen.context.engine.data.callbacks.count==1,"saved subchat resolves real parent")
        NagramiXTabSettings.current.previewMessages=false;let count=screen.context.sharedContext.navigations.count
        screen.context.engine.data.callbacks.removeFirst()(.channel(Channel(id:99,isMonoForum:true)))
        check(screen.context.sharedContext.navigations.count==count,"OFF during async resolution prevents custom navigation")
        NagramiXTabSettings.current.previewMessages=true;interaction.nagramiXOpenChatWithoutReadReceipts?(item)
        screen.context.engine.data.callbacks.removeFirst()(.channel(Channel(id:99,isMonoForum:true)))
        if case let .replyThread(t)=screen.context.sharedContext.navigations.last!.chatLocation { check(t.peerId==99 && t.threadId==7 && t.isMonoforumPost,"saved/monoforum parent and thread retained") } else { check(false,"saved route") }
        let weakHost=WeakHost();var transient:ChatListV2PageInteractionHost?=ChatListV2PageInteractionHost();weakHost.value=transient
        screen.setup(transient!);let stale=transient!.interaction();transient=nil
        check(weakHost.value==nil,"screen route and interaction do not retain page host")
        stale.nagramiXOpenChatWithoutReadReceipts?(item)
        check(screen.context.engine.data.callbacks.isEmpty,"released page cannot start navigation")
        var pendingHost:ChatListV2PageInteractionHost?=ChatListV2PageInteractionHost()
        screen.setup(pendingHost!);let pendingInteraction=pendingHost!.interaction()
        let pendingWeak=WeakHost();pendingWeak.value=pendingHost
        pendingInteraction.nagramiXOpenChatWithoutReadReceipts?(item);let beforeRelease=screen.context.sharedContext.navigations.count
        pendingHost=nil;check(pendingWeak.value==nil,"async parent fetch does not retain page host")
        screen.context.engine.data.callbacks.removeFirst()(.user(99))
        check(screen.context.sharedContext.navigations.count==beforeRelease,"released page cannot finish async navigation")
        preview.navigationController=nav;nav.viewControllers=[screen,preview];preview.currentChatListFilter=5;preview.currentContextController=Menu()
        let message=Message(id:MessageId(peerId:7,id:10)),subject=ChatInterfaceState.ReplyMessageSubject(messageId:MessageId(peerId:7,id:10))
        check(preview.nagramiXCommitReadOnlyPreview(reply:(message,subject)),"reply consumes read-only preview")
        let active=nav.viewControllers.last as! ChatControllerImpl
        check(active !== preview && !active.nagramiXReadHistoryDisabled && active.canReadHistory.value,"reply opens normal readable chat")
        check(active.nagramiXKeepFullChatAfterPreview && active.presentationInterfaceState.reply?.id==message.id,"reply preserves full conversation and selected message")
        check(active.nagramiXPendingPreviewReply?.subject.messageId==message.id && active.chatDisplayNode.focused==1,"staged reply survives load and focuses input")
        check(nav.viewControllers.count==2 && preview.currentContextController!.dismissed==1,"commit dismisses menu and replaces only preview")
        preview.nagramiXCommitReadOnlyPreview(reply:(message,subject));check(nav.viewControllers.count==2,"repeated reply does not stack controllers")
        nav.viewControllers.removeLast();check(nav.viewControllers.last === screen,"single Back returns to list")
        preview.nagramiXPreviewCommitController=nil;nav.viewControllers=[screen,preview];preview.currentContextController=nil
        var committed:ChatControllerImpl?
        preview.nagramiXCommitReadOnlyPreview(completion:{committed=$0})
        check(nav.viewControllers.count==2 && nav.viewControllers.last === committed && committed?.nagramiXKeepFullChatAfterPreview==true,"explicit action commits to full ordinary chat")
        nav.viewControllers=[screen];let prior=screen.context.sharedContext.navigations.count
        preview.nagramiXCommitReadOnlyPreview(reply:(message,subject));check(screen.context.sharedContext.navigations.count==prior,"closed preview cannot resurrect chat")
        check(!active.nagramiXCommitReadOnlyPreview(),"ordinary chat bypasses preview commit")
        print("avatar V2 production checks: \(checks)")
    }
}
