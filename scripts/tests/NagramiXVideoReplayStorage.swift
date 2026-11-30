import Foundation
struct MessageId {var id:Int}
struct Message {var id=MessageId(id:1)}
enum ContentInfo {case message(Message,Int)}
final class StoredItem {
    var contentInfo:ContentInfo? = .message(Message(),0)
    var value:Double?
    func storeMediaPlaybackState(_ id:MessageId,_ timestamp:Double?,_ rate:Double){value=timestamp}
}
struct StorageStatus {var duration:Double,timestamp:Double,baseRate=1.0}
final class StorageBoundary {
    var item:StoredItem?=StoredItem(),isLivePhoto=false,nagramiXPlaybackFinished=false
    // PRODUCTION_STORAGE
}
@main struct StorageTests {
    static func main(){
        let stored=StorageBoundary()
        for pair in [(6.0,5.0),(30.0,29.0),(300.0,299.0)] {
            stored.maybeStorePlaybackStatus(status:StorageStatus(duration:pair.0,timestamp:pair.1))
            precondition(stored.item!.value==pair.1)
            stored.nagramiXPlaybackFinished=true
            stored.maybeStorePlaybackStatus(status:StorageStatus(duration:pair.0,timestamp:pair.1))
            precondition(stored.item!.value==0)
            stored.nagramiXPlaybackFinished=false
        }
        stored.maybeStorePlaybackStatus(status:StorageStatus(duration:30,timestamp:30));precondition(stored.item!.value==0)
        stored.maybeStorePlaybackStatus(status:StorageStatus(duration:0,timestamp:0));precondition(stored.item!.value==nil)
        stored.isLivePhoto=true;stored.maybeStorePlaybackStatus(status:StorageStatus(duration:30,timestamp:12));precondition(stored.item!.value==nil)
        print("Playback position storage preserves unfinished tails and resets completed short/long videos")
    }
}
