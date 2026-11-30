final class ReplayQueue { var jobs:[()->Void]=[];func async(_ f:@escaping()->Void){jobs.append(f)};func drain(){let old=jobs;jobs=[];old.forEach{$0()}} }
enum Queue {static let queue=ReplayQueue();static func mainQueue()->ReplayQueue{queue}}
enum EndPolicy {case loop}
final class PlaybackSignal {func set(_ value:Bool){}}
final class ReplayNode {
    var playbackCompleted:(()->Void)?
    func playOnceWithSound(playAndRecord:Bool,actionAtEnd:EndPolicy){}
}
final class ReplayItem {var notifications=0;func playbackCompleted(){notifications+=1}}
final class ReplayGallery {
    var videoNode:ReplayNode?=ReplayNode(),isLivePhoto=false,isLivePhotoPlaybackActive=false,isCentral:Bool?=true,isPlaying=false,nagramiXPlaybackFinished=false
    let isPlayingPromise=PlaybackSignal()
    // PRODUCTION_COUNTER
    var finishes=0
    func nagramiXFinishPlayback(_ node:ReplayNode){if !nagramiXPlaybackFinished{finishes+=1;nagramiXPlaybackFinished=true}}
    func setLivePhotoVideoVisible(_ visible:Bool,animated:Bool){}
    func newPlayback(){_ = nagramiXPlaybackCommandId.modify{$0 &+ 1};nagramiXPlaybackFinished=false}
    func install(_ item:ReplayItem,animated:Bool=false){
        let videoNode=self.videoNode!,isAnimated=animated
        // PRODUCTION_CALLBACK
    }
}
@main struct GalleryCallbackTests {
    static func main(){
        let gallery=ReplayGallery(),item=ReplayItem();gallery.install(item)
        gallery.videoNode!.playbackCompleted?();gallery.newPlayback();Queue.queue.drain()
        if gallery.finishes != 0 {FileHandle.standardError.write(Data("old gallery end cannot close the next playback\n".utf8));exit(91)}
        gallery.videoNode!.playbackCompleted?();Queue.queue.drain();precondition(gallery.finishes==1)
        gallery.newPlayback();let old=gallery.videoNode!
        old.playbackCompleted?();gallery.videoNode=ReplayNode();Queue.queue.drain();precondition(gallery.finishes==1)
        gallery.install(item,animated:true);gallery.videoNode!.playbackCompleted?();Queue.queue.drain();precondition(gallery.finishes==1)
        print("Gallery completion belongs to its playback generation and node; animation previews remain separate")
    }
}
