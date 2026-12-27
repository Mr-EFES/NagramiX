"""Production fixtures for message and media behavior on the 13.5 API boundaries."""
from pathlib import Path
import hashlib
import json
import re
from chat_interaction_arguments import argument_expression, syntax_view
from validate_quick_format import block
from profile_background_effect import checked_plan as profile_background_plan
from message_drafts import previous_bytes as before_message_drafts

ROOT = Path(__file__).resolve().parents[1]


def copy_payload_fixture(source):
    from validate_copy_delivery import payload_fixture, clean
    code=payload_fixture(source)
    # This fixture covers prepared payload bytes and entities. Native forwarding
    # has its own typed routing fixture; omit those unrelated API entry points.
    for marker in ('func nagramiXCanForwardWithoutAuthor(', 'func nagramiXMessagesRequiringCopy(', 'func nagramiXMessagesWithoutAuthor('):
        code=code.replace(block(code,marker),'')
    code=code.replace(block(code,'func nagramiXPrepareRecipientCopies('),'')
    code=code.replace(block(code,'@main struct CopyDeliveryTests {'),PAID_PAYLOAD_TESTS)
    media=source/'submodules/NagramiXMediaSettings/Sources'
    actual=clean((media/'NagramiXReadModeSettings.swift').read_text()+'\n'+(media/'NagramiXPrivacySettings.swift').read_text())
    code=code.replace(block(code,'struct NagramiXPrivacySettings {'),actual)
    code=code.replace('NagramiXPrivacySettings.current.bypassScreenshots = free','NagramiXPrivacySettings.update { $0.bypassScreenshots = free }')
    code=code.replace('var isTemporary=false }','var isTemporary=false; var deletedAt:Int32=0 }')
    page=(source/'submodules/TelegramCore/Sources/SyncCore/SyncCore_InstantPage.swift').read_text()
    assert 'public let noAnimatePaths:' in page
    code=code.replace('    let views: Int32?\n','    let views: Int32?\n    let noAnimatePaths:Set<[Int]>\n')
    code=code.replace('url: String, views: Int32?) {','url: String, views: Int32?, noAnimatePaths:Set<[Int]>=[]) {')
    code=code.replace('self.rtl = rtl; self.url = url; self.views = views','self.rtl = rtl; self.url = url; self.views = views;self.noAnimatePaths=noAnimatePaths')
    core=source/'submodules/TelegramCore/Sources/Utils'
    archive=(core/'NagramiXMessageArchive.swift').read_text()
    capture=(core/'NagramiXCaptureProtectionPolicy.swift').read_text()
    actuals='\n'.join(block(capture,marker) for marker in (
        'public func nagramiXTemporaryMessagesEnabled(', 'private func nagramiXIsTemporaryMessage(attributes:',
        'private func nagramiXIsSupportedTemporaryMessage(', 'public func nagramiXCanRetainTemporaryMessage(_ message: Message)'))
    actuals+='\nextension Message {\n'+block(archive,'    var nagramiXShowsArchiveNotice:')+'\n}\n'
    actuals+='\n'+'\n'.join(block(archive,marker) for marker in ('public func nagramiXMapPollMedia(', 'public func nagramiXPollMediaAttachments('))
    adapters='''
struct ForwardOptionsMessageAttribute:MessageAttribute { var hideNames:Bool;var hideCaptions:Bool }
struct EphemeralOutgoingMessageAttribute:MessageAttribute {}
extension Namespaces.Peer { static let CloudGroup:Int32=1 }
extension Namespaces.Message { static let Local:Int32=1;static let SecretIncoming:Int32=4 }
'''
    code=clean(code+'\n'+actuals+'\n'+adapters)
    code=code.replace('copiedPoll.correctAnswers == [Data([1])]', 'copiedPoll.correctAnswers == [copiedPoll.options[0].opaqueIdentifier]')
    return 'import Foundation\n'+code


