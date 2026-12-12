#!/usr/bin/env python3
"""Validate Other audit fixes on real V2 snow and Apple language UI bodies."""
import argparse,json,tempfile
from pathlib import Path
from other_runtime_fixes import ROOT,HEADER,COMPONENT,PREFS,source_contract,previous_sources
from other_runtime_checks import snow_fixture,apple_fixture
from message_drafts import previous_bytes as before_message_drafts
from validate_quick_format import block
from validate_telegram_13_5_interface_settings import probe
from voice_transcription_followup import previous_bytes as before_speech


def validate(source,swiftc,report=None):
    plan=source_contract(source);before=previous_sources(source)
    header=(source/HEADER).read_text();component=(source/COMPONENT).read_text();prefs=before_speech(source, PREFS).decode()
    native=source/'submodules/TelegramUI/Components/ChatListHeaderComponent/Sources/ChatListNavigationBar.swift'
    assert 'public var edgeEffectBackgroundView: UIView' in native.read_text()
    assert 'import NagramiXCore' in header.splitlines() and 'import QuartzCore' in header.splitlines()
    build=(source/Path(HEADER).parents[1]/'BUILD').read_text()
    assert '"//submodules/NagramiXCore:NagramiXCore"' in build
    assert header.count('NagramiXSnowView(scope: .header)')==1
    assert 'self?.nagramiXBakeExclusions() ?? []' in header
    assert 'headerHost.setSnowVisible(self.isShown)' in component
    assert 'self.headerHost?.setSnowVisible(isShown)' in block(component,'        func setIsShown(')
    screen=(source/Path(HEADER).parent/'ChatListV2Screen.swift').read_text()
    assert 'self.componentView?.setIsShown(true)' in block(screen,'    override public func viewDidAppear(')
    assert 'self.componentView?.setIsShown(false)' in block(screen,'    override public func viewDidDisappear(')
    # Removing the two new routing lines reconstructs the exact prior component.
    historical_component = before_message_drafts(source, COMPONENT, component.encode()).decode()
    assert historical_component.replace('            headerHost.setSnowVisible(self.isShown)\n','',1).replace('            self.headerHost?.setSnowVisible(isShown)\n','',1)==before[COMPONENT].decode()
    assert 'if value.provider == provider {' in block(prefs,'    private func makeSections()')
    route=block(prefs,'    private func show(')
    assert 'if case .apple = page { controller.loadAppleLocales() }' in route
    assert 'if case .appleLanguages = page { controller.loadAppleLocales() }' in route
    select=block(prefs,'    public func tableView(_ tableView: UITableView, didSelectRowAt path:')
    assert 'case let .open(page,title): _ = self.show(page,title)' in select
    assert 'case let .appleLanguage(code): self.selectApple(code)' in select
    for marker in ['    @objc private func saveCredential()', '    private func download(', '    @objc private func toggleChanged(', '    private func show(']:
        assert block(prefs,marker)==block(before[PREFS].decode(),marker),marker
    # Existing catalogs/defaults/ASR engines are outside the patch; all strings reuse the 71-language lookup.
    with tempfile.TemporaryDirectory(prefix='other-runtime-') as name:
        work=Path(name);snow=snow_fixture(source);apple=apple_fixture(source, prefs)
        runs=probe(swiftc,work,'V2HeaderSnow',snow)+probe(swiftc,work,'AppleLanguages',apple)
        negatives=[
            ('LostV2Bind',snow,'self.nagramiXSnowView.bind(to: background.superview ?? headerView, above: background)','_ = background','V2 header binds the actual emitter'),
            ('LostV2Visibility',snow,'self.headerHost?.setSnowVisible(isShown)','_ = isShown','hidden V2 screen stops and clears particles'),
            ('LostBakeExclusion',snow,'var layers = [self.nagramiXSnowView.layer]','var layers = [CALayer]()','MotionBake never records live emitter'),
            ('HiddenApplePage',apple,'if value.provider == provider { local.append','if value.provider == provider && provider != .apple { local.append','selected Apple has its settings route'),
            ('StaleAppleInstall',apple,', current.revision == configuration.revision','', 'late installation cannot overwrite newer language'),
            ('AppleOffInstall',apple,'guard configuration.enabled, configuration.provider == .apple','guard configuration.provider == .apple','master OFF cannot start installation'),
        ]
        for label,code,old,new,diagnostic in negatives:
            assert code.count(old)==1,(label,code.count(old))
            runs+=probe(swiftc,work,label,code.replace(old,new,1),diagnostic)
    result=dict(native_tree=plan['native_tree'],runs=runs,sdk='compile_pending',device='device_pending',scope='OTHER-01 and historical Other SCOPE-01 checkpoint',boundary='Real Snow settings/emitter/scheduler, actual V2 visibility/bind/exclusion bodies, and the historical Apple settings that were visible in #275. Current single Apple choice is checked by the voice transcription follow-up. UIKit hierarchy/CA, locale inventory, installation and account context are bounded adapters.')
    if report:report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',required=True,type=Path);p.add_argument('--swiftc',required=True,type=Path);p.add_argument('--report',type=Path);a=p.parse_args();validate(a.source,a.swiftc,a.report)
