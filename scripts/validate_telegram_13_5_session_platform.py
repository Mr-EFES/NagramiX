#!/usr/bin/env python3
"""Check iOS session metadata, transport consumers and the native Devices formatter."""
import argparse,hashlib,json,re,subprocess,sys,tempfile
from pathlib import Path
from validate_quick_format import block
from validate_local_copy_delivery import run

ROOT=Path(__file__).resolve().parents[1]
PATH='submodules/MtProtoKit/Sources/MTApiEnvironment.m'
NEW='''#if TARGET_OS_IPHONE
        _appVersion = [NSString stringWithFormat:@"iOS %@", versionString];
#else
        _appVersion = versionString;
#endif'''
OLD='        _appVersion = versionString;'


def validate(source,swiftc):
    plan=json.loads((ROOT/'ios/upstream_13_5/session-ios-platform.json').read_text())
    assert plan['upstream_pin']=='4334a025cfdfcbf10ed5d98d5f07914797e7c19f'
    assert set(plan['inputs'])==set(plan['outputs'])=={PATH}
    patch=(ROOT/'ios/upstream_13_5/session-ios-platform.patch').read_bytes()
    assert hashlib.sha256(patch).hexdigest()==plan['patch_sha256']
    text=(source/PATH).read_text();assert hashlib.sha256(text.encode()).hexdigest()==plan['outputs'][PATH]
    assert text.count(NEW)==1
    assert hashlib.sha256(text.replace(NEW,OLD,1).encode()).hexdigest()==plan['inputs'][PATH], 'Change outside iOS appVersion branch'
    assert 'objectForKey:@"CFBundleShortVersionString"' in text and 'objectForKey:@"CFBundleVersion"' in text
    assert text.count('result.appVersion = self.appVersion;')==5
    assert '&appVersion=%@' in text and '_appVersion, _systemLangCode' in text
    native=(source/'submodules/MtProtoKit/Sources/MTRequestMessageService.m').read_text()
    assert '[buffer appendTLString:_apiEnvironment.appVersion];' in native
    rust=(source/'submodules/MTProtoRustEngine/Sources/MTProtoRustEngine/RustNetworkSession.swift').read_text()
    assert 'environment.app_version = arena.string(apiEnvironment.appVersion)' in rust
    assert 'environment.device_model = arena.string(apiEnvironment.deviceModel)' in rust
    # This layer is disjoint from #244's controlled files and all later feature-stage paths.
    coverage=json.loads((ROOT/'ios/upstream_13_5/reference-244-source-coverage.json').read_text())
    assert PATH not in {row['reference_path'] for row in coverage['controlled_paths']}
    ui=(source/'submodules/SettingsUI/Sources/Privacy and Security/Recent Sessions/ItemListRecentSessionItem.swift').read_text()
    start=ui.index('            var appVersion = item.session.appVersion');end=ui.index('\n            var deviceString',start)
    formatter=ui[start:end]+'\n'+next(line for line in ui.splitlines() if 'let appString = ' in line)+'\nreturn appString'
    trim=block((source/'submodules/Emoji/Sources/EmojiUtils.swift').read_text(),'    func trimmingTrailingSpaces()')
    raw_format=re.search(r'initWithFormat:@"([^"\n]+)", \[\[\[NSBundle mainBundle\]',text).group(1)
    prefix_format=re.search(r'stringWithFormat:@"([^"\n]+)", versionString',NEW).group(1)
    with tempfile.TemporaryDirectory(prefix='session-ios-platform-') as name:
        work=Path(name);objc=work/'Version.m'
        objc.write_text('''__attribute__((objc_root_class)) @interface NSString
+ (instancetype)stringWithFormat:(NSString *)format, ... __attribute__((format(__NSString__, 1, 2)));
@end
NSString *sessionVersion(NSString *versionString) { NSString *_appVersion;
'''+NEW+'\nreturn _appVersion; }\n')
        clang=Path(swiftc).with_name('clang');syntax=[];active={}
        # Mach-O uses Apple's runtime. On Linux, ARC needs a modern ELF runtime.
        runtime_flags=['-fobjc-runtime=gnustep-2.0'] if sys.platform.startswith('linux') else []
        for ios in [0,1]:
            # Apple Clang can predefine this macro for the host target.
            platform_flags=['-UTARGET_OS_IPHONE',f'-DTARGET_OS_IPHONE={ios}']
            args=[clang,'-x','objective-c',*runtime_flags,'-fobjc-arc','-Werror','-fsyntax-only',*platform_flags,objc]
            run(args);syntax.append({'TARGET_OS_IPHONE':ios,'objc_branch_syntax':'passed'})
            active[ios]=run([clang,'-x','objective-c','-Werror','-E','-P',*platform_flags,objc]).stdout
        assert '@"iOS %@"' in active[1] and '@"iOS %@"' not in active[0]
        code='''import Foundation
extension String {\n'''+trim+'''\n}
struct Session { let appName:String;let appVersion:String }
struct Item { let session:Session }
func displayed(_ name:String,_ value:String)->String {let item=Item(session:Session(appName:name,appVersion:value))
'''+formatter+'''\n}
@main struct SessionFormatProbe {
static func main() throws {
var cases:[[String:String]]=[]
for (version,build) in [("1.2","267"),("1.2.1","268"),("2.0","1000")] {
let raw=String(format:RAW,version,build,"")
let ios=String(format:PREFIX,raw)
precondition(displayed("NagramiX",ios)=="NagramiX iOS "+version)
precondition(displayed("NagramiX",raw)=="NagramiX "+version)
precondition(ios.contains("("+build+")"))
cases.append(["version":version,"wire":ios,"devices":displayed("NagramiX",ios)])
}
precondition(displayed("Telegram iOS","13.5 (32100) APPSTORE")=="Telegram iOS 13.5")
print(String(data:try JSONSerialization.data(withJSONObject:cases,options:[.sortedKeys]),encoding:.utf8)!)
}
}
'''.replace('RAW',json.dumps(raw_format)).replace('PREFIX',json.dumps(prefix_format))
        file=work/'Session.swift';file.write_text(code);binary=work/'Session'
        run([swiftc,'-swift-version','5','-warnings-as-errors','-parse-as-library','-module-cache-path',work/'cache',file,'-o',binary])
        display=json.loads(run([binary]).stdout)
    result=dict(native_tree=plan['native_tree'],objc_syntax=syntax,display_cases=display,unchanged_outside_platform_assignment=True,environment_copy_variants=5,transport_consumers=['MtProtoKit initConnection','MTProtoRustEngine makeEnvironment'],real_device_model_and_system_preserved=True,raw_network_arguments_version_preserved=True,new_visible_catalog_keys=0,sdk='compile_pending',device='device_pending',boundary='Clang checks the actual appVersion branch against a bounded NSString declaration for both platform macros; Swift Foundation executes the exact native Devices formatter and Emoji trimming body. Apple Foundation/UIKit, server receipt and physical device require the next separately authorized build.')
    print('iOS session platform '+json.dumps(result,ensure_ascii=False),flush=True);return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',required=True,type=Path);p.add_argument('--swiftc',required=True,type=Path);p.add_argument('--report',type=Path);a=p.parse_args();result=validate(a.source,a.swiftc)
    if a.report:a.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