PAID_PAYLOAD_TESTS=r'''
@main struct PaidPayloadTests {
 static func main() throws {
  var checks=0
  func check(_ value:Bool,_ message:String) {if !value{print(message);exit(91)};checks+=1}
  let root=URL(fileURLWithPath:NSTemporaryDirectory()).appendingPathComponent(UUID().uuidString)
  try FileManager.default.createDirectory(at:root,withIntermediateDirectories:true)
  defer {try? FileManager.default.removeItem(at:root)}
  let first=root.appendingPathComponent("first.bin"),second=root.appendingPathComponent("second.bin")
  let firstBytes=Data([1,2,3,4,0,255]),secondBytes=Data([6,7,8,9,10])
  try firstBytes.write(to:first);try secondBytes.write(to:second)
  let account=Account(MediaBox());account.postbox.mediaBox.paths=["a":first.path,"b":second.path]
  let a=TelegramMediaFile(resource:CloudResource("a")),b=TelegramMediaFile(resource:CloudResource("b"))
  var post=Message();post.text="Formatted 😀 caption";post.attributes=[TextEntitiesMessageAttribute(entities:[Entity(value:"bold:0..<9")])]
  post.media=[TelegramMediaPaidContent(extendedMedia:[.full(a),.full(b)])]
  let stageA=NagramiXArchivedMediaCopy(mediaBox:account.postbox.mediaBox),stageB=NagramiXArchivedMediaCopy(mediaBox:account.postbox.mediaBox)
  guard let one=nagramiXCopyMessagesAsNew([post],account:account,mediaCopy:stageA),let two=nagramiXCopyMessagesAsNew([post],account:account,mediaCopy:stageB) else {check(false,"complete paid bundle can be copied");return}
  check(one.count==2 && two.count==2,"complete paid bundle preserves all media slots")
  check(one[0].text==post.text && one[1].text.isEmpty,"paid bundle preserves caption once")
  check(one[0].attributes.contains{$0 is TextEntitiesMessageAttribute},"paid bundle preserves caption formatting")
  check(one[0].localGroupingKey != nil && one[0].localGroupingKey==one[1].localGroupingKey,"paid media remain one album")
  check(one[0].localGroupingKey != two[0].localGroupingKey,"recipients have independent album identities")
  for index in 0..<2 {
   let left=one[index].mediaReference!.media as! TelegramMediaFile,right=two[index].mediaReference!.media as! TelegramMediaFile
   let lr=left.resource as! LocalFileReferenceMediaResource,rr=right.resource as! LocalFileReferenceMediaResource
   check(lr.localFilePath != rr.localFilePath,"recipients have independent upload files")
   let bytes=try Data(contentsOf:URL(fileURLWithPath:rr.localFilePath))
   check(bytes==(index==0 ? firstBytes:secondBytes),"paid media retain complete original bytes")
  }
  post.media=[TelegramMediaPaidContent(extendedMedia:[.full(a),.preview])]
  check(nagramiXCopyMessagesAsNew([post],account:account)==nil,"unavailable paid preview cannot become fabricated media")
  let page=InstantPage(blocks:["paragraph"],rawMedia:[:],isComplete:true,rtl:false,url:"",views:nil,noAnimatePaths:Set([[0],[0,2]]))
  var rich=Message();rich.text="article";rich.attributes=[RichTextMessageAttribute(instantPage:page,fullInstantPage:nil)]
  guard let copied=nagramiXCopyMessagesAsNew([rich],account:account)?.first,
   let copiedPage=copied.attributes.compactMap({$0 as? RichTextMessageAttribute}).first?.instantPage else {check(false,"rich copy remains a complete post");return}
  check(copiedPage.noAnimatePaths==page.noAnimatePaths,"13.5 noAnimatePaths preserved by the restored builder")
  print("full paid bundle payload checks: \(checks)")
 }
}
'''


