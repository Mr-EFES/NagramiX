var checks=0
func activationCheck(_ condition:Bool,_ reason:String){guard condition else {fputs("FAIL proxy activation: \(reason)\n",stderr);exit(91)};checks += 1}
final class ActivationOwner {
 // OWNER_PROPERTY
 struct Bindings {let isMainApp:Bool}
 init(_ context:Context,mainApp:Bool=true){
  let applicationBindings=Bindings(isMainApp:mainApp),accountManager=context.sharedContext.accountManager
  // OWNER_INIT
 }
 func removeStaleCallUnlockVideoNotifications() {}
 func dispose(){self.nagramiXProxyIconActivationDisposable?.dispose()}
 deinit {
  // OWNER_DISPOSE
 }
}
@main struct ActivationTests {
 static func main(){
  proxyDefaults.removePersistentDomain(forName:proxySuite)
  activationCheck(NagramiXTabSettings.current.showProxyButton,"fresh default ON")
  let context=Context(),screen=Screen(),header=HeaderProbe(context,screen)
  let owner=ActivationOwner(context)
  var latest:(Bool,Bool)?
  let ui=proxySignal(context).start(next:{latest=$0})
  func visible(_ network:AccountNetworkState = .online)->Bool{
   guard let value=latest else {activationCheck(false,"header signal missing");return false}
   _ = header.render(network,value);return header.proxyButton != nil
  }
  activationCheck(visible(),"fresh ON with no proxy remains visible")
  let initialChanges=context.sharedContext.accountManager.changeCount
  NagramiXTabSettings.update{$0.showProxyButton=false}
  activationCheck(!visible() && !NagramiXTabSettings.current.showProxyButton,"manual OFF hides without connection")
  activationCheck(context.sharedContext.accountManager.changeCount==initialChanges,"checkbox does not write proxy settings")
  let before=NagramiXTabSettings.current
  context.sharedContext.accountManager.change(ProxySettings(servers:[1],enabled:true))
  var wanted=before;wanted.showProxyButton=true
  activationCheck(NagramiXTabSettings.current==wanted && visible(),"new proxy activation checks switch and shows icon")
  activationCheck(latest?.1==true,"proxy remains enabled after automatic icon update")
  NagramiXTabSettings.update{$0.showProxyButton=false}
  activationCheck(!visible() && latest?.1==true,"manual hiding does not disconnect active proxy")
  for state:AccountNetworkState in [.waitingForNetwork,.connecting(nil),.connecting(.init(hasConnectionIssues:true)),.updating,.online]{
   activationCheck(!visible(state),"network reconnect/status cannot undo manual hiding")
  }
  for server in [2,3,4]{
   context.sharedContext.accountManager.change(ProxySettings(servers:[server],enabled:true))
   activationCheck(!visible() && !NagramiXTabSettings.current.showProxyButton,"enabled server changes do not recheck switch")
  }
  let rebuilt=HeaderProbe(context,screen)
  let recreated=proxySignal(context).start(next:{value in _ = rebuilt.render(.online,value)})
  activationCheck(rebuilt.proxyButton==nil,"rebuilding header preserves manual hidden icon")
  recreated.dispose()
  context.sharedContext.accountManager.change(ProxySettings(servers:[4],enabled:false))
  activationCheck(!visible() && !NagramiXTabSettings.current.showProxyButton,"proxy OFF preserves hidden preference")
  context.sharedContext.accountManager.change(ProxySettings(servers:[4],enabled:true))
  activationCheck(visible() && NagramiXTabSettings.current.showProxyButton,"next OFF to ON shows icon again")
  context.sharedContext.accountManager.change(ProxySettings(servers:[4],enabled:false))
  activationCheck(visible() && NagramiXTabSettings.current.showProxyButton,"disabling proxy keeps checkbox and icon ON")
  NagramiXTabSettings.update{$0.showProxyButton=false}
  let offSnapshot=context.sharedContext.accountManager.current.entries[1]?.get(ProxySettings.self)
  NagramiXTabSettings.update{$0.showProxyButton=true}
  activationCheck(context.sharedContext.accountManager.current.entries[1]?.get(ProxySettings.self)?.enabled==offSnapshot?.enabled,"manual checkbox ON does not connect")
  ui.dispose();owner.dispose()
  activationCheck(context.sharedContext.accountManager.listeners.isEmpty,"application observer disposal stops subscription")
  NagramiXTabSettings.update{$0.showProxyButton=false}
  context.sharedContext.accountManager.change(ProxySettings(servers:[5],enabled:true))
  let restarted=ActivationOwner(context)
  activationCheck(!NagramiXTabSettings.current.showProxyButton,"initial active snapshot preserves saved manual hide")
  context.sharedContext.accountManager.change(ProxySettings(servers:[5],enabled:false))
  context.sharedContext.accountManager.change(ProxySettings(servers:[5],enabled:true))
  activationCheck(NagramiXTabSettings.current.showProxyButton,"activation after restart still restores icon")
  restarted.dispose()
  let extensionContext=Context();let notMain=ActivationOwner(extensionContext,mainApp:false)
  activationCheck(extensionContext.sharedContext.accountManager.listeners.isEmpty,"non-main context does not install UI preference observer")
  notMain.dispose()
  print("proxy icon activation checks: \(checks)")
 }
}
