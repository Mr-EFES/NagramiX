@main struct FeaturesCoreTests {
 static func main() {
  var count=0
  func require(_ value:Bool,_ reason:String) { check(value,reason);count += 1 }
  let id=BulkReadReconciliationTests.id, cloud=Namespaces.Message.Cloud
  let epoch=Epoch()
  func prepare(_ incoming:Int32=3,_ known:Int32=9)->Account {
   NagramiXPrivacySettings.update{$0.readMode = .standard;$0[.readOnAction]=false}
   operations.removeAll();drafts.removeAll()
   let a=BulkReadReconciliationTests.chat();BulkReadReconciliationTests.state(a,incoming,known,count:known-incoming);return a
  }
  func read(_ a:Account)->Int32 { if case let .idBased(v,_,_,_,_)?=a.postbox.storage.bulkStates[id]?[cloud] { return v };return -1 }
  func push(_ a:Account,_ peer:PeerId?=nil)->SyncCoreReadStateAnswerBox {
   var box:SyncCoreReadStateAnswerBox?
   syncCorePeerReadPush(postbox:a.postbox,network:a.network,peerId:peer ?? id,addUpdateGroups:{_ in}).start(next:{if case let .pushed(content)=$0 {box=content as? SyncCoreReadStateAnswerBox}})
   return box ?? SyncCoreReadStateAnswerBox(.nothing)
  }
  func privateBulk(_ a:Account) {
   NagramiXPrivacySettings.update{$0.readMode = .local}
   _=BulkReadReconciliationTests.result(nagramiXBulkReadMessages(account:a,onServer:false))
  }
  func commit(_ a:Account,_ mark:UInt64,_ content:SyncCoreReadStateAnswerBox.Content,_ thread:Int64?=nil,_ committedPush:Bool=true)->(SyncCoreReadStateCommitResult,SyncCoreReadStateStored?) {
   coreCommit(transaction:a.postbox.storage,slot:SyncCoreReadStateSlot(.init(peer:UInt64(bitPattern:id.toInt64()),thread:thread.map{UInt64(bitPattern:$0)})),mark:mark,content:content,committedPush:committedPush,chatListResetEpoch:epoch)
  }
  do {
   let a=prepare();privateBulk(a);operations[id] = .Push(0,false)
   let box=push(a)
   require(a.network.requests.map{$0.1}==[3],"queued peer push sends previous authorized prefix")
   require(read(a)==9,"private local incoming mark survives send")
   require(nagramiXHasPrivateRead(transaction:a.postbox.storage,peerId:id),"wire prefix does not acknowledge private suffix")
   let result=commit(a,9,box.content)
   require(result.1==nil && operations[id]==nil,"stable private queued push settles without looping")
   // A retry reads the current ledger and settings, rather than replaying a raw local mark.
   a.network.reject=true;_ = push(a);a.network.reject=false;_ = push(a)
   require(a.network.requests.map{$0.1}==[3,3,3],"transient retry never widens private boundary")
   BulkReadReconciliationTests.state(a,10,12,count:2);let next=push(a)
   require(a.network.requests.last?.1==3,"new private boundary extends ledger atomically")
   NagramiXPrivacySettings.update{$0.readMode = .standard};_ = push(a)
   require(a.network.requests.last?.1==3,"turning privacy off does not flush previous private reads")
   operations[id] = .Push(0,false)
   require(commit(a,9,box.content).0 == .superseded && operations[id] != nil,"in-flight older result retains newer queued mark")
   require(commit(a,10,next.content).0 == .applied && read(a)==10,"newer private snapshot settles without rollback")
   BulkReadReconciliationTests.state(a,11,12,count:1);_ = push(a)
   require(a.network.requests.last?.1==11,"later ordinary read beyond private watermark remains native")
  }
  do {
   let a=prepare(0);privateBulk(a);_ = push(a)
   require(a.network.requests.isEmpty,"zero authorized prefix never sends readHistory zero")
   NagramiXPrivacySettings.update{$0.readMode = .standard};BulkReadReconciliationTests.state(a,9,9,marked:true);_ = push(a)
   require(a.network.requests==[(-1,1)],"manual unread badge may sync without private incoming id")
  }
  do {
   let a=prepare(9);NagramiXPrivacySettings.update{$0.readMode = .local};_ = push(a)
   require(a.network.requests.isEmpty,"individual private queued read without bulk marker is suppressed")
   NagramiXPrivacySettings.update{$0.readMode = .standard};_ = push(a)
   require(a.network.requests.isEmpty,"individual private watermark survives mode change")
  }
  do {
   let a=prepare();privateBulk(a);operations[id] = .Push(0,true)
   let box=push(a);let first=commit(a,9,box.content)
   require(first.1?.push==false,"thenSync retains native validation step")
   var validationMark:UInt64=0;var content=SyncCoreReadStateAnswerBox.Content.nothing
   syncCorePeerReadValidation(postbox:a.postbox,network:a.network,accountPeerId:a.peerId,peerId:id,resetEpoch:0).start(next:{if case let .state(mark,box)=$0 {validationMark=mark;content=(box as! SyncCoreReadStateAnswerBox).content}})
   require(validationMark==9,"validation compares private snapshot without scheduling a raw push")
   require(drafts==[7],"validation preserves fetched draft path")
   require(commit(a,validationMark,content,nil,false).0 == .applied && operations[id]==nil,"private validation settles once without validation/push loop")
   guard case let .idBased(incoming,outgoing,known,unread,marked)?=a.postbox.storage.bulkStates[id]?[cloud] else {fatalError()}
   require(incoming==9 && outgoing==4 && known==12 && unread==0 && !marked,"server validation preserves private counts and merges outgoing/top")
   require(nagramiXHasPrivateRead(transaction:a.postbox.storage,peerId:id),"server prefix receipt retains private watermark")
   epoch.value=1;operations[id] = .Validate
   require(commit(a,validationMark,content,nil,false).0 == .superseded,"account reset still rejects stale validation")
   epoch.value=0
   let server=PeerReadState.idBased(maxIncomingReadId:9,maxOutgoingReadId:8,maxKnownId:12,count:3,markedUnread:false)
   require(commit(a,9,.server(state:server,resetEpoch:0),nil,false).0 == .applied,"actual server receipt can retire private interval")
   require(!nagramiXHasPrivateRead(transaction:a.postbox.storage,peerId:id),"private ledger retires only at actual server boundary")
  }
  do {
   let a=prepare();privateBulk(a)
   require(BulkReadReconciliationTests.result(nagramiXBulkReadMessages(account:a,onServer:true))==nil,"explicit server read remains permitted")
   require(a.network.requests.last?.1==9 && !nagramiXHasPrivateRead(transaction:a.postbox.storage,peerId:id),"explicit bulk acknowledges exact private boundary")
  }
  do {
   let a=prepare();let peer=PeerId(namespace:Namespaces.Peer.CloudUser,value:29);a.postbox.storage.peers[peer]=Peer(id:peer)
   a.postbox.storage.bulkStates[peer]=[cloud:.idBased(maxIncomingReadId:4,maxOutgoingReadId:0,maxKnownId:7,count:3,markedUnread:false)]
   var updates=0
   syncCorePeerReadPush(postbox:a.postbox,network:a.network,peerId:peer,addUpdateGroups:{updates += $0.count}).start()
   require(a.network.requests==[(29,4)] && updates==1,"ordinary user history preserves native pts update")
   let noMember=BulkReadReconciliationTests.chat(.left);_ = push(noMember)
   require(noMember.network.requests.isEmpty,"nonmember channel is not read")
   let secret=PeerId(namespace:Namespaces.Peer.SecretChat,value:27);a.postbox.storage.peers[secret]=Peer(id:secret)
   let ix=MessageIndex(id:MessageId(peerId:secret,namespace:Namespaces.Message.SecretIncoming,id:2),timestamp:40)
   a.postbox.storage.bulkStates[secret]=[Namespaces.Message.SecretIncoming:.indexBased(maxIncomingReadIndex:ix,maxOutgoingReadIndex:ix,count:0,markedUnread:false)]
   _ = push(a,secret);require(a.network.requests.last?.1==40,"ordinary secret sends native date rather than cloud id")
   NagramiXPrivacySettings.update{$0.readMode = .local};let before=a.network.requests.count;_ = push(a,secret)
   require(a.network.requests.count==before,"private secret date is suppressed")
  }
  for mono in [false,true] {
   let a=prepare();let thread:Int64=mono ? PeerId(namespace:Namespaces.Peer.CloudUser,value:51).toInt64() : 77
   a.postbox.storage.peers[id]=TelegramChannel(id:id,flags:mono ? .isMonoforum:.isForum)
   a.postbox.storage.peers[PeerId(thread)]=Peer(id:PeerId(thread))
   NagramiXPrivacySettings.update{$0.readMode = .local}
   var box=SyncCoreReadStateAnswerBox(.nothing)
   syncCoreThreadReadPush(postbox:a.postbox,network:a.network,peerId:id,threadId:thread,maxId:8).start(next:{if case let .pushed(value)=$0 {box=value as! SyncCoreReadStateAnswerBox}})
   require(a.network.requests.isEmpty && a.network.discussionRequests.isEmpty && a.network.savedRequests.isEmpty,"private thread does not leak through discussion or saved history")
   require(nagramiXHasPrivateRead(transaction:a.postbox.storage,peerId:id,threadId:thread) && !nagramiXHasPrivateRead(transaction:a.postbox.storage,peerId:id),"thread ledger remains scoped and cannot widen to parent")
   NagramiXPrivacySettings.update{$0.readMode = .standard}
   syncCoreThreadReadPush(postbox:a.postbox,network:a.network,peerId:id,threadId:thread,maxId:8).start()
   require(a.network.discussionRequests.isEmpty && a.network.savedRequests.isEmpty,"mode change does not flush private topic")
   syncCoreThreadReadPush(postbox:a.postbox,network:a.network,peerId:id,threadId:thread,maxId:10).start()
   require(mono ? a.network.savedRequests==[(51,10)] : a.network.discussionRequests==[(77,10)],"later ordinary topic read preserves exact native target")
   a.postbox.storage.setPreferencesEntry(key:PreferencesKeys.pendingThreadReads,value:PreferencesEntry(PendingThreadReads(items:[.init(peerId:id.toInt64(),threadId:thread,maxId:9)])))
   require(commit(a,8,box.content,thread).0 == .superseded,"older thread answer cannot settle newer queued topic read")
   require(commit(a,9,box.content,thread).0 == .applied && syncCoreQueuedThreadRead(transaction:a.postbox.storage,peerId:id,threadId:thread)==nil,"covered thread queue settles exactly once")
  }
  print("Features Core production-path checks: \(count)")
 }
}