def copy_recovery_fixture(source):
    from local_copy_group_failure_runtime import BOUNDARY
    from local_copy_delivery_runtime import signal_runtime
    manager=(source/'submodules/TelegramCore/Sources/State/PendingMessageManager.swift').read_text()
    info=(source/'submodules/TelegramCore/Sources/SyncCore/SyncCore_OutgoingContentInfoMessageAttribute.swift').read_text()
    outgoing=(source/'submodules/TelegramCore/Sources/SyncCore/SyncCore_OutgoingMessageInfoAttribute.swift').read_text()
    assert 'public let uniqueId: Int64' in outgoing
    single=block(manager,'                        if error.errorDescription.hasPrefix("FILEREF_INVALID")')
    # This condition contains its own allSatisfy closure. Start at its final
    # opening brace, not at the first brace inside the condition.
    start=manager.index('                            if errorText.hasPrefix("FILEREF_INVALID")')
    opening=manager.rfind('{',start,manager.index('\n',start))
    view=syntax_view(manager);depth=1
    for end in range(opening+1,len(view)):
        depth+=(view[end]=='{')-(view[end]=='}')
        if depth==0:break
    assert depth==0
    group=manager[start:end+1]
    fallback=block(manager,'                        if let fallback = nagramiXCopyServerFallbackText(')
    refresh=block(manager,'    private func nagramiXRefreshCopiedMediaReferencesIfNeeded(')
    assert 'guard error.hasPrefix("FILEREF_INVALID") || error.hasPrefix("FILE_REFERENCE_") else { return false }' in refresh
    boundary=BOUNDARY.replace('final class Media {','class Media {')
    boundary=boundary.replace('static let nagramiXCopy = Self(rawValue: 2)','static let nagramiXCopy = Self(rawValue: 2); static let disableLinkPreviews = Self(rawValue:1)')
    boundary=boundary.replace('    let flags: OutgoingContentInfoFlags\n    init(flags: OutgoingContentInfoFlags) { self.flags = flags }',
     '    let flags: OutgoingContentInfoFlags\n    let nagramiXCopyFallbackText:String?\n    init(flags: OutgoingContentInfoFlags,nagramiXCopyFallbackText:String?=nil) { self.flags = flags;self.nagramiXCopyFallbackText=nagramiXCopyFallbackText }')
    extra=r'''
final class TelegramMediaImage: Media {}
final class TelegramMediaFile: Media {}
final class TelegramMediaPoll: Media {}
final class TelegramMediaGame: Media {}
final class TelegramMediaTodo: Media {}
final class OutgoingMessageInfoAttribute: MessageAttribute { let uniqueId:Int64; init(_ id:Int64){ uniqueId=id } }
struct MessageTextEntity { enum Kind { case Url }; let range:Range<Int>;let type:Kind }
final class TextEntitiesMessageAttribute: MessageAttribute { let entities:[MessageTextEntity];init(entities:[MessageTextEntity]){self.entities=entities} }
struct RpcError { let errorDescription:String }
func deliverOn<T,E>(_ queue:Queue)->(Signal<T,E>)->Signal<T,E> { { $0 } }
final class PendingMessageContext { var forcedReuploadOnce=false }
final class CopyRecoveryProbe {
 var messageContexts:[MessageId:PendingMessageContext]=[:]
 var sends:[[MessageId]]=[]
 var failures:[[MessageId]]=[]
 func beginSendingMessages(_ ids:[MessageId]){sends.append(ids)}
 // For the three explicit media rejections this native leaf returns false
 // before touching any database state (checked against the actual header above).
 func nagramiXRefreshCopiedMediaReferencesIfNeeded(messages:[Message],error:String,indices:[Int]?=nil)->Bool {false}
 func single(_ message:Message,_ error:RpcError,postbox:Postbox) {
  let messageId=message.id;let queue=Queue.shared
  guard let context=messageContexts[messageId] else {return};let strongSelf=self
// FALLBACK
// SINGLE
  failures.append([messageId])
 }
 func group(_ messages:[(Message,Int)],_ errorText:String)->Signal<Void,NoError> {
  let strongSelf=self
// GROUP
  failures.append(messages.map{$0.0.id});return .complete()
 }
}
@main struct RecoveryTests {
 static func main() {
  var checks=0
  func check(_ value:Bool,_ label:String){if !value {print(label);exit(91)};checks+=1}
  func message(_ id:Int32,media:[Media],copy:Bool=true,forward:Bool=false,card:String?=nil)->Message {
   var attrs:[MessageAttribute]=[OutgoingMessageInfoAttribute(Int64(id)*1000),OtherAttribute()]
   if copy{attrs.append(OutgoingContentInfoMessageAttribute(flags:[.nagramiXCopy],nagramiXCopyFallbackText:card))}
   if forward{attrs.append(ForwardSourceInfoAttribute())}
   return Message(id:.init(peerId:1,namespace:0,id:id),globallyUniqueId:Int64(id)*10,groupingKey:3,threadId:7,timestamp:100,flags:[.Unsent],tags:[],globalTags:[],localTags:["local"],forwardInfo:nil,author:Peer(id:1),text:"source",attributes:attrs,media:media)
  }
  for error in ["CHAT_FORWARDS_RESTRICTED","MEDIA_EMPTY","MEDIA_INVALID"] {
   for media:Media in [TelegramMediaImage(1),TelegramMediaFile(2),TelegramMediaPoll(3)] {
    let m=message(17,media:[media]);let p=CopyRecoveryProbe();p.messageContexts[m.id]=PendingMessageContext();let db=Postbox([m],grouped:nil)
    p.single(m,RpcError(errorDescription:error),postbox:db)
    check(p.sends==[[m.id]] && p.messageContexts[m.id]!.forcedReuploadOnce,"single explicit rejection uploads the same pending copy")
    p.single(m,RpcError(errorDescription:error),postbox:db)
    check(p.sends.count==1 && p.failures==[[m.id]],"single upload retry is bounded")
    let second=message(18,media:[media]);let g=CopyRecoveryProbe();for value in [m,second]{g.messageContexts[value.id]=PendingMessageContext()}
    _ = g.group([(m,0),(second,0)],error).start()
    check(g.sends==[[m.id,second.id]],"whole copied album uploads after explicit rejection")
    _ = g.group([(m,0),(second,0)],error).start()
    check(g.sends.count==1 && g.failures==[[m.id,second.id]],"album upload retry is bounded")
   }
  }
  for error in ["TIMEOUT","USER_BANNED_IN_CHANNEL","CHAT_WRITE_FORBIDDEN"] {
   let m=message(19,media:[TelegramMediaFile(1)]);let p=CopyRecoveryProbe();p.messageContexts[m.id]=PendingMessageContext()
   p.single(m,RpcError(errorDescription:error),postbox:Postbox([m],grouped:nil))
   check(p.sends.isEmpty && p.failures==[[m.id]],"ambiguous or rights errors cannot start duplicate upload")
  }
  for forwarded in [true,false] {
   let m=message(20,media:[TelegramMediaFile(1)],copy:!forwarded,forward:forwarded)
   let ordinary=message(21,media:[TelegramMediaFile(1)],copy:false)
   let p=CopyRecoveryProbe();for v in [m,ordinary]{p.messageContexts[v.id]=PendingMessageContext()}
   _ = p.group([(m,0),(ordinary,0)],"MEDIA_INVALID").start()
   check(p.sends.isEmpty,"mixed or native album stays on native failure path")
  }
  for media:Media in [TelegramMediaGame(4),TelegramMediaTodo(5)] {
   let m=message(22,media:[media],card:"Original card https://t.me/example/1")
   let p=CopyRecoveryProbe();p.messageContexts[m.id]=PendingMessageContext();let db=Postbox([m],grouped:nil)
   p.single(m,RpcError(errorDescription:"MEDIA_INVALID"),postbox:db)
   check(p.sends.isEmpty && db.requested==1,"fallback waits for its database commit")
   db.commit()
   guard let saved=db.writes[m.id] else {check(false,"fallback missing committed record");return}
   check(saved.id==m.id && saved.globallyUniqueId==m.globallyUniqueId && saved.threadId==m.threadId,"fallback preserves pending identity and thread")
   check(saved.attributes.compactMap{$0 as? OutgoingMessageInfoAttribute}.first?.uniqueId==22000,"fallback preserves wire random_id")
   check(saved.text=="Original card https://t.me/example/1" && saved.media.isEmpty,"rejected object becomes its prepared original card")
   check(saved.attributes.compactMap{$0 as? OutgoingContentInfoMessageAttribute}.first?.nagramiXCopyFallbackText==nil,"fallback cannot repeat from the replacement text")
   check(saved.attributes.compactMap{$0 as? TextEntitiesMessageAttribute}.first?.entities.count==1,"fallback card keeps its clickable URL")
   check(p.sends==[[m.id]],"fallback resumes the same native pending record once")
  }
  print("copy manager recovery checks: \(checks)")
 }
}
'''
    extra=extra.replace('// FALLBACK',fallback).replace('// SINGLE',single).replace('// GROUP',group)
    helpers='\n'.join(block(info,marker) for marker in ('func nagramiXCopyShouldReupload(', 'func nagramiXCopyServerFallbackText('))
    return signal_runtime(source)+'\n'+boundary+'\n'+helpers+'\n'+extra

