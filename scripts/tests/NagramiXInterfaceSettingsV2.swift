import Foundation
#if canImport(Glibc)
import Glibc
#else
import Darwin
#endif
// SIGNALS
let testDefaults = UserDefaults(suiteName: "NagramiXInterfaceSettingsV2Probe")!
enum NagramiXTabSettings {
    enum Key { // KEY
    }
    // NOTIFICATION
    // GETTER
    static func set(_ enabled:Bool) {
        let previousUnreadChatsFirst = unreadChatsFirstEnabled
        let value = (unreadChatsFirst: enabled, ignored: false)
        // SETTER
        // NOTIFY
    }
}
public struct ChatListFilter: Equatable { let id:Int }
public struct ChatIndex: Comparable {
    let order:Int
    var pinningIndex:Int? = nil
    public static func < (a:Self,b:Self)->Bool { a.order < b.order }
}
public enum EngineChatListIndex: Comparable {
    case chatList(ChatIndex), forum(Int)
    public static func < (a:Self,b:Self)->Bool {
        switch (a,b) {
        case let (.chatList(a),.chatList(b)): return a < b
        case let (.forum(a),.forum(b)): return a < b
        default: return false
        }
    }
}
public struct ReadState { let count:Int32 }
public struct PeerData {
    let id:Int
    var index:EngineChatListIndex
    var readState:ReadState?
    var promoInfo:Int? = nil
    var nagramiXUnreadCount:Int? = nil
    var sortIndex:Int { if case let .chatList(x)=index {return x.order};return 0 }
}
public enum ChatListNodeEntry: Comparable {
    case HeaderEntry, PeerEntry(PeerData), GroupReferenceEntry, ArchiveIntro, EmptyIntro, ContactEntry, SectionHeader, HoleEntry
    var sortIndex:Int {
        if case let .PeerEntry(x)=self {return x.sortIndex}; return Int.max
    }
    public static func == (a:Self,b:Self)->Bool {
        if case let .PeerEntry(a)=a, case let .PeerEntry(b)=b {return a.id==b.id};return false
    }
    public static func < (lhs:Self,rhs:Self)->Bool {
        // ACTUAL_COMPARATOR_RANK
        return lhs.sortIndex < rhs.sortIndex
    }
}
public final class EngineChatList {
    public struct Item { public typealias Index = EngineChatListIndex }
    let items:[ChatListNodeEntry]
    let hasEarlier:Bool,hasLater:Bool,isLoading:Bool
    init(_ items:[ChatListNodeEntry],earlier:Bool=false,later:Bool=false,loading:Bool=false) {
        self.items=items;hasEarlier=earlier;hasLater=later;isLoading=loading
    }
}
public enum ChatListControllerLocation {case chatList,forum,savedMessagesChats}
public enum ListViewScrollPosition {case top}
public enum ScrollDirection {case Up,Down}
public enum ChatListNodeViewScrollPosition {case index(index:ChatIndex,position:ListViewScrollPosition,directionHint:ScrollDirection,animated:Bool)}
public enum ViewUpdateType {case Initial,InitialUnread,Generic,FillHole}
// LOCATION_MODEL
// UPDATE_MODEL
public final class Account {
    struct Active {let location:ChatListControllerLocation;let request:ChatListNodeLocation;let unreadOnly:Bool;let subscriber:Subscriber<ChatListNodeViewUpdate,NoError>}
    var rows:[ChatListNodeEntry]=[]
    var active:[UUID:Active]=[:]
    var calls:[(count:Int,filter:Int?,unreadOnly:Bool,kind:String)]=[]
    var loading=false
    var disposals=0
    func emit(_ active:Active) {
        let count:Int,kind:String
        switch active.request {
        case let .initial(c,_):count=c;kind="initial"
        case .navigation:count=50;kind="navigation"
        case .scroll:count=50;kind="scroll"
        }
        var candidates=rows
        if let filter=active.request.filter {
            candidates=candidates.filter {if case let .PeerEntry(p)=$0 {return p.id%2==filter.id%2};return true}
        }
        if active.unreadOnly {
            candidates=candidates.filter {if case let .PeerEntry(p)=$0{return p.readState?.count ?? 0 > 0};return true}
        }
        calls.append((count,active.request.filter?.id,active.unreadOnly,kind))
        let visible=Array(candidates.suffix(count))
        active.subscriber.putNext(ChatListNodeViewUpdate(list:EngineChatList(visible,earlier:candidates.count>count,loading:loading),type:.Initial,scrollPosition:nil))
    }
    func update(){for value in Array(active.values){emit(value)}}
}
func chatListViewForLocation(chatListLocation:ChatListControllerLocation,location:ChatListNodeLocation,account:Account,shouldLoadCanMessagePeer:Bool,unreadOnly:Bool=false,navigationCount:Int=50)->Signal<ChatListNodeViewUpdate,NoError> {
    Signal { subscriber in
        let id=UUID(),active=Account.Active(location:chatListLocation,request:location,unreadOnly:unreadOnly,subscriber:subscriber)
        account.active[id]=active;account.emit(active)
        return ActionDisposable { account.active.removeValue(forKey:id);account.disposals += 1 }
    }
}
// READ_VIEW
// RANKER
// SETTING_SIGNAL
enum ChatListV2Window {static let navigationCount=50}
func delay<T,E>(_ seconds:Double,queue:Queue)->(Signal<T,E>)->Signal<T,E> {{ $0 }}
final class PipelineProbe {
    struct Request: Equatable {var location:ChatListNodeLocation;var unreadOnly:Bool}
    let locationRequest:ValuePromise<Request>
    init(_ filter:ChatListFilter?=nil,unreadOnly:Bool=false) {
        locationRequest=ValuePromise(Request(location:.initial(count:80,filter:filter),unreadOnly:unreadOnly),ignoreRepeated:true)
    }
    func views(location:ChatListControllerLocation,account:Account)->Signal<(ChatListNodeViewUpdate,Request),NoError> {
        // ACTUAL_V2_VIEWS
        return views
    }
}
struct PageUpdate {
    let nagramiXUnreadChatsFirst:Bool
    let nagramiXUnreadViewIsExpanding:Bool
    var items:[Int]=[]
    var chatIndices:[EngineChatList.Item.Index?]=[]
}
struct Requests {var isPending:Bool=false}
enum ChatListV2WindowRequest {case around(Int)}
struct Logger {static let shared=Self();func log(_ tag:String,_ text:String){}}
func chatListV2NearestChatIndex(_ indices:[EngineChatList.Item.Index?],around:Int)->EngineChatList.Item.Index? { indices.first ?? nil }
final class PageRoutingProbe {
    var requests=Requests()
    var current:PageUpdate?
    var filter:ChatListFilter?
    var requested:[ChatListNodeLocation]=[]
    // PENDING
    @discardableResult func setLocationRequest(_ value:ChatListNodeLocation)->Bool {requested.append(value);return true}
    // WINDOW_REQUEST
    // KEYBOARD_REQUEST
}
func render(_ update:ChatListNodeViewUpdate)->[ChatListNodeEntry] {
    var entries=update.list.items
    // ACTUAL_RANK_CALL
    return Array(entries.reversed())
}
struct InlineTranslation {let nagramiXInlineHidden:Bool}
func translateAction(_ richTranslationPage:Int?,_ canTranslate:Bool,_ inlineTranslation:InlineTranslation?)->Bool {
    // TRANSLATION_DECISION
    return false
}
// TESTS
private var checks=0
private func check(_ value:Bool,_ message:String) {
    if !value {fputs("FAIL \(message)\n",stderr);exit(91)};checks += 1
}
private func pump(_ condition:()->Bool) {
    let until=Date().addingTimeInterval(2)
    while !condition() && Date()<until {RunLoop.current.run(until:Date().addingTimeInterval(0.002))}
    check(condition(),"reactive view completes bounded expansion")
}
private func ids(_ rows:[ChatListNodeEntry])->[Int] {rows.compactMap {if case let .PeerEntry(p)=$0{return p.id};return nil}}
@main struct InterfaceSettingsTests {
 static func main() {
    testDefaults.removePersistentDomain(forName:"NagramiXInterfaceSettingsV2Probe")
    defer {testDefaults.removePersistentDomain(forName:"NagramiXInterfaceSettingsV2Probe")}
    check(NagramiXTabSettings.unreadChatsFirstEnabled,"fresh unread-first ON")
    let account=Account()
    account.rows=(0..<205).map { .PeerEntry(PeerData(id:$0,index:.chatList(ChatIndex(order:$0)),readState:ReadState(count:$0==0 ? 999 : Int32($0%5)))) }
    let pipeline=PipelineProbe()
    var updates:[ChatListNodeViewUpdate]=[]
    var subscription:Disposable?=pipeline.views(location:.chatList,account:account).start(next:{update,_ in updates.append(update)})
    check(updates.first?.nagramiXUnreadChatsFirst == true,"V2 selects unread-folder source")
    pump { updates.last?.list.hasEarlier == false }
    check(account.calls.map{$0.count}==[80,160,320],"older unread chat is loaded beyond first page")
    check(ids(render(updates.last!)).first==0,"old chat with largest unread count ranks first")
    check(account.active.count==1,"expansion cancels prior view subscriptions")
    for update in updates {check(update.nagramiXUnreadChatsFirst,"rank flag carried with own view snapshot")}
    account.rows[0] = .PeerEntry(PeerData(id:0,index:.chatList(ChatIndex(order:0)),readState:ReadState(count:0)))
    account.update()
    check(ids(render(updates.last!)).last==0,"reading chat returns it to native chronological read section")
    let calls=account.calls.count
    NagramiXTabSettings.set(false)
    check(!NagramiXTabSettings.unreadChatsFirstEnabled,"stored OFF respected")
    check(account.calls.count==calls+1 && updates.last?.nagramiXUnreadChatsFirst==false,"warm OFF cancels ranked view and selects native view")
    check(ids(render(updates.last!)).first==204,"OFF restores native order")
    NagramiXTabSettings.set(true)
    pump{updates.last?.list.hasEarlier==false}
    check(account.active.count==1,"warm ON has one live view")
    subscription?.dispose();subscription=nil
    check(account.active.isEmpty,"disposing page cancels native view")
    let disposedCalls=account.calls.count
    NagramiXTabSettings.set(false);NagramiXTabSettings.set(true)
    check(account.calls.count==disposedCalls,"disposed page removes settings observer")

    let older=PeerData(id:500,index:.chatList(ChatIndex(order:0)),readState:ReadState(count:7))
    let newer=PeerData(id:501,index:.chatList(ChatIndex(order:1)),readState:ReadState(count:7))
    let pinned=PeerData(id:502,index:.chatList(ChatIndex(order:2,pinningIndex:0)),readState:ReadState(count:0))
    let promo=PeerData(id:503,index:.chatList(ChatIndex(order:3)),readState:ReadState(count:99),promoInfo:1)
    var rows:[ChatListNodeEntry]=[.PeerEntry(older),.ContactEntry,.PeerEntry(newer),.PeerEntry(pinned),.PeerEntry(promo),.HeaderEntry]
    nagramiXSortUnreadChatListEntries(&rows)
    check(ids(Array(rows.reversed()))==[503,502,501,500],"pins/promos stay in native slots and equal unread counts use native date order")
    if case .ContactEntry=rows[1] {check(true,"contact slot unchanged")}else{check(false,"contact slot unchanged")}
    var holeRows:[ChatListNodeEntry]=[.PeerEntry(newer),.HoleEntry,.PeerEntry(older)]
    nagramiXSortUnreadChatListEntries(&holeRows)
    check(ids(holeRows)==[501,500],"hole view is not prematurely reordered")
    let folder=PipelineProbe(ChatListFilter(id:1),unreadOnly:true)
    var folderUpdates:[ChatListNodeViewUpdate]=[]
    let folderSubscription=folder.views(location:.chatList,account:account).start(next:{u,_ in folderUpdates.append(u)})
    pump{folderUpdates.last?.list.hasEarlier==false}
    check(ids(render(folderUpdates.last!)).allSatisfy{$0%2==1 && $0%5 != 0},"folder predicate and Show Unread preserved together")
    check(account.calls.last?.filter==1 && account.calls.last?.unreadOnly==true,"native unreadOnly and filter forwarded to expanding view")
    folderSubscription.dispose()
    let forum=PipelineProbe();var forumFlag:Bool?
    let f=forum.views(location:.forum,account:account).start(next:{u,_ in forumFlag=u.nagramiXUnreadChatsFirst})
    check(forumFlag==false,"forum retains native source even when setting ON");f.dispose()

    let holeAccount=Account();holeAccount.rows=account.rows;holeAccount.loading=true
    var holes:[ChatListNodeViewUpdate]=[]
    let h=PipelineProbe().views(location:.chatList,account:holeAccount).start(next:{u,_ in holes.append(u)})
    check(holeAccount.calls.count==1,"loading holes prevent expansion")
    holeAccount.loading=false;holeAccount.update()
    pump{holes.last?.list.hasEarlier==false};h.dispose()
    check(holeAccount.active.isEmpty,"expanded hole view disposes")

    let routing=PageRoutingProbe()
    for ranked in [false,true] {for expanding in [false,true] {for pending in [false,true] {
        routing.requests.isPending=pending
        routing.current=PageUpdate(nagramiXUnreadChatsFirst:ranked,nagramiXUnreadViewIsExpanding:expanding,items:[1],chatIndices:[.chatList(ChatIndex(order:1))])
        check(routing.isRequestPending==(pending || expanding),"keyboard target waits during unread expansion")
        routing.requested=[];routing.request(.around(0))
        check(routing.requested.count==(ranked ? 0:1),"automatic chronological window cannot restart unread expansion")
        routing.requested=[];let sent=routing.requestWindow(around:.chatList(ChatIndex(order:1)))
        check(sent == !ranked && routing.requested.count==(ranked ? 0:1),"keyboard uses full unread view and native window when OFF")
    }}}
    for enabled in [false,true] {for rich in [false,true] {for eligible in [false,true] {
        testDefaults.set(enabled,forKey:"nagramix.context.translate")
        check(translateAction(rich ? 1:nil,eligible,nil)==(enabled && eligible),"ordinary and rich Translate obey checkbox")
    }}}
    testDefaults.set(false,forKey:"nagramix.context.translate")
    check(translateAction(nil,false,InlineTranslation(nagramiXInlineHidden:false)),"Show Original remains accessible while menu toggle OFF")
    check(!translateAction(nil,true,InlineTranslation(nagramiXInlineHidden:true)),"hidden old translation does not bypass OFF")
    print("interface settings V2 checks: \(checks)")
 }
}
