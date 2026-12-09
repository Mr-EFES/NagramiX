// Real SwiftSignalKit, cancellation and Runtime.load bodies are injected.
// Storage encryption/export is a bounded format model; file IO is Foundation.
#if canImport(Glibc)
import Glibc
#else
import Darwin
#endif
var leaseChecks=0
func expectLease(_ value:Bool,_ label:String){guard value else {fputs("FAIL ASR source: \(label)\n",stderr);exit(91)};leaseChecks += 1}
protocol MessageAttribute {}
struct NagramiXArchivedMessageAttribute:MessageAttribute {}
struct MessageId {let peerId:Int64}
struct Message {let id=MessageId(peerId:7);var attributes:[MessageAttribute]=[];var temporary=false}
typealias EngineRawMessage = Message
func nagramiXTranscriptionUsesFile(_ message:Message)->Bool {
 message.temporary || message.attributes.contains { $0 is NagramiXArchivedMessageAttribute }
}
struct MessageReference {init(_ message:Message){}}
struct ResourceId {let value:String}
class Resource {let id=ResourceId(value:"audio")}
final class LocalFileReferenceMediaResource:Resource {
 let localFilePath:String;let size:Int64?
 init(_ path:String,_ size:Int64?){self.localFilePath=path;self.size=size}
}
struct TelegramMediaFile {let resource:Resource;var isInstantVideo=false}
enum NagramiXTranscriptionFailure:Error {case network,cancelled,unavailableMedia}
enum FetchError:Error {case missing}
enum Reference {case media(media:Media,resource:Resource);enum Media{case message(message:MessageReference,media:TelegramMediaFile)}}
enum UserLocation {case peer(Int64)}
enum UserContentType {case audioVideoMessage}
enum EngineMediaResource {
 struct Id {init(_ id:ResourceId){}}
 struct ResourceData {
  let storagePath:String;let isComplete:Bool;let availableSize:Int64
  var path:String {storagePath}
  func lease(fileName:String)->PlaintextLease? {
   guard let data=try? Data(contentsOf:URL(fileURLWithPath:storagePath)) else{return nil}
   let plain=data.starts(with:[0x45,0x4e,0x43]) ? Data(data.dropFirst(3).map{$0 ^ 0x5a}) : data
   let url=URL(fileURLWithPath:storagePath).deletingLastPathComponent().appendingPathComponent(UUID().uuidString+"-"+fileName)
   do {try plain.write(to:url);return PlaintextLease(url.path)} catch{return nil}
  }
 }
}
final class PlaintextLease {
 static var created=0,released=0
 let path:String;private var done=false
 init(_ path:String){self.path=path;Self.created += 1}
 func release(){if !done {done=true;Self.released += 1;try? FileManager.default.removeItem(atPath:path)}}
 deinit{release()}
}
final class Resources {
 var value:EngineMediaResource.ResourceData;var fetches=0;var delayed=false
 var pending:((EngineMediaResource.ResourceData)->Void)?
 init(_ value:EngineMediaResource.ResourceData){self.value=value}
 func fetch(reference:Reference,userLocation:UserLocation,userContentType:UserContentType)->Signal<Int,FetchError>{fetches += 1;return .complete()}
 func data(id:EngineMediaResource.Id)->Signal<EngineMediaResource.ResourceData,NoError>{
  if delayed {return Signal { subscriber in self.pending={subscriber.putNext($0)};return EmptyDisposable }}
  return .single(value)
 }
}
struct Engine {let resources:Resources}
struct AccountContext {let engine:Engine}
enum Loader {
 // LOAD
}
typealias SourceResult=Result<(path:String,release:()->Void),NagramiXTranscriptionFailure>
@main struct Tests {
 static func main() {
  let dir=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
  try! FileManager.default.createDirectory(at:dir,withIntermediateDirectories:true);defer{try? FileManager.default.removeItem(at:dir)}
  let plain=Data([0x4f,0x67,0x67,0x53,0x01,0x02,0x03]),storage=dir.appendingPathComponent("encrypted-cache")
  let encrypted=Data([0x45,0x4e,0x43])+Data(plain.map{$0 ^ 0x5a});try! encrypted.write(to:storage)
  let resources=Resources(.init(storagePath:storage.path,isComplete:true,availableSize:Int64(plain.count)))
  let context=AccountContext(engine:Engine(resources:resources)),retained=Message(attributes:[NagramiXArchivedMessageAttribute()])
  var delivered:SourceResult?
  Loader.load(context:context,message:retained,file:TelegramMediaFile(resource:Resource()),automatic:false,token:NagramiXTranscriptionCancellation()){delivered=$0}
  guard case let .success(first)=delivered else{expectLease(false,"complete retained source resolves");return}
  expectLease(first.path != storage.path,"decoder never receives encrypted storage path")
  expectLease((try? Data(contentsOf:URL(fileURLWithPath:first.path)))==plain,"decoder receives complete plaintext after load completion")
  expectLease(resources.fetches==0,"retained source never fetches deleted original")
  expectLease(PlaintextLease.created==1 && PlaintextLease.released==0,"load disposal does not release source before decoder copy")
  var secondResult:SourceResult?
  Loader.load(context:context,message:retained,file:TelegramMediaFile(resource:Resource()),automatic:false,token:NagramiXTranscriptionCancellation()){secondResult=$0}
  guard case let .success(second)=secondResult else{expectLease(false,"second retained source resolves");return}
  first.release();expectLease(!FileManager.default.fileExists(atPath:first.path),"decoder completion releases its private plaintext")
  expectLease((try? Data(contentsOf:URL(fileURLWithPath:second.path)))==plain,"releasing one consumer preserves another")
  second.release();expectLease(PlaintextLease.created==PlaintextLease.released,"both leases released exactly once")
  delivered=nil;Loader.load(context:context,message:retained,file:TelegramMediaFile(resource:Resource(),isInstantVideo:true),automatic:false,token:NagramiXTranscriptionCancellation()){delivered=$0}
  guard case let .success(round)=delivered else{expectLease(false,"complete round source resolves");return}
  expectLease(round.path.hasSuffix(".mp4") && (try? Data(contentsOf:URL(fileURLWithPath:round.path)))==plain,"video decoder gets a named plaintext MP4")
  round.release()
  expectLease((try? Data(contentsOf:storage))==encrypted,"source release never modifies archive/cache storage")
  let archive=dir.appendingPathComponent("archive.bin");try! plain.write(to:archive)
  delivered=nil;Loader.load(context:context,message:retained,file:TelegramMediaFile(resource:LocalFileReferenceMediaResource(archive.path,Int64(plain.count))),automatic:false,token:NagramiXTranscriptionCancellation()){delivered=$0}
  guard case let .success(local)=delivered else{expectLease(false,"working direct archive path resolves");return}
  expectLease(local.path==archive.path,"temporary/direct retained path unchanged");local.release()
  expectLease((try? Data(contentsOf:archive))==plain,"direct path cleanup does not delete retained bytes")
  resources.value = .init(storagePath:storage.path,isComplete:false,availableSize:2)
  delivered=nil;Loader.load(context:context,message:retained,file:TelegramMediaFile(resource:Resource()),automatic:false,token:NagramiXTranscriptionCancellation()){delivered=$0}
  if case .failure(.unavailableMedia)=delivered{leaseChecks += 1}else{expectLease(false,"incomplete archive is not handed to decoder")}
  resources.value = .init(storagePath:storage.path,isComplete:true,availableSize:Int64(plain.count));resources.delayed=true
  let token=NagramiXTranscriptionCancellation();var calls=0
  Loader.load(context:context,message:retained,file:TelegramMediaFile(resource:Resource()),automatic:false,token:token){delivered=$0;calls += 1}
  token.cancel();resources.pending?(resources.value)
  expectLease(calls==1,"cancel and late resource callback settle once")
  if case .failure(.cancelled)=delivered{leaseChecks += 1}else{expectLease(false,"cancel does not begin recognition")}
  expectLease(PlaintextLease.created==PlaintextLease.released,"cancel/late callback leaks no plaintext")
  expectLease(resources.fetches==0,"all retained modes avoid original network fetch")
  print("plaintext ASR source lease checks: \(leaseChecks)")
 }
}