def export_fixture(source):
    tests=(ROOT/'scripts/tests/NagramiXContentCopyTests.swift').read_text()
    models=tests.split('@main struct ContentCopyTests')[0]
    models=models.replace('struct NagramiXTabSettings { var showForwardWithoutAuthor = true; var showBroadcastMessages = true; static var current = Self() }','')
    ui=(ROOT/'scripts/tests/NagramiXContentCopyUIBoundary.swift').read_text()
    ui=ui.replace('struct DownloadData { let path: String; let isComplete: Bool }','''struct DownloadData {
 let path:String;let isComplete:Bool;var exportBytes:Data?=nil
 func export(to destinationPath:String)->Bool {
  do { let bytes=try exportBytes ?? Data(contentsOf:URL(fileURLWithPath:path));try bytes.write(to:URL(fileURLWithPath:destinationPath));return true }
  catch {return false}
 }
}''')
    path='submodules/TelegramUI/Sources/Chat/NagramiXProtectedCopyPreparation.swift'
    text=(source/path).read_text()
    helpers=text[text.index('private final class NagramiXProtectedExportLease'):text.index('extension ChatControllerImpl {')]
    assert helpers.count('guard data.export(to: tempFile.path) else {') == 1
    resources=(source/'submodules/TelegramCore/Sources/TelegramEngine/Resources/TelegramEngineResources.swift').read_text()
    assert 'public func export(to destinationPath: String) -> Bool' in resources
    assert 'return self.mediaResourceData.export(to: destinationPath)' in resources
    fetch=(source/'submodules/SaveToCameraRoll/Sources/SaveToCameraRoll.swift').read_text()
    assert 'case data(EngineMediaResource.ResourceData)' in fetch
    source_root=source
    strings=(source_root/'submodules/NagramiXCore/Sources/NagramiXPresentationStrings.swift').read_text()
    assert 'var nagramiXArchiveSaveFailed: String' in strings
    body=tests[tests.index('        let saveSource = root.appendingPathComponent("document.bin")'):tests.index('        print("PASS:')]
    body+='''
        let storage=root.appendingPathComponent("encrypted-cache.bin")
        try Data([201,202,203,204]).write(to:storage)
        let plaintext=Data([21,22,23,24,25])
        let plaintextContext=AccountContext()
        let plaintextExport=nagramiXSaveCopiedMediaToFiles(context:plaintextContext,fileReference:FileMediaReference(media:document),present:{c,_ in plaintextContext.presented.append(c)})
        plaintextContext.emit(.data(DownloadData(path:storage.path,isComplete:true,exportBytes:plaintext)))
        plaintextContext.finish();Queue.flush()
        let plaintextPicker=plaintextContext.presented.compactMap{$0 as? TestFilePicker}.first!
        let actualPlaintext=try Data(contentsOf:plaintextPicker.url)
        check(actualPlaintext==plaintext,"export uses the resource plaintext export API, not raw cache bytes")
        plaintextPicker.complete([]);plaintextExport.dispose()
'''
    body=body.replace('        var document = TelegramMediaFile(resource: CloudResource("document"), mimeType: "application/pdf"); document.fileName = "../../Report.pdf"',
    '''        var document = TelegramMediaFile(resource: CloudResource("document"), mimeType: "application/pdf"); document.fileName = "../../Report.pdf"
            check(nagramiXProtectedExportFileName(document)=="Report.pdf", "export filename removes path components")''')
    code=models+'\n'+ui+'\n'+helpers+'''\n@main struct FileExportProbe {
     static func main() throws {
      var checks=0
      func check(_ value: @autoclosure ()->Bool,_ message:String) { if !value() { print(message); exit(91) }; checks += 1 }
      let root=URL(fileURLWithPath:NSTemporaryDirectory()).appendingPathComponent(UUID().uuidString)
      try FileManager.default.createDirectory(at:root,withIntermediateDirectories:true)
      defer { try? FileManager.default.removeItem(at:root) }
      let source=root.appendingPathComponent("original.bin")
      let payload=Data([1,2,3,4,0,254,255])
      try payload.write(to:source)
    '''+body+'''\n print("restored file export checks: \\(checks)")
     }
    }\n'''
    return code


