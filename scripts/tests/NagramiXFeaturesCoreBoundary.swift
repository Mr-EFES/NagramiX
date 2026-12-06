extension MessageId { typealias Id = Int32 }
// Bounded Postbox/network/Core DTOs. Production senders, validation and commit run unchanged.
enum UpdateGroup { case updatePts(pts: Int32, ptsCount: Int32) }
typealias Postbox = TestPostbox
typealias Network = TestNetwork
enum SyncCoreRequestError { case transient; case definite(code: Int, description: String) }
enum SyncCoreReadStateCommitResult { case applied, superseded }
struct SyncCoreReadStateKey { let peer: UInt64; let thread: UInt64? }
struct SyncCoreReadStateSlot {
    let peerId: PeerId; let threadId: Int64?
    init(_ key: SyncCoreReadStateKey) { peerId=PeerId(Int64(bitPattern:key.peer)); threadId=key.thread.map{Int64(bitPattern:$0)} }
}
enum SyncCoreReadStateAnswer { case failed(error: SyncCoreRequestError); case pushed(content: Any); case state(mark: UInt64, content: Any) }
enum PeerReadStateSynchronizationOperation { case Push(Int, Bool); case Validate }
final class Epoch { var value=0; func with<T>(_ f: (Int)->T)->T { f(value) } }
final class Logger { static let shared=Logger(); func log(_ area: String, _ text: String) {} }
private var operations: [PeerId:PeerReadStateSynchronizationOperation]=[:]
extension Transaction {
    func getIncomingReadStateSynchronizationOperation(_ id:PeerId)->PeerReadStateSynchronizationOperation? { operations[id] }
    func confirmSynchronizedIncomingReadState(_ id:PeerId) { operations[id]=nil }
    func setNeedsIncomingReadStateSynchronization(_ id:PeerId) { operations[id] = .Validate }
    func setNeedsIncomingReadStatePush(_ id:PeerId,thenSync:Bool) { operations[id] = .Push(0,thenSync) }
    func resetIncomingReadStates(_ states:[PeerId:[Int32:PeerReadState]]) {
        for (id,values) in states { bulkStates[id]=values; operations[id]=nil }
    }
}
func syncCoreReadStateRequest<T>(_ request:Signal<T,TestNetworkError>)->Signal<T,SyncCoreRequestError> {
    Signal { sub in request.start(next:sub.putNext,error:{_ in sub.putError(.transient)},completed:sub.putCompletion) }
}
func syncCoreReadStateAnswer(_ request:Signal<SyncCoreReadStateAnswer,SyncCoreRequestError>)->Signal<SyncCoreReadStateAnswer,NoError> {
    request |> `catch` { error in .single(.failed(error:error)) }
}
let syncCoreReadStatePeerNotStored=SyncCoreRequestError.definite(code:0,description:"peer not stored")
extension Signal {
    static func fail(_ error:E)->Signal<T,E> { Signal { $0.putError(error);return emptyDisposable } }
}
// Dialog APIs retain their real 13.5 payload/call shapes; no server or SDK is simulated.
extension Api {
    struct Message { let timestamp:Int32? }
    struct MessageList { let messages:[Message] }
    enum History { case channelMessages(MessageList), messages(MessageList), messagesSlice(MessageList), messagesNotModified }
    struct ServerDialog {
        let flags:Int32; let readInboxMaxId:Int32; let readOutboxMaxId:Int32; let topMessage:Int32; let unreadCount:Int32; let draft:Int
    }
    enum ServerDialogCase {
        case dialog(ServerDialog), dialogCommunity, dialogFolder
        var peerId:PeerId { BulkReadReconciliationTests.id }
    }
    struct DialogList { let dialogs:[ServerDialogCase] }
    enum PeerDialogs { case peerDialogs(DialogList) }
}
private var serverDialog=Api.ServerDialog(flags:0,readInboxMaxId:3,readOutboxMaxId:4,topMessage:12,unreadCount:9,draft:7)
private var drafts:[Int]=[]
extension Api.functions.messages {
    static func getHistory(peer:Api.InputPeer,offsetId:Int32,offsetDate:Int32,addOffset:Int32,limit:Int32,maxId:Int32,minId:Int32,hash:Int64)->TestRequest<Api.History> {
        TestRequest(peer:-2,maxId:0,response:{_ in .messages(.init(messages:[.init(timestamp:1)]))})
    }
    static func getPeerDialogs(peers:[Api.Dialog])->TestRequest<Api.PeerDialogs> {
        TestRequest(peer:-3,maxId:0,response:{_ in .peerDialogs(.init(dialogs:[.dialog(serverDialog)]))})
    }
}
func _internal_applyFetchedDialogDraft(transaction:Transaction,accountPeerId:PeerId,peerId:PeerId,threadId:Int64?,draft:Int) { drafts.append(draft) }
enum PreferencesKeys {
 static var pendingThreadReads:ValueBoxKey {let k=ValueBoxKey(length:16);k.setInt64(0,value:1001);k.setInt64(8,value:0);return k}
}
func castError<T,E>(_ type:E.Type)->(Signal<T,NoError>)->Signal<T,E> {
 { signal in Signal { sub in signal.start(next:sub.putNext,completed:sub.putCompletion) } }
}
func ==<A:Equatable,B:Equatable>(_ lhs:[(A,B)],_ rhs:[(A,B)])->Bool {
 lhs.count==rhs.count && zip(lhs,rhs).allSatisfy{pair in pair.0.0 == pair.1.0 && pair.0.1 == pair.1.1}
}
