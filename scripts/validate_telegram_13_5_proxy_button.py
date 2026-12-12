#!/usr/bin/env python3
"""Exercise the #244 proxy setting signal and active 13.5 header rendering."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from message_drafts import previous_bytes as before_message_drafts
from proxy_button_v2 import ROOT, HEADER, LEGACY, source_contract, previous_sources
from validate_quick_format import block
from original_video_mode_runtime import signal_library
from full_244_parity_runtime import preferences_fixture


def signal_span(text):
    start=text.index('        let showProxyButton = Signal<Bool, NoError>')
    return text[start:text.index('        let passcode =',start)]


def fixture(source):
    header=(source/HEADER).read_text()
    signal=signal_span(header)
    start=header.index('            let (hasProxy, connectsViaProxy) = proxy',header.index('private func updateChatList('))
    stop=header.index('            self.chatListTitle = titleContent',start)
    render=header[start:stop]
    gate=next(line.strip() for line in header.splitlines() if 'self.location, hasProxy, checkProxy {' in line)
    gate=gate.replace('self.location','location')+' return true }'
    code=preferences_fixture(source).split('func snapshot(',1)[0]
    code=code.replace('UserDefaults.standard','proxyDefaults')
    code+='\n'+signal_library(source)
    kit=source/'submodules/SSignalKit/SwiftSignalKit/Source'
    mapping=(kit/'Signal_Mapping.swift').read_text()
    code+='\n'+block(mapping,'private class DistinctUntilChangedContext<T>')
    code+='\n'+block(mapping,'public func distinctUntilChanged<T: Equatable, E>(')
    code+='\n'+block(mapping,'public func distinctUntilChanged<T, E>(isEqual:')
    code+='\n'+block((kit/'Signal_Combine.swift').read_text(),'public func combineLatest<T1, T2, E>(queue: Queue? = nil, _ s1: Signal<T1, E>, _ s2:')
    test=(ROOT/'scripts/tests/NagramiXProxyButtonV2.swift').read_text()
    return test.replace('// SETTINGS_AND_SIGNALS',code).replace('// ACTUAL_SIGNAL',signal).replace('// ACTUAL_RENDER',render).replace('// ACTUAL_TOOLTIP_GATE',gate)


def probe(swiftc,folder,name,code,diagnostic=None,cold=False):
    path=folder/(name+'.swift');path.write_text(code);results=[]
    for mode,flags in [('debug',[]),('optimized',['-O'])]:
        binary=folder/(name+'-'+mode)
        built=subprocess.run([str(swiftc),'-swift-version','5','-warnings-as-errors','-parse-as-library','-module-cache-path',str(folder/'cache'),*flags,str(path),'-o',str(binary)],capture_output=True,text=True)
        assert built.returncode==0,built.stdout+built.stderr
        env=dict(os.environ,XDG_CONFIG_HOME=str(folder/(name+'-'+mode+'-preferences')))
        result=subprocess.run([str(binary)],env=env,capture_output=True,text=True,timeout=60);output=result.stdout+result.stderr
        if diagnostic:assert result.returncode==91 and diagnostic in output,(name,mode,output)
        else:assert result.returncode==0,(name,mode,output)
        results.append({'name':name,'mode':mode,'exit_code':result.returncode,'output':output.strip()})
        if cold:
            for scenario in ['fresh','write-off','read-off','write-on','read-on']:
                value=subprocess.run([str(binary),scenario],env=env,capture_output=True,text=True,timeout=30)
                assert value.returncode==0,(mode,scenario,value.stdout,value.stderr)
            results.append({'mode':mode,'cold_processes':'fresh ON/write OFF/read OFF/write ON/read ON passed'})
        binary.unlink()
    return results


def validate(source,swiftc):
    plan=source_contract(source);before=previous_sources(source);header=(source/HEADER).read_text();legacy=(source/LEGACY).read_text()
    signal=signal_span(header)
    assert hashlib.sha256(signal.encode()).hexdigest()==plan['reference_signal_sha256']
    assert signal_span(legacy)==signal
    assert 'import NagramiXCore' in header.splitlines()
    assert '"//submodules/NagramiXCore:NagramiXCore"' in (source/'submodules/TelegramUI/BUILD').read_text()
    # Exact reverse of the allowed deltas also preserves editing/reorder/forum,
    # current-page subscription, ready/layout and weak native navigation bodies.
    old=before[HEADER].decode();a=old.index('        let hasProxy = context.sharedContext.accountManager');b=old.index('        let passcode =',a)
    expected=old[:a]+signal+old[b:]
    expected=expected.replace('import AvatarNode\n','import AvatarNode\nimport NagramiXCore\n',1)
    old_wait='hasProxy: false, connectsViaProxy: connectsViaProxy, isPasscodeSet: isRoot && isPasscodeSet'
    for path,current in [(HEADER,header),(LEGACY,legacy)]:
        historical = before_message_drafts(source, path, current.encode()).decode()
        original=expected if path==HEADER else before[path].decode()
        original=original.replace(old_wait,'hasProxy: isRoot && hasProxy, connectsViaProxy: connectsViaProxy, isPasscodeSet: isRoot && isPasscodeSet',1)
        original=original.replace('self.location, checkProxy {','self.location, hasProxy, checkProxy {',1)
        assert original==historical,path
    assert 'self.titleDisposable?.dispose()' in block(header,'    deinit {')
    assert 'combineLatest(queue: .mainQueue(),\n                    networkState,\n                    hasProxy,' in header
    settings=(source/'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift').read_text()
    assert 'showProxyButton: defaults.object(forKey: Key.showProxyButton) as? Bool ?? true,' in settings
    settings_ui=(source/'submodules/SettingsUI/Sources/NagramiXSettingsController.swift').read_text()
    assert 'case .showProxyButton: return 4' in settings_ui
    assert 'updateShowProxyButton: { value in update { $0.showProxyButton = value } }' in settings_ui
    title=(source/'submodules/TelegramUI/Components/ChatListTitleView/Sources/ChatListTitleView.swift').read_text()
    assert 'self.proxyButton.isHidden = !self.title.hasProxy' in title
    with tempfile.TemporaryDirectory(prefix='proxy-header-v2-') as name:
        work=Path(name);code=fixture(source)
        runs=probe(swiftc,work,'ProxyButtonV2',code,cold=True)
        variants=[('ConfiguredServers',code.replace('return (showProxyButton, settings.enabled)','return (!settings.servers.isEmpty, settings.enabled)',1),'fresh no proxy configuration still shows button'),
                  ('LostSettingNotification',code.replace('                subscriber.putNext(NagramiXTabSettings.current.showProxyButton)','                // lost warm update',1),'checkbox and actual proxy status stay independent'),
                  ('HiddenWaitingIcon',code.replace('activity: true, hasProxy: isRoot && hasProxy, connectsViaProxy: connectsViaProxy','activity: true, hasProxy: false, connectsViaProxy: connectsViaProxy',1),'checkbox controls icon in every network state')]
        negatives=[]
        for label,mutated,reason in variants:
            assert mutated!=code,label;negatives+=probe(swiftc,work,label,mutated,reason)
        for path in (HEADER,LEGACY):subprocess.run([str(swiftc),'-frontend','-parse',str(source/path)],check=True)
    report={'native_tree':plan['native_tree'],'runs':runs,'semantic_negatives':negatives,'reference_signal_sha256':plan['reference_signal_sha256'],'reference_signal_exact_244':True,'fresh_default':'ON without key','persisted_OFF':'preserved','stable_id':4,'all_proxy_and_network_states':'visible only by setting in normal root header, real native status/navigation/VoiceOver retained','settings_notifications':'real NotificationCenter + production SwiftSignalKit; warm toggles and disposal checked','new_visible_keys':0,'sdk':'compile_pending','device':'device_pending','boundary':'Actual #244 signal/mapper, production SwiftSignalKit and complete persisted settings, actual V2 normal proxy rendering/action body. UIKit/AccountManager DTOs/peer/network status are bounded adapters; full SDK and iPhone pending.'}
    print('proxy button restoration '+json.dumps(report,ensure_ascii=False),flush=True);return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',required=True,type=Path);p.add_argument('--swiftc',required=True,type=Path);p.add_argument('--report',type=Path);a=p.parse_args();report=validate(a.source,a.swiftc)
    if a.report:a.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