def read_fixture(source):
    CORE='submodules/TelegramCore/Sources/'
    tests=ROOT/'scripts/tests'
    def standalone(path):
     return '\n'.join(line for line in path.read_text().splitlines() if not line.startswith(('import ','internal import ')) or line=='import Foundation')
    members=(source/(CORE+'State/NonMemberChannelReadState.swift')).read_text()
    parts=[(tests/'NagramiXReadModeActionTests.swift').read_text().split('@main struct ReadModeActionTests')[0],
     (tests/'NagramiXBulkReadTests.swift').read_text().replace('@main struct BulkReadTests','struct BulkReadTests'),
     block(members,'func peerKeepsReadState('),
     next(line for line in members.splitlines() if line.startswith('let nonMemberChannelReadState:'))]
    parts += [standalone(source/('submodules/NagramiXMediaSettings/Sources/NagramiX'+name+'Settings.swift')) for name in ('ReadMode','Privacy','Ghost','Story')]
    parts += [standalone(source/(CORE+name+'.swift')) for name in ('NagramiXGhostReadActions','NagramiXReadModeActions')]
    sync=(source/(CORE+'State/SynchronizePeerReadState.swift')).read_text()
    sender=block(sync,'            guard let readState = allowed else')
    manual=(tests/'NagramiXBulkManualMarkPush.swift').read_text().replace('// PRODUCTION_GUARD',sender)
    manual=manual.replace('Signal<Api.InputPeer, PeerReadStateValidationError>','Signal<Api.InputPeer?, PeerReadStateValidationError>')
    manual=manual.replace('.single(apiInputPeer(postbox.storage.getPeer(peerId)!)!)','.single(postbox.storage.getPeer(peerId).flatMap(apiInputPeer))')
    snapshot=block(sync,'    let currentReadState = postbox.transaction')
    replay=(source/(CORE+'State/Sync/StateReplay+ReadStates.swift')).read_text()
    hooks=[]
    for line in replay.splitlines():
     if 'nagramiXLocalUnreadMark(transaction:' in line:
      expression=line[line.index('nagramiXLocalUnreadMark('):]
      # Only the actual call (the native setter after it is outside this bounded IO).
      depth=0
      for i,c in enumerate(expression):
       depth += (c=='(')-(c==')')
       if depth==0 and c==')': expression=expression[:i+1];break
      hooks.append(expression)
    assert len(hooks)==3
    extras='''
    private func snapshotProbe(postbox:TestPostbox,peerId:PeerId)->Signal<(MessageId.Namespace,PeerReadState,PeerReadState?)?,NoError> {
    '''+snapshot+'''
     return currentReadState
    }
    private func restoredHookProbe() {
     let account=BulkReadReconciliationTests.chat();let transaction=account.postbox.storage;let peerId=BulkReadReconciliationTests.id
     BulkReadReconciliationTests.state(account,3,9,count:6)
     nagramiXBulkReadMessages(account:account,onServer:false).start()
     snapshotProbe(postbox:account.postbox,peerId:peerId).start(next: { value in
      guard let (_,original,allowed)=value,case let .idBased(originalId,_,_,_,_)=original,
        case let .idBased(allowedId,_,_,_,_)?=allowed else { fatalError("lost private snapshot") }
      precondition(originalId==9 && allowedId==3,"native push must use the previous server boundary")
     })
     // A server unread reset cannot undo an explicitly captured local command.
     BulkReadReconciliationTests.state(account,9,9,marked:true)
     account.network.offline=true
     _ = BulkReadReconciliationTests.result(nagramiXBulkReadMessages(account:account,onServer:true))
     let markedUnread=true; let value=true; let threadId:Int64?=nil
     precondition(!('''+hooks[0]+'''),"reset lost the local unread decision")
     precondition(!('''+hooks[2]+'''),"peer update lost the local unread decision")
     precondition(!('''+hooks[1]+'''),"thread update lost the local unread decision")
     // The actual manual-mark branch must handle a missing 13.5 input peer.
     let original=transaction.bulkStates[peerId]![Namespaces.Message.Cloud]!
     transaction.peers.removeValue(forKey:peerId)
     manualPush(postbox:account.postbox,network:account.network,peerId:peerId,namespace:Namespaces.Message.Cloud,original:original,allowed:nil).start()
     precondition(account.network.requests.isEmpty,"missing peer must not send a request")
    }
    '''
    body=(tests/'NagramiXBulkReadReconciliationTests.swift').read_text().replace('testManualMarkPush()','testManualMarkPush()\n            restoredHookProbe()')
    code='\n'.join(parts+['let repaired=true',manual,extras,body])
    code=code.replace('precondition(originalId==9 && allowedId==3,','check(originalId==9 && allowedId==3,').replace('precondition(!(nagramiXLocalUnreadMark','check(!(nagramiXLocalUnreadMark')
    code += '\nfunc check(_ value:Bool,_ message:String) { if !value { print(message); exit(91) } }\n'
    return code


