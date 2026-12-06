import Foundation
#if canImport(Glibc)
import Glibc
#else
import Darwin
#endif
var checks = 0
func check(_ value: Bool, _ label: String) {
    guard value else { fputs("FAIL deleted media: \(label)\n", stderr); exit(91) }
    checks += 1
}
protocol Attribute {}
struct NagramiXArchivedMessageAttribute: Attribute {}
struct MessageId: Equatable { let peerId:Int; let id:Int }
struct Tags:OptionSet {
    let rawValue:Int
    static let voiceOrInstantVideo=Self(rawValue:1),music=Self(rawValue:2)
}
struct Message { let id:MessageId; let attributes:[Attribute]; let tags:Tags }
enum ChatLocation { case peer(id:Int),customChatContents }
struct ChatLocationContextHolder {}
final class Atomic<T> { var value:T;init(value:T){self.value=value} }
enum GalleryControllerItemSource {
    case standaloneMessage(Message,Int?)
    case peerMessagesAtId(messageId:MessageId,chatLocation:ChatLocation,customTag:Int?,chatLocationContextHolder:Atomic<ChatLocationContextHolder?>)
}
enum PeerMessagesPlaylistLocation {
    case recentActions(Message),messages(chatLocation:ChatLocation,tagMask:Tags,at:MessageId),singleMessage(MessageId)
}
enum MediaManagerPlayerType { case voice,music,file }
enum SharedMediaPlayerControlAction { case playback(Playback),seek(Double);enum Playback {case play} }
struct File { let isVoice:Bool,isInstantVideo:Bool,isMusic:Bool }
struct Params {
    enum Mode {case `default`,timecode(Double)}
    let message:Message;let standalone:Bool
    var mode:Mode = .default
    var playlistLocation:PeerMessagesPlaylistLocation? = nil
    var chatLocation:ChatLocation? = nil
}
func standaloneForChat(_ message:Message,_ chatLocation:ChatLocation)->Bool {
    // STANDALONE
    return standalone
}
func gallery(_ message:Message,_ standalone:Bool)->GalleryControllerItemSource {
    let source:GalleryControllerItemSource?=nil,mediaSubject:Int?=nil
    let openChatLocation=ChatLocation.peer(id:message.id.peerId),chatFilterTag:Int?=nil
    let openChatLocationContextHolder=Atomic<ChatLocationContextHolder?>(value:nil)
    return // GALLERY_SOURCE
}
func audio(_ file:File,_ params:Params)->(PeerMessagesPlaylistLocation,MediaManagerPlayerType,SharedMediaPlayerControlAction) {
    // AUDIO_LOCATION
    return (location,playerType,control)
}
@main struct Tests {
    static func main() {
        for archived in [false,true] {
            let attributes:[Attribute]=archived ? [NagramiXArchivedMessageAttribute()] : []
            for kind in 0..<4 {
                let voice=kind==2,round=kind==3
                let message=Message(id:MessageId(peerId:7,id:10+kind),attributes:attributes,tags:(voice || round) ? .voiceOrInstantVideo : [])
                let standalone=standaloneForChat(message,.peer(id:7))
                check(standalone==archived,"archived snapshot is independent of deleted Postbox source")
                if archived {
                    if case let .standaloneMessage(snapshot,_)=gallery(message,standalone) { check(snapshot.id==message.id && snapshot.attributes.count==1,"photo/video gallery receives the actual retained snapshot") }
                    else { check(false,"archived photo cannot query missing original") }
                } else {
                    if case .peerMessagesAtId=gallery(message,standalone) { checks += 1 } else { check(false,"ordinary gallery remains native") }
                }
                if voice || round {
                    let (location,type,_)=audio(File(isVoice:voice,isInstantVideo:round,isMusic:false),Params(message:message,standalone:standalone))
                    if case .voice=type { checks += 1 } else { check(false,"voice and round keep voice player") }
                    if archived {
                        if case let .recentActions(snapshot)=location { check(snapshot.id==message.id,"retained playlist starts directly from snapshot") }
                        else { check(false,"retained audio must not refetch deleted original") }
                    } else {
                        if case .messages=location { checks += 1 } else { check(false,"live playlist remains native") }
                    }
                }
            }
        }
        let message=Message(id:MessageId(peerId:7,id:9),attributes:[],tags:[])
        check(standaloneForChat(message,.customChatContents),"native custom chat standalone behavior retained")
        print("deleted media snapshot routing checks: \(checks)")
    }
}
