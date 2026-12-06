"""Actual V2 snow and Apple language UI bodies, with bounded UIKit/OS adapters."""
from validate_quick_format import block
from other_runtime_fixes import ROOT, HEADER, COMPONENT, PREFS


def snow_fixture(source):
    from snowfall_holidays_runtime import fixture
    code = fixture(source).replace('@main struct HolidaySnowTests', 'struct HolidaySnowTests')
    header = (source / HEADER).read_text()
    component = (source / COMPONENT).read_text()
    field = next(s.strip() for s in header.splitlines() if 'private let nagramiXSnowView =' in s)
    bind = block(header, '    private func nagramiXBindSnow(').replace('private ', '', 1)
    creation = next(s.strip() for s in component.splitlines() if 'headerHost.setSnowVisible(self.isShown)' in s)
    code += '''
final class SnowHeader: UIView {
 let contentView=UIView(frame:.zero)
 let edgeEffectBackgroundView = UIView(frame:.zero)
 struct Content {var view:UIView?}
 var headerContent = Content(view:UIView(frame:.zero))
 override init(frame:CGRect) {super.init(frame:frame);contentView.frame=bounds;addSubview(contentView);contentView.addSubview(edgeEffectBackgroundView)}
 required init?(coder:NSCoder){super.init(coder:coder)}
}
enum ChatListNavigationBar {typealias View=SnowHeader}
final class HeaderProbe {
 FIELD
 var headerView:SnowHeader?
 var currentAllowsAvatarsExpansion=false
 SET_VISIBLE
 EXCLUSIONS
 DEINIT
 BIND
 func attach(_ headerView:SnowHeader) {self.headerView=headerView; self.nagramiXBindSnow(to:headerView) }
 var snow:NagramiXSnowView {nagramiXSnowView}
}
final class SnowPage {var changes:[Bool]=[];func setIsShown(_ shown:Bool){changes.append(shown)}}
enum SnowTransition {case immediate}
final class ComponentProbe {
 var isShown=false;var hasAppeared=false;var page:SnowPage?=SnowPage();var inlinePage:SnowPage?=SnowPage()
 var headerHost:HeaderProbe?;var pageUpdates=0
 func updatePages(transition:SnowTransition){pageUpdates+=1}
 SHOWN
 func attach(_ headerHost:HeaderProbe){self.headerHost=headerHost; CREATION }
}
@main struct OtherSnowTests {
 static func main() {
 HolidaySnowTests.main()
 clock=date(2026,12,6);clockZone=TimeZone(identifier:"UTC")!
 deviceLowPower=false;UIAccessibility.isReduceMotionEnabled=false
 let defaults=UserDefaults.standard,key="nagramix.atmosphere.snowfall",old=UserDefaults.standard.object(forKey:"nagramix.atmosphere.snowfall")
 defaults.removeObject(forKey:key);defer {defaults.set(old,forKey:key)}
 var checks=0
 func check(_ value:Bool,_ why:String){if !value {print("FAIL "+why);exit(91)};checks+=1}
 let header=SnowHeader(frame:CGRect(x:0,y:0,width:390,height:120));header.window=UIWindow();header.contentView.window=header.window
 var host:HeaderProbe?=HeaderProbe();host!.attach(header)
 let snow=host!.snow,emitter=snow.layer.children.first as! CAEmitterLayer
 check(snow.superview === header.contentView,"V2 header binds the actual emitter")
 check(header.contentView.children.count==2 && header.contentView.children[1] === snow,"snow is above the native edge background")
 check(!snow.isUserInteractionEnabled && snow.accessibilityElementsHidden,"snow never intercepts touches or VoiceOver")
 let component=ComponentProbe();component.setIsShown(true);component.attach(host!)
 check(emitter.birthRate==0,"ordinary master OFF remains stopped")
 NagramiXSnowSettings.update{$0.enabled=true;$0.density=100}
 check(emitter.birthRate==1,"delayed V2 host inherits shown screen")
 NagramiXSnowSettings.update{$0.inChats=false;$0.density=25}
 check(emitter.birthRate==1,"header is independent of in-messages checkbox")
 check(abs(emitter.emitterCells!.reduce(Float(0)){$0+$1.birthRate}-4.5)<0.001,"live header density reaches emitter")
 for _ in 0..<4 {host!.attach(header)}
 check(header.contentView.children.count==2,"layout reuses one snowfall view")
 header.frame=CGRect(x:0,y:0,width:700,height:170);header.contentView.frame=header.bounds;host!.attach(header)
 check(snow.frame==header.contentView.bounds,"header bounds update after rotation")
 component.setIsShown(false)
 check(emitter.birthRate==0 && emitter.emitterCells==nil,"hidden V2 screen stops and clears particles")
 component.setIsShown(true)
 check(emitter.birthRate==1,"returning V2 screen resumes snow")
 for expanded in [false,true] {
 host!.currentAllowsAvatarsExpansion=expanded
 let excluded=host!.nagramiXBakeExclusions()
 check(excluded.contains{$0 === snow.layer},"MotionBake never records live emitter")
 check(excluded.contains{$0 === header.headerContent.view!.layer} == !expanded,"native title bake rule is preserved")
 }
 deviceLowPower=true;NotificationCenter.default.post(name:.NSProcessInfoPowerStateDidChange,object:nil)
 check(emitter.birthRate==0,"V2 respects low power")
 deviceLowPower=false;UIAccessibility.isReduceMotionEnabled=true;NotificationCenter.default.post(name:UIAccessibility.reduceMotionStatusDidChangeNotification,object:nil)
 check(emitter.birthRate==0,"V2 respects reduce motion")
 UIAccessibility.isReduceMotionEnabled=false;NotificationCenter.default.post(name:UIAccessibility.reduceMotionStatusDidChangeNotification,object:nil)
 NotificationCenter.default.post(name:UIApplication.willResignActiveNotification,object:nil)
 check(emitter.birthRate==0,"V2 pauses when app is inactive")
 NotificationCenter.default.post(name:UIApplication.didBecomeActiveNotification,object:nil)
 check(emitter.birthRate==1,"V2 resumes when app is active")
 NagramiXSnowSettings.update{$0.enabled=false}
 check(emitter.birthRate==0,"V2 live switch OFF clears snow")
 NagramiXSnowSettings.update{$0.enabled=true}
 component.headerHost=nil;let weakHost=NagramiXFixtureWeakProbe(host);host=nil
 check(weakHost.value==nil && snow.superview==nil && emitter.birthRate==0,"released host detaches and stops snow")
 NotificationCenter.default.post(name:UIApplication.didBecomeActiveNotification,object:nil)
 check(emitter.birthRate==0,"detached snow cannot resume")
 print("V2 snowfall checks: \\(checks)")
 }
}
'''
    for token, value in {'FIELD': field.replace('private ', '', 1),
                         'SET_VISIBLE': block(header, '    func setSnowVisible('),
                         'EXCLUSIONS': block(header, '    private func nagramiXBakeExclusions(').replace('private ', '', 1),
                         'DEINIT': block(header, '    deinit {'), 'BIND': bind,
                         'SHOWN': block(component, '        func setIsShown('), 'CREATION': creation}.items():
        code = code.replace(token, value)
    return code