def save_files_types_fixture(source, previous_chat):
    core=source/'submodules/TelegramCore/Sources'
    alias=next(line for line in (core/'TelegramEngine/Utils/EnginePostboxCoding.swift').read_text().splitlines() if line.startswith('public typealias EngineRawMessage ='))
    assert alias=='public typealias EngineRawMessage = Message'
    engine=(core/'TelegramEngine/Messages/Message.swift').read_text()
    constructor=block(engine,'    public init(_ impl: Message)')
    conversion=block(engine,'    public func _asMessage() -> Message')
    producer=(core/'TelegramEngine/Messages/NagramiXLocalMessageData.swift').read_text()
    signature=re.search(r'func nagramiXTranscriptionMessages\(_ ids: \[EngineMessage.Id\]\) -> Signal<\[EngineRawMessage\], NoError>',producer).group()
    reference=(core/'SyncCore/SyncCore_MediaReference.swift').read_text()
    header=block(reference,'    public init(_ message: Message)').split('{',1)[0].strip()
    case=next(line.strip() for line in reference.splitlines() if line.strip()=='case message(message: MessageReference, media: T)')
    file_alias=next(line for line in reference.splitlines() if line.startswith('public typealias FileMediaReference ='))
    callback=argument_expression((source/'submodules/TelegramUI/Sources/ChatController.swift').read_text(),'saveMediaToFiles')
    old=argument_expression(previous_chat,'saveMediaToFiles')
    expression=re.search(r'fileReference: (.+),',callback).group(1)
    old_expression=re.search(r'fileReference: (.+),',old).group(1)
    assert old_expression==expression.replace('MessageReference(message)','MessageReference(message._asMessage())')
    boundary='''public struct MessageId { public let id: Int; public init(_ id: Int) { self.id=id } }
    public struct Message { public let id: MessageId; public init(_ id: Int) { self.id=MessageId(id) } }
    public protocol Media {}
    public struct TelegramMediaFile: Media { public init() {} }
    public enum NoError: Error {}
    public struct Signal<V,E:Error> { public let value:V; public init(_ value:V) { self.value=value } }
    '''+alias+'''
    public struct EngineMessage { public typealias Id = MessageId; private let impl: Message
    '''+constructor+'\n'+conversion+'''
    }
    public struct MessageReference { public let id:MessageId
    '''+header+''' { self.id=message.id }
    }
    public enum MediaReference<T:Media> { '''+case+''' }
    '''+file_alias+'\npublic '+signature+''' { Signal(ids.map { Message($0.id) }) }
    '''
    probe='''import CoreBoundary
    let messages = nagramiXTranscriptionMessages([EngineMessage.Id(17)]).value
    precondition(messages.count==1)
    let message=messages[0]; let file=TelegramMediaFile()
    let fileReference: FileMediaReference = '''+expression+'''
    if case let .message(reference, _) = fileReference { precondition(reference.id.id==17) }
    precondition(EngineMessage(message)._asMessage().id.id==17)
    print("raw producer / MessageReference / wrapper type boundary passed")
    '''
    return boundary, probe, expression, old_expression, {'actual_alias':alias,'producer_signature':signature,'reference_initializer':header,'consumer_expression':expression}


MEDIA=('NagramiXMediaSettings','NagramiXAdvertisingSettings','NagramiXPrivacySettings','NagramiXReadModeSettings',
       'NagramiXGhostSettings','NagramiXStorySettings','NagramiXCallSettings','NagramiXDownloadSettings','NagramiXProxyPreferences')
TAB='submodules/NagramiXCore/Sources/NagramiXTabSettings.swift'


