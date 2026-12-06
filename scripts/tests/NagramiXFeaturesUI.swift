// Actual preference models, Signal operators, gesture predicates, coordinator and call routes.
// UIKit, root-controller presentation and the call transport are bounded adapters.
// INSERT MODEL
enum EnginePeer { typealias Id = Int64 }
struct Metrics { enum Width { case compact, regular };var widthClass:Width = .compact }
struct Environment { let screen:ChatListV2Screen;var metrics=Metrics();func controller()->AnyObject? {screen} }
struct Folders { var first:Int?=0 }
struct SharedFolders { var selectedFolder=0 }
struct Component { let context:AccountContext;var shared=SharedFolders() }
struct Directions:OptionSet { let rawValue:Int;static let right=Directions(rawValue:1) }
struct Recognizer { var currentAllowedDirections=Directions.right }
protocol TelegramRootControllerInterface:AnyObject {
 func openStoryCamera(mode:Mode,customTarget:Int?,resumeLiveStream:Bool,transitionIn:Int?,transitionedIn:()->Void,transitionOut:()->Void)->StoryCameraTransitionInCoordinator?
}
enum Mode { case photo }
final class StoryCameraTransitionInCoordinator {
 var progress:[CGFloat]=[];var ended=false
 func updateTransitionProgress(_ value:CGFloat) {progress.append(value)}
 func completeWithTransitionProgressAndVelocity(_ value:CGFloat,_ velocity:CGFloat) {ended=true}
}
final class Root:TelegramRootControllerInterface {
 var opened=0;var last:StoryCameraTransitionInCoordinator?
 func openStoryCamera(mode:Mode,customTarget:Int?,resumeLiveStream:Bool,transitionIn:Int?,transitionedIn:()->Void,transitionOut:()->Void)->StoryCameraTransitionInCoordinator? {
  opened += 1;let c=StoryCameraTransitionInCoordinator();last=c;return c
 }
}
final class ChatListV2Screen {
 let context:AccountContext;var isStoryPostingAvailable=true
 var storyCameraTransitionInCoordinator:StoryCameraTransitionInCoordinator?
 var hasStoryCameraTransition:Bool { storyCameraTransitionInCoordinator != nil }
 init(_ context:AccountContext) {self.context=context}
 func storyCameraTransitionOut()->()->Void { {} }
 // INSERT CAMERA_CHANGED
 // INSERT CAMERA_ENDED
}
final class GestureHost {
 let screen:ChatListV2Screen;let component:Component;var environment:Environment?
 var order=Folders();var recognizer=Recognizer()
 init(_ screen:ChatListV2Screen) {self.screen=screen;self.component=Component(context:screen.context);self.environment=Environment(screen:screen)}
 func canOpen()->Bool {return
 // INSERT GESTURE
 }
 func cameraDirection()->Bool {return
 // INSERT DIRECTIONS
 }
}
struct TextAlertAction {
 enum Kind {case defaultAction,genericAction};let type:Kind;let title:String;let action:()->Void
}
func textAlertController(context:AccountContext,title:String,text:String,actions:[TextAlertAction])->[TextAlertAction] {actions}
struct Strings {let nagramiXCallConfirmationTitle="call";let nagramiXCallConfirmationText="confirm";let Common_Cancel="cancel";let nagramiXCallAction="call"}
struct Presentation {let strings=Strings()}
struct CurrentPresentation {func with<T>(_ f:(Presentation)->T)->T {f(Presentation())}}
final class Window {
 enum Level {case root};var viewController:AnyObject?;var alerts:[[TextAlertAction]]=[]
 func present(_ alert:[TextAlertAction],on:Level) {alerts.append(alert)}
}
final class CallManager {
 var hasActiveCall=false;var calls:[(Int64,Bool)]=[]
 func requestCall(context:AccountContext,peerId:Int64,isVideo:Bool,endCurrentIfAny:Bool)->Int {calls.append((peerId,isVideo));return 1}
}
final class AppLockContextImpl {
 let locked=ValuePromise<Bool>(true,ignoreRepeated:true)
 var isCurrentlyLocked:Signal<Bool,NoError> {locked.get()}
}
final class SharedContext {
 let lock=AppLockContextImpl();var appLockContext:AnyObject?;let currentPresentationData=CurrentPresentation()
 var mainWindow:Window?=Window();var callManager:CallManager?=CallManager()
 init() {appLockContext=lock}
}
final class AccountContext {
 let sharedContext=SharedContext()
 // INSERT REQUEST_CALL
}
final class Application {
 let context:AccountContext;let scheduledCallPeerDisposable=MetaDisposable()
 init(_ context:AccountContext) {self.context=context}
 deinit {scheduledCallPeerDisposable.dispose()}
 // INSERT START_CALL
}
private var checks=0
private func check(_ value:Bool,_ reason:String) {if !value {print(reason);exit(91)};checks+=1}
@main struct FeaturesUITests {
 static func main() {
  let ctx=AccountContext(), root=Root();ctx.sharedContext.mainWindow?.viewController=root
  let screen=ChatListV2Screen(ctx), host=GestureHost(screen)
  // Fresh defaults, then the actual saved OFF -> ON -> OFF getter on a live screen.
  check(NagramiXTabSettings.current.disableStoryCameraSwipe,"fresh swipe camera remains disabled")
  for enabled in [false,true,false] {
   NagramiXTabSettings.update{$0.disableStoryCameraSwipe = !enabled}
   check(host.canOpen()==enabled,"V2 gesture uses live swipe checkbox")
   check(host.cameraDirection()==enabled,"V2 recognizer direction uses live swipe checkbox")
   let old=root.opened;screen.storyCameraPanGestureChanged(transitionFraction:0.1)
   check((root.opened>old)==enabled,"direct gesture entry cannot bypass disabled checkbox")
   if enabled {
    let coordinator=root.last!
    NagramiXTabSettings.update{$0.disableStoryCameraSwipe=true}
    check(host.canOpen(),"in-flight camera transition can finish after checkbox toggles")
    screen.storyCameraPanGestureChanged(transitionFraction:0.3)
    screen.storyCameraPanGestureEnded(transitionFraction:0.3,velocity:0)
    check(coordinator.progress==[0.1,0.3] && coordinator.ended && !screen.hasStoryCameraTransition,"active transition updates and settles once")
   }
  }
  for mask in 0..<32 {
   let b=(0..<5).map{mask & (1 << $0) != 0}
   check(chatListV2PagerOpensStoryCamera(isCompact:b[0],firstFolderSelected:b[1],allowsRightward:b[2],storyPostingAvailable:b[3],hasActiveCall:b[4]) == (b[0] && b[1] && b[2] && b[3] && !b[4]),"native camera availability conditions are preserved")
  }
  // Explicit camera buttons do not consult the swipe-only setting.
  let old=root.opened;_ = root.openStoryCamera(mode:.photo,customTarget:nil,resumeLiveStream:false,transitionIn:nil,transitionedIn:{},transitionOut:{})
  check(root.opened==old+1,"camera button remains available when swipe is disabled")
  let app=Application(ctx),window=ctx.sharedContext.mainWindow!,manager=ctx.sharedContext.callManager!
  NagramiXTabSettings.update{$0.confirmOutgoingCalls=true}
  app.startCall(peerId:51,isVideo:true)
  check(window.alerts.isEmpty && manager.calls.isEmpty,"locked system call waits for unlock")
  ctx.sharedContext.lock.locked.set(false)
  check(window.alerts.count==1 && manager.calls.isEmpty,"system call waits for confirmation after unlock")
  window.alerts[0][0].action()
  check(manager.calls.isEmpty,"cancel does not start system call")
  app.startCall(peerId:52,isVideo:false)
  window.alerts[1][1].action()
  check(manager.calls.count==1 && manager.calls[0].0==52 && !manager.calls[0].1,"confirmed voice intent retains peer and media kind")
  check(window.alerts.count==2,"confirmation accept skips only the second prompt")
  ctx.sharedContext.lock.locked.set(true);ctx.sharedContext.lock.locked.set(false)
  check(manager.calls.count==1 && window.alerts.count==2,"one unlock delivery cannot duplicate a call")
  NagramiXTabSettings.update{$0.confirmOutgoingCalls=false}
  app.startCall(peerId:53,isVideo:true)
  check(manager.calls.count==2 && manager.calls[1].0==53 && manager.calls[1].1 && window.alerts.count==2,"OFF routes native system video call immediately")
  ctx.sharedContext.lock.locked.set(true)
  var disposed:Application?=Application(ctx);disposed?.startCall(peerId:54,isVideo:true);disposed=nil
  ctx.sharedContext.lock.locked.set(false)
  check(manager.calls.count==2,"disposed application cancels pending unlock subscription")
  print("Features UI production-path checks: \(checks)")
 }
}
