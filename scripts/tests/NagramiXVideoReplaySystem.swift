import Foundation
final class Observation:NSObject {let handler:(Notification)->Void;let object:AnyObject?;init(_ object:AnyObject?,_ handler:@escaping(Notification)->Void){self.object=object;self.handler=handler}}
final class NotificationCenter {
    static let `default`=NotificationCenter()
    var observations:[Observation]=[]
    func addObserver(forName:Notification.Name,object:AnyObject?,queue:OperationQueue?,using:@escaping(Notification)->Void)->NSObjectProtocol {
        let token=Observation(object,using);observations.append(token);return token
    }
    func removeObserver(_ observer:Any){observations.removeAll{$0 === observer as AnyObject}}
    func post(name:Notification.Name,object:AnyObject){
        let callbacks=observations.filter{$0.object === object}.map{$0.handler}
        callbacks.forEach{$0(Notification(name:name,object:object))}
    }
}
struct CMTime { var seconds: Double; init(seconds:Double,preferredTimescale:Int32) {self.seconds=seconds}; static let zero=CMTime(seconds:0,preferredTimescale:1000) }
struct MediaPlayerStatus {init(generationTimestamp:Double,duration:Double,dimensions:CGSize,timestamp:Double,baseRate:Double,seekId:Int,status:MediaPlayerPlaybackStatus,soundEnabled:Bool) {}}
enum MediaPlayerPlaybackStatus { case paused, buffering(initial:Bool,whilePlaying:Bool,progress:Float,display:Bool) }
final class Status {func set(_ status:MediaPlayerStatus) {}}
final class Scheduler {var jobs:[()->Void]=[];func isCurrent()->Bool {true};func async(_ f:@escaping()->Void){jobs.append(f)};func drain(){var count=0;while !jobs.isEmpty{count+=1;precondition(count<50);jobs.removeFirst()()}}}
enum Queue {static let queue=Scheduler();static func mainQueue()->Scheduler{queue}}
struct Signal {static func complete()->Signal{Signal()}}
final class Preroll {func cancel(){}}
final class Disposable {func set(_ value:Int){}}
final class Manager {
    enum Session {case play(mixWithOthers:Bool)}
    var activations:[()->Void]=[]
    func push(audioSessionType:Session,activate:@escaping(Int)->Void,deactivate:@escaping(Int)->Signal)->Int {activations.append({activate(0)});return activations.count}
    func acquire(){activations.last?();Queue.queue.drain()}
}
final class Item:NSObject {
    var duration=CMTime(seconds:30,preferredTimescale:1000), position=0.0
    func seek(to:CMTime,completionHandler:((Bool)->Void)?) {position=to.seconds;completionHandler?(true)}
}
final class Player {
    let currentItem:Item
    var plays=0, rate=0.0, seeks:[(CMTime,(Bool)->Void)]=[]
    init(_ item:Item){currentItem=item}
    func currentTime()->CMTime{CMTime(seconds:currentItem.position,preferredTimescale:1000)}
    func play(){plays+=1;rate=1}
    func pause(){rate=0}
    func seek(to:CMTime,completionHandler:@escaping(Bool)->Void){seeks.append((to,completionHandler))}
    func finishSeek(){let (time,completion)=seeks.removeFirst();currentItem.position=time.seconds;completion(true);Queue.queue.drain()}
}
final class Listeners {var callbacks:[()->Void]=[];func copyItems()->[()->Void]{callbacks}}
extension Notification.Name {static let AVPlayerItemDidPlayToEndTime=Notification.Name("video-replay-ended")}
final class SystemBoundary {
    let playerItem=Item(),player:Player
    let nagramiXGalleryPreroll=Preroll(),audioSessionManager=Manager(),audioSessionDisposable=Disposable(),_status=Status()
    let playbackCompletedListeners=Listeners()
    var didPlayToEndTimeObserver:NSObjectProtocol?,nagramiXReachedEnd=false,nagramiXPlaybackCommandId:UInt64=0
    var initializedStatus=true,approximateDuration=30.0,seekId=0,hasAudioSession=false
    init(){player=Player(playerItem)
        // PRODUCTION_OBSERVER
    }
    deinit{if let didPlayToEndTimeObserver{NotificationCenter.default.removeObserver(didPlayToEndTimeObserver)}}
    // PRODUCTION_METHODS
}
@main struct SystemReplayTests {
    static func main(){
        let node=SystemBoundary();var ended=0;node.playbackCompletedListeners.callbacks=[{ended+=1}]
        let previousEnd=NotificationCenter.default.observations.last!.handler
        node.playerItem.position=30
        NotificationCenter.default.post(name:.AVPlayerItemDidPlayToEndTime,object:node.playerItem)
        NotificationCenter.default.post(name:.AVPlayerItemDidPlayToEndTime,object:node.playerItem)
        precondition(ended==1)
        node.play()
        if node.player.seeks.count != 1 {FileHandle.standardError.write(Data("AVPlayer must rewind a completed item before Play\n".utf8));exit(91)}
        node.pause();node.player.finishSeek()
        precondition(node.player.plays==0)
        node.play();node.player.finishSeek();node.audioSessionManager.acquire()
        precondition(node.player.currentTime().seconds==0 && node.player.plays==1)
        previousEnd(Notification(name:.AVPlayerItemDidPlayToEndTime,object:node.playerItem))
        precondition(ended==1 && node.player.rate==1)
        node.pause();node.seek(29.75);node.play()
        precondition(node.player.currentTime().seconds==29.75 && node.player.plays==2)
        node.playerItem.position=30;NotificationCenter.default.post(name:.AVPlayerItemDidPlayToEndTime,object:node.playerItem)
        precondition(ended==2)
        node.play();node.player.finishSeek()
        precondition(node.player.currentTime().seconds==0 && node.player.plays==3)
        let cancelled=SystemBoundary();cancelled.play();cancelled.pause();cancelled.audioSessionManager.acquire()
        precondition(cancelled.player.plays==0)
        print("AVPlayer replay waits for rewind, preserves partial pause and rejects late seek/audio/end callbacks")
    }
}