def preferences_fixture(source):
    code='\n'.join((source/'submodules/NagramiXMediaSettings/Sources'/(name+'.swift')).read_text() for name in MEDIA)
    tab=(source/TAB).read_text()
    code+='\n'+tab.replace('import NagramiXMediaSettings\n','')
    properties=re.findall(r'^    public var (\w+): Bool\s*$',block(tab,'public struct NagramiXTabSettings:'),re.M)
    keys=set(re.findall(r'"(nagramix\.[^"\n]+)"',code))
    body='''
func snapshot(_ value: Any) -> [String:String] {
 var output: [String:String]=[:]
 for child in Mirror(reflecting:value).children { if let label=child.label { output[label]=String(describing:child.value) } }
 return output
}
func require(_ condition:Bool,_ message:String) { if !condition { print(message);exit(91) } }
@main struct PreferenceParity {
 static func main() throws {
  let keys=KEYS
  for key in keys { UserDefaults.standard.removeObject(forKey:key) }
  defer { for key in keys { UserDefaults.standard.removeObject(forKey:key) } }
  let fresh=snapshot(NagramiXTabSettings.current)
  var checks=0
'''.replace('KEYS',json.dumps(sorted(keys)))
    for name in properties:
        changes='wanted.'+name+'.toggle()'
        normalize = ''
        if name in ['saveTemporaryMessages','replayViewOnce']:
            changes='wanted.saveTemporaryMessages = !before.'+name+'; wanted.replayViewOnce = !before.'+name
        if 'glassMessages' in properties and name in ('glassMessages', 'translucentMessages'):
            other = 'translucentMessages' if name == 'glassMessages' else 'glassMessages'
            normalize = f'if wanted.{name} {{ wanted.{other} = false }}'
        body+='''
  do {
   let before=NagramiXTabSettings.current
   var wanted=before
   CHANGES
   NagramiXTabSettings.update { $0=wanted }
   NORMALIZE
   let actual=NagramiXTabSettings.current
   require(snapshot(actual)==snapshot(wanted),"whole preference update/alias isolation FIELD")
   NagramiXTabSettings.update { $0=before }
   require(snapshot(NagramiXTabSettings.current)==snapshot(before),"whole preference restore FIELD")
   checks += 2
  }
'''.replace('CHANGES',changes).replace('NORMALIZE',normalize).replace('FIELD',name)
    body+='''
  print("actual preference whole snapshots: \\(checks) checks")
  let json=try JSONSerialization.data(withJSONObject:["fresh":fresh,"fields":FIELDS,"checks":checks],options:[.sortedKeys])
  print(String(data:json,encoding:.utf8)!)
 }
}
'''.replace('FIELDS',json.dumps(properties))
    enabled = (
        'wideTabBar', 'hideContacts', 'hideCalls', 'hideNews', 'wideChannelPosts',
        'videoPiPSwipe', 'backgroundVideoPlayback', 'unreadChatsFirst', 'doubleTapEdit',
        'hideGreetingSticker', 'anonymousStickers', 'hideBlockedMessages', 'antiCaps',
        'autoMuteNewChannels', 'chatActionsOnHold', 'showForwardWithoutAuthor',
        'showBroadcastMessages', 'showSelectByAuthor', 'selfieCountdown', 'useRearCameraForVideoMessages',
        'hideStories', 'disableStoryCameraSwipe', 'confirmStoryViewing', 'enableStoryRepost',
        'proxyAutoSwitchEnabled', 'showProxyButton', 'hideProxySponsorChannel', 'showProfileIds',
        'showRegistrationDate', 'showMutualContactIcon', 'confirmOutgoingCalls', 'skipCallRating',
        'previewMessages', 'longScreenshot',
    )
    disabled = (
        'compactChatList', 'showChannelBottomPanel', 'hideReactions', 'voiceAutoplay',
        'showExactLastSeen', 'anonymousStoryViewing', 'avoidProxyWithVPN', 'forceTcpCalls',
        'showDeletedMessages', 'saveTemporaryMessages', 'replayViewOnce', 'messageEditHistory',
    )
    expected = dict.fromkeys(enabled, True) | dict.fromkeys(disabled, False)
    if 'screenRecording' in properties:
        expected['screenRecording'] = True
    if 'showScreenshot' in properties:
        expected['showScreenshot'] = True
    for key in ('squareAvatars', 'glassMessages', 'browser'):
        if key in properties:
            expected[key] = False
    if 'translucentMessages' in properties:
        expected['translucentMessages'] = True
    before_drafts = before_message_drafts(source, TAB, tab.encode())
    if before_drafts != tab.encode():
        expected['messageDrafts'] = True
    if hashlib.sha256(before_drafts).hexdigest() == profile_background_plan()['outputs'][TAB]:
        expected['profileBackgroundEffect'] = True
    assert set(expected)==set(properties)
    defaults='\n'.join('  require(NagramiXTabSettings.current.'+key+'=='+str(value).lower()+',\"fresh default '+key+'\")' for key,value in expected.items())
    body=body.replace('  var checks=0',defaults+'\n  var checks=0')
    return code+'\n'+body


def pip_eligibility_fixture(source):
    settings=preferences_fixture(source).split('func snapshot(',1)[0]
    text=(source/'submodules/GalleryUI/Sources/Items/UniversalVideoGalleryItem.swift').read_text()
    policy='\n'.join(block(text,marker) for marker in ('private func nagramiXUsesEmbeddedPictureInPicture(', 'private func nagramiXCanOfferPictureInPicture('))
    models='''
final class AVPictureInPictureController {static var supported=true;static func isPictureInPictureSupported()->Bool{supported}}
class NativeVideoContent {}
class HLSVideoContent {}
class WebEmbedVideoContent {}
class SystemVideoContent {}
class PlatformVideoContent {}
struct PiPMessage {var paidContent:Int?;var adAttribute:Int?}
enum PiPContentInfo {case message(PiPMessage,Int?);case webpage}
struct UniversalVideoGalleryItem {let content:AnyObject;var isSecret=false;var peerIsCopyProtected=false;var contentInfo:PiPContentInfo?}
'''
    tests=r'''
@main struct PiPPolicyTests {
 static func main() {
  var checks=0
  func check(_ condition:Bool,_ message:String){if !condition{print(message);exit(91)};checks+=1}
  for enabled in [false,true] {
   NagramiXTabSettings.update{$0.videoPiPSwipe=enabled}
   for supported in [false,true] {
    AVPictureInPictureController.supported=supported
    for content:AnyObject in [NativeVideoContent(),HLSVideoContent(),WebEmbedVideoContent(),SystemVideoContent(),PlatformVideoContent()] {
     var item=UniversalVideoGalleryItem(content:content,peerIsCopyProtected:true,contentInfo:.message(.init(),nil))
     check(nagramiXCanOfferPictureInPicture(item)==(enabled && supported),"PiP source eligibility including protected ordinary video")
     item.isSecret=true
     check(!nagramiXCanOfferPictureInPicture(item),"secret PiP remains unavailable")
     item.isSecret=false;item.contentInfo = .message(.init(paidContent:1),nil)
     check(!nagramiXCanOfferPictureInPicture(item),"paid PiP remains unavailable")
     item.contentInfo = .message(.init(adAttribute:1),nil)
     check(!nagramiXCanOfferPictureInPicture(item),"advertisement PiP remains unavailable")
    }
    check(!nagramiXCanOfferPictureInPicture(nil),"missing source has no PiP")
   }
  }
  print("PiP policy checks: \(checks)")
 }
}
'''
    return settings+'\n'+models+'\n'+policy+'\n'+tests