def apple_fixture(source):
    text = (source / PREFS).read_text()
    sections = block(text, '    private func makeSections()')
    start = sections.index('        case .settings:')
    end = sections.index('        case .whisper:')
    code = (source / 'submodules/NagramiXTranscription/Sources/Settings.swift').read_text()
    code += (ROOT / 'scripts/tests/NagramiXAppleLanguageBoundary.swift').read_text()
    code += '\nfinal class AppleProbe {\n' + APPLE_PROPERTIES
    code += '\nfunc makeSections()->[(String?,[Row])]{\nlet value=NagramiXTranscriptionSettings.configuration(accountId:self.context.account.id.int64)\nswitch self.page {\n' + sections[start:end] + '\n default:return []\n}}\n'
    for marker in ['    private func appleHas(', '    private func loadAppleLocales()', '    private func selectApple(']:
        code += '\n' + block(text, marker).replace('private ', '', 1)
    code=code.replace('if #available(iOS 26.0, *)', 'if managedAssetsAvailable')
    code += '\n}\n' + (ROOT / 'scripts/tests/NagramiXAppleLanguageChecks.swift').read_text()
    return code


APPLE_PROPERTIES = '''
let context=AccountContext()
let presentationData=PresentationData()
var page:Page = .settings
var isPremium=false
var appleSupported:[Locale]=[];var appleInstalled=Set<String>();var appleHasManagedDownloads=false
var appleLoading:String?;var refreshes=0;var alerts:[String]=[]
let navigationController:NavigationController?=NavigationController()
func refresh(){refreshes+=1}
func alert(_ text:String){alerts.append(text)}
func label(_ code:String)->String {code}
func localModelDownloadStatus(installed:Bool,progress:Int?,size:Int64)->String? {nil}
'''
