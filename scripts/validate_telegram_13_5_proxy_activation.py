#!/usr/bin/env python3
"""Check proxy OFF->ON icon restoration without altering proxy connections."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
from album_editor import previous_bytes as before_album
from proxy_icon_activation import ROOT, CONTEXT, source_contract, previous_sources
from validate_quick_format import block
from validate_telegram_13_5_proxy_button import fixture as header_fixture, probe


def fixture(source):
    text=(source/CONTEXT).read_text()
    helper=block(text,'private func nagramiXObserveProxyIconActivation(')
    code=header_fixture(source).split('var checks=0',1)[0]
    code=code.replace('final class Manager {','final class AccountManager<T> {')
    code=code.replace('let accountManager=Manager()','let accountManager=AccountManager<TelegramAccountManagerTypes>()')
    code=code.replace(' var current=SharedData();var listeners:', ' var changeCount=0;var current=SharedData();var listeners:')
    code=code.replace('func change(_ value:ProxySettings?){current.entries=', 'func change(_ value:ProxySettings?){changeCount += 1;current.entries=')
    code+='\nenum TelegramAccountManagerTypes {}\n'+helper+'\n'
    test=(ROOT/'scripts/tests/NagramiXProxyIconActivation.swift').read_text()
    prop=next(line.strip() for line in text.splitlines() if 'private var nagramiXProxyIconActivationDisposable:' in line)
    init=block(text,'        if applicationBindings.isMainApp {\n            self.removeStaleCallUnlockVideoNotifications()')
    dispose=next(line.strip() for line in block(text,'    deinit {').splitlines() if 'self.nagramiXProxyIconActivationDisposable?.dispose()' in line)
    for key,value in {'OWNER_PROPERTY':prop,'OWNER_INIT':init,'OWNER_DISPOSE':dispose}.items():test=test.replace('// '+key,value)
    return code+'\n'+test


def validate(source,swiftc):
    plan=source_contract(source);before=previous_sources(source)[CONTEXT].decode();text=(source/CONTEXT).read_text()
    helper=block(text,'private func nagramiXObserveProxyIconActivation(')
    assert 'sharedData(keys: [SharedDataKeys.proxySettings])' in helper
    assert 'previous == false, enabled' in helper and '|> distinctUntilChanged\n    |> deliverOnMainQueue' in helper
    assert 'NagramiXTabSettings.update { $0.showProxyButton = true }' in helper
    assert 'updateProxySettings' not in helper and 'transaction' not in helper
    assert text.count('import NagramiXCore\n')==1
    assert '"//submodules/NagramiXCore:NagramiXCore"' in (source/'submodules/TelegramUI/BUILD').read_text()
    stage_text=before_album(source, CONTEXT, text.encode()).decode()
    restored=stage_text.replace('import NagramiXCore\n\n'+helper+'\n\n','',1)
    restored=restored.replace('    private var nagramiXProxyIconActivationDisposable: Disposable?\n','',1)
    restored=restored.replace('            self.nagramiXProxyIconActivationDisposable = nagramiXObserveProxyIconActivation(accountManager: accountManager)\n','',1)
    restored=restored.replace('        self.nagramiXProxyIconActivationDisposable?.dispose()\n','',1)
    assert restored==before,'Changes outside the application observer/lifetime'
    with tempfile.TemporaryDirectory(prefix='proxy-icon-activation-') as name:
        work=Path(name);code=fixture(source)
        runs=probe(swiftc,work,'ProxyIconActivation',code)
        variants=[('ForceInitialActive',code.replace('guard previous == false, enabled,','guard (previous == false || previous == nil), enabled,',1),'initial active snapshot preserves saved manual hide'),
                  ('LostActivation',code.replace('guard previous == false, enabled,','guard previous == true, enabled,',1),'new proxy activation checks switch and shows icon'),
                  ('HideOnDisconnect',code.replace('let previous = previousEnabled.swap(enabled)','let previous = previousEnabled.swap(enabled)\n        if previous == true && !enabled { NagramiXTabSettings.update { $0.showProxyButton = false } }',1),'disabling proxy keeps checkbox and icon ON')]
        negatives=[]
        for label,mutated,reason in variants:
            assert mutated!=code,label;negatives+=probe(swiftc,work,label,mutated,reason)
        subprocess.run([str(swiftc),'-frontend','-parse',str(source/CONTEXT)],check=True)
    report={'native_tree':plan['native_tree'],'runs':runs,'semantic_negatives':negatives,'trigger':'committed ProxySettings.enabled false -> true','initial_snapshot':'baseline; saved manual OFF with already-enabled proxy preserved','manual_checkbox':'icon only; no proxy settings write','proxy_disabled':'preference and icon unchanged','reconnect_server_and_header_updates':'manual hide retained','owner':'one main SharedAccountContext subscription, disposal included','new_visible_keys':0,'sdk':'compile_pending','device':'device_pending','boundary':'Actual application observer, init/deinit hookup, production SwiftSignalKit, real Foundation settings and actual V2 header signal/render/action bodies. AccountManager/peer/UI DTOs bounded; full SDK and iPhone pending.'}
    print('proxy icon activation '+json.dumps(report,ensure_ascii=False),flush=True);return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',required=True,type=Path);p.add_argument('--swiftc',required=True,type=Path);p.add_argument('--report',type=Path);a=p.parse_args();report=validate(a.source,a.swiftc)
    if a.report:a.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