def media_cache_fixture(source):
    from media_cache_plaintext_boundary import verify_api
    verify_api(source)
    code=copy_payload_fixture(source).replace(PAID_PAYLOAD_TESTS,'')
    store=(source/'submodules/TelegramCore/Sources/Utils/NagramiXArchivedMediaStore.swift').read_text()
    model=block(store,'struct NagramiXArchivedResourceFile')
    methods=block(store,'    private func copyComplete(').replace('private func','func',1)
    file_path=block(store,'    private func filePath(').replace('private func','func',1)
    boundary=r'''
struct MediaResourceData {
 let path:String;let size:Int64;var complete=true;var offset:Int64=0
 func export(to destinationPath:String)->Bool {MediaBoxContent.export(path:path,to:destinationPath)}
}
final class CacheArchiveProbe {
 let directory:String;var files=Atomic<[String:NagramiXArchivedResourceFile]>(value:[:]);var rejectPersist=false
 init(_ path:String){directory=path}
 func persist(_ value:[String:NagramiXArchivedResourceFile]) throws {
  if rejectPersist {throw NSError(domain:"probe",code:1)}
  try JSONEncoder().encode(value).write(to:URL(fileURLWithPath:directory+"/index.json"))
 }
 func removePlaybackCache(_ files:[NagramiXArchivedResourceFile]) {}
 // REAL_METHODS
}
'''
    boundary=boundary.replace('// REAL_METHODS',methods+'\n'+file_path)
    return code+'\n'+model+'\n'+boundary+MEDIA_CACHE_TESTS

MEDIA_CACHE_TESTS=r'''
@main struct CacheMediaTests {
 static func main() throws {
  var checks=0
  func check(_ value:Bool,_ label:String){if !value{print(label);exit(91)};checks+=1}
  let root=URL(fileURLWithPath:NSTemporaryDirectory()).appendingPathComponent(UUID().uuidString)
  try FileManager.default.createDirectory(at:root,withIntermediateDirectories:true)
  defer {try? FileManager.default.removeItem(at:root)}
  let cache=root.appendingPathComponent("encrypted-cache")
  let bytes=Data([0,1,2,3,4,255])
  try Data(repeating:199,count:48).write(to:cache)
  MediaBoxContent.plaintext[cache.path]=bytes
  let box=MediaBox();box.paths["encrypted"]=cache.path
  let file=TelegramMediaFile(resource:CloudResource("encrypted"))
  var message=Message();message.media=[file]
  check(message.nagramiXHasLocalViewOnceRecording(mediaBox:box),"local recording checks plaintext content size")
  var owner:NagramiXArchivedMediaCopy?=NagramiXArchivedMediaCopy(mediaBox:box)
  guard let copied=owner!.prepare(file) as? TelegramMediaFile,
        let local=copied.resource as? LocalFileReferenceMediaResource else {check(false,"cache copy prepared");return}
  let staged=local.localFilePath
  check(local.size==Int64(bytes.count),"cached upload records plaintext size")
  check(try Data(contentsOf:URL(fileURLWithPath:staged))==bytes,"cached upload exports plaintext bytes")
  owner=nil
  check(!FileManager.default.fileExists(atPath:staged),"uncommitted plaintext upload rolls back")
  MediaBoxContent.failures.insert(cache.path)
  check(NagramiXArchivedMediaCopy(mediaBox:box).prepare(file)==nil,"cache read failure cannot create upload")
  check(!message.nagramiXHasLocalViewOnceRecording(mediaBox:box),"unreadable encrypted recording is unavailable")
  MediaBoxContent.failures.remove(cache.path)
  let archive=CacheArchiveProbe(root.appendingPathComponent("archive").path)
  do {try archive.copyComplete(data:MediaResourceData(path:cache.path,size:Int64(bytes.count)),id:"saved")}
  catch {check(false,"archive captures plaintext bytes");return}
  let saved=archive.files.with{$0["saved"]!},savedPath=archive.filePath(saved)!
  check(try Data(contentsOf:URL(fileURLWithPath:savedPath))==bytes,"archive captures plaintext bytes")
  check(saved.size==Int64(bytes.count),"archive stores plaintext size")
  let count=try FileManager.default.contentsOfDirectory(atPath:archive.directory).count
  for value in [MediaResourceData(path:cache.path,size:99),MediaResourceData(path:cache.path,size:6,complete:false),MediaResourceData(path:cache.path,size:6,offset:1)] {
   do {try archive.copyComplete(data:value,id:"saved");check(false,"invalid archive data accepted")}
   catch {check(archive.files.with{$0["saved"]!.fileName}==saved.fileName,"invalid archive capture preserves previous index")}
   check(try FileManager.default.contentsOfDirectory(atPath:archive.directory).count==count,"invalid archive capture cleans partial export")
  }
  archive.rejectPersist=true
  do {try archive.copyComplete(data:MediaResourceData(path:cache.path,size:6),id:"saved");check(false,"failed index commit accepted")}
  catch {check(archive.files.with{$0["saved"]!.fileName}==saved.fileName,"failed index commit preserves previous archive")}
  check(try FileManager.default.contentsOfDirectory(atPath:archive.directory).count==count,"failed index commit removes new export")
  check(try Data(contentsOf:URL(fileURLWithPath:savedPath))==bytes,"failed replacement preserves old plaintext payload")
  print("plaintext cache/archive/upload checks: \(checks)")
 }
}
'''
