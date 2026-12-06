import Foundation
#if canImport(Glibc)
import Glibc
#else
import Darwin
#endif
private let proxySuite="NagramiXProxyHeaderProbe"
private let proxyDefaults=UserDefaults(suiteName:proxySuite)!
// SETTINGS_AND_SIGNALS
struct ProxySettings {var servers:[Int]=[];var enabled=false;static let defaultSettings=Self()}
struct Entry {let value:Any;func get<T>(_ type:T.Type)->T?{value as? T}}
struct SharedData {var entries:[Int:Entry]=[:]}
enum SharedDataKeys {static let proxySettings=1}
final class Manager {
 var current=SharedData();var listeners:[UUID:Subscriber<SharedData,NoError>]=[:]
 func sharedData(keys:[Int])->Signal<SharedData,NoError>{Signal{[weak self] subscriber in
  guard let self else{return EmptyDisposable}
  let id=UUID();self.listeners[id]=subscriber;subscriber.putNext(self.current)
  return ActionDisposable{[weak self] in self?.listeners.removeValue(forKey:id)}
 }}
 func change(_ value:ProxySettings?){current.entries=value.map{[1:Entry(value:$0)]} ?? [:];for s in Array(listeners.values){s.putNext(current)}}
}
final class SharedContext {let accountManager=Manager();var opened=0;func makeProxySettingsController(context:Context)->Int{opened += 1;return 7}}
final class Context {let sharedContext=SharedContext()}
func proxySignal(_ context:Context)->Signal<(Bool,Bool),NoError>{
 // ACTUAL_SIGNAL
 return hasProxy
}
enum AccountNetworkState {struct Proxy {let hasConnectionIssues:Bool};case waitingForNetwork,connecting(Proxy?),updating,online}
enum ChatTitleProxyStatus {case available,connecting,connected}
struct NetworkStatusTitle {
 var text:String,activity:Bool,hasProxy:Bool,connectsViaProxy:Bool,isPasscodeSet:Bool,isManuallyLocked:Bool;var peerStatus:Int?
}
struct Strings {let State_WaitingForNetwork="Waiting",State_Connecting="Connecting",State_Updating="Updating",SocksProxySetup_ProxyStatusConnecting="Connecting proxy",SocksProxySetup_ProxyStatusConnected="Connected proxy",SocksProxySetup_TypeNone="None"}
struct PresentationData {let strings=Strings();let theme=1}
struct ChatListProxyButtonComponent {let theme:Int,status:ChatTitleProxyStatus}
struct AnyComponent {let status:ChatTitleProxyStatus;init(_ component:ChatListProxyButtonComponent){status=component.status}}
enum NavigationBarComponent {
 struct Button {enum Content{case custom(AnyComponent)};let id:String,content:Content;let action:(Int)->Void;let accessibilityValue:String}
}
final class NavigationController {var pushes=0;func pushViewController(_ controller:Int){pushes += 1}}
final class Screen {let nav=NavigationController();var navigationController:AnyObject?{nav}}
final class HeaderProbe {
 let context:Context;weak var screen:Screen?;var proxyButton:NavigationBarComponent.Button?;var lastCheckProxy=false
 init(_ context:Context,_ screen:Screen){self.context=context;self.screen=screen}
 func render(_ networkState:AccountNetworkState,_ proxy:(Bool,Bool),isRoot:Bool=true)->NetworkStatusTitle{
  let presentationData=PresentationData(),defaultTitle="Chats",passcode=(true,false),peerStatus:Int?=nil
  var titleContent:NetworkStatusTitle
  // ACTUAL_RENDER
  self.lastCheckProxy=checkProxy
  return titleContent
 }
}
enum Group {case root,archive}
enum Location {case chatList(Group),forum}
func tooltip(_ location:Location,_ hasProxy:Bool,_ checkProxy:Bool)->Bool{
 // ACTUAL_TOOLTIP_GATE
 return false
}
var checks=0
func check(_ value:Bool,_ reason:String){guard value else {fputs("FAIL proxy button: \(reason)\n",stderr);exit(91)};checks += 1}
@main struct ProxyHeaderTests {
 static func main(){
  if CommandLine.arguments.count>1 {
   switch CommandLine.arguments[1]{
   case "fresh":proxyDefaults.removePersistentDomain(forName:proxySuite);check(NagramiXTabSettings.current.showProxyButton,"fresh default ON without key")
   case "write-off":NagramiXTabSettings.update{$0.showProxyButton=false};check(proxyDefaults.synchronize(),"persist OFF")
   case "read-off":check(proxyDefaults.object(forKey:"nagramix.interface.showProxyButton") != nil && !NagramiXTabSettings.current.showProxyButton,"saved OFF survives cold process")
   case "write-on":NagramiXTabSettings.update{$0.showProxyButton=true};check(proxyDefaults.synchronize(),"persist ON")
   case "read-on":check(NagramiXTabSettings.current.showProxyButton,"saved ON survives cold process")
   default:check(false,"unknown cold scenario")
   }
   print("cold proxy preference check passed");return
  }
  proxyDefaults.removePersistentDomain(forName:proxySuite)
  check(NagramiXTabSettings.current.showProxyButton,"fresh ON before network")
  let context=Context(),screen=Screen(),header=HeaderProbe(context,screen)
  var emissions=0;var latest:(Bool,Bool)?
  let disposable=proxySignal(context).start(next:{value in latest=value;emissions += 1})
  check(latest?.0==true && latest?.1==false,"fresh no proxy configuration still shows button")
  let states:[AccountNetworkState]=[.waitingForNetwork,.connecting(nil),.connecting(.init(hasConnectionIssues:true)),.updating,.online]
  for enabled in [false,true]{for servers in [[],[1,2]]{
   context.sharedContext.accountManager.change(ProxySettings(servers:servers,enabled:enabled))
   for show in [true,false,true]{
    let before=NagramiXTabSettings.current;var wanted=before;wanted.showProxyButton=show
    NagramiXTabSettings.update{$0.showProxyButton=show}
    check(NagramiXTabSettings.current==wanted,"toggle preserves unrelated settings")
    guard let value=latest else {check(false,"missing tuple");return}
    check(value.0==show && value.1==enabled,"checkbox and actual proxy status stay independent")
    check(context.sharedContext.accountManager.current.entries[1]?.get(ProxySettings.self)?.enabled==enabled,"display switch never enables or disables proxy")
    for state in states{
     let title=header.render(state,value)
     check((header.proxyButton != nil)==show,"checkbox controls icon in every network state")
     check(!title.hasProxy,"no duplicate inline title proxy icon")
     if let button=header.proxyButton{
      check(button.id=="proxy","native button identity preserved")
      if case let .custom(content)=button.content{
       let expected:ChatTitleProxyStatus=enabled ? (title.activity ? .connecting:.connected):.available
       check(content.status==expected,"native status reflects real use")
      }
      let expected=enabled ? (title.activity ? "Connecting proxy":"Connected proxy"):"None"
      check(button.accessibilityValue==expected,"native VoiceOver status preserved")
      let opened=context.sharedContext.opened;button.action(0);check(context.sharedContext.opened==opened+1,"native settings navigation remains connected")
     }
     _ = header.render(state,value,isRoot:false);check(header.proxyButton==nil,"archive/non-root header remains native")
    }
   }
  }}
  NagramiXTabSettings.update{$0.showProxyButton=true};let count=emissions
  NotificationCenter.default.post(name:NagramiXTabSettings.changedNotification,object:nil)
  check(emissions==count,"unchanged settings notification is deduplicated")
  NagramiXTabSettings.update{$0.showProxyButton=false}
  check(latest?.0==false && emissions==count+1,"warm OFF updates signal without network event")
  for has in [false,true]{for issue in [false,true]{
   check(tooltip(.chatList(.root),has,issue)==(has && issue),"hidden button cannot leave a shield tooltip")
   check(!tooltip(.chatList(.archive),has,issue),"archive tooltip unchanged")
  }}
  disposable.dispose();let stopped=emissions
  NagramiXTabSettings.update{$0.showProxyButton=true}
  check(emissions==stopped && context.sharedContext.accountManager.listeners.isEmpty,"disposing header subscription stops updates")
  print("proxy V2 signal/render checks: \(checks)")
 }
}
