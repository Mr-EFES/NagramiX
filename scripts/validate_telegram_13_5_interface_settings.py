#!/usr/bin/env python3
"""Exercise the final unread V2 pipeline and rich-translation visibility gate.

Actual SwiftSignalKit, folder expansion/ranker, V2 source selection/window guards
and menu predicates run on bounded engine/UI DTOs. This is not an Apple SDK or
physical-device run.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from interface_settings_v2 import ROOT, LOCATION, ENTRIES, PAGE, MENU, source_contract, previous_sources
from voice_transcription_followup import previous_bytes as before_speech
from original_video_mode_runtime import signal_library, SIGNALS
from validate_quick_format import block
from validate_local_copy_delivery import run


def fixture(source):
    page=(source/PAGE).read_text();menu=(source/MENU).read_text()
    entries=(source/ENTRIES).read_text();location=(source/LOCATION).read_text()
    tab=(source/'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift').read_text()
    code=(ROOT/'scripts/tests/NagramiXInterfaceSettingsV2.swift').read_text()
    signals=signal_library(source)
    signals+='\n'+(source/(SIGNALS+'Bag.swift')).read_text()
    signals+='\n'+block((source/(SIGNALS+'Promise.swift')).read_text(),'public final class ValuePromise<')
    signals+='\n'+block((source/(SIGNALS+'Signal_Combine.swift')).read_text(),'public func combineLatest<T1, T2, E>(queue: Queue? = nil, _ s1: Signal<T1, E>, _ s2:')
    a=page.index('        let views = combineLatest(');b=page.index('        let hideArchivedFolderByDefault',a)
    rank=block(page,'            if update.nagramiXUnreadChatsFirst {')
    comparator=block(entries,'        if case let .PeerEntry(left) = lhs, case let .PeerEntry(right) = rhs,\n           case let .chatList(leftIndex)')
    branch=block(menu,'                if richTranslationPage == nil {')
    predicate=next(s.strip()[3:-2].strip() for s in branch.splitlines() if s.strip().startswith('if ((UserDefaults.standard.object(forKey: "nagramix.context.translate")'))
    tail=menu[menu.index(branch)+len(branch):]
    rich=tail.split('\n',1)[0].strip()
    assert rich.startswith('else if ') and rich.endswith('{'),rich
    rich_predicate=rich[len('else if '):-1].strip()
    decision='if richTranslationPage == nil {\nif '+predicate+' { return true }\n} else if '+rich_predicate+' { return true }'
    slots={
      'SIGNALS':signals,
      'KEY':next(s.strip() for s in tab.splitlines() if 'static let unreadChatsFirst =' in s),
      'NOTIFICATION':next(s.strip() for s in tab.splitlines() if 'static let unreadChatsFirstChangedNotification =' in s),
      'GETTER':block(tab,'    public static var unreadChatsFirstEnabled:'),
      'SETTER':next(s.strip() for s in tab.splitlines() if 'defaults.set(value.unreadChatsFirst,' in s).replace('defaults.','testDefaults.'),
      'NOTIFY':block(tab,'        if previousUnreadChatsFirst != value.unreadChatsFirst'),
      'LOCATION_MODEL':block(location,'public enum ChatListNodeLocation:'),
      'UPDATE_MODEL':block(location,'public struct ChatListNodeViewUpdate {'),
      'READ_VIEW':block(location,'public func nagramiXUnreadChatListView('),
      'RANKER':block(entries,'public func nagramiXSortUnreadChatListEntries('),
      'SETTING_SIGNAL':block(page,'private func nagramiXUnreadChatsFirstSignal('),
      'ACTUAL_COMPARATOR_RANK':comparator,
      'ACTUAL_V2_VIEWS':page[a:b],
      'ACTUAL_RANK_CALL':rank,
      'PENDING':block(page,'    var isRequestPending:'),
      'WINDOW_REQUEST':block(page,'    func request(_ request: ChatListV2WindowRequest)'),
      'KEYBOARD_REQUEST':block(page,'    func requestWindow(around index:'),
      'TRANSLATION_DECISION':decision,
    }
    for k,v in slots.items():
        marker='// '+k+'\n'
        assert code.count(marker)==1,k
        code=code.replace(marker,v+"\n")
    return code.replace('UserDefaults.standard','testDefaults')


def probe(swiftc,work,name,code,diagnostic=None):
    path=work/(name+'.swift');path.write_text(code);results=[]
    for mode,flags in [('debug',[]),('optimized',['-O'])]:
        binary=work/(name+'-'+mode)
        run([swiftc,'-swift-version','5','-DDEBUG','-parse-as-library','-warnings-as-errors','-module-cache-path',work/'cache',*flags,path,'-o',binary])
        env=dict(os.environ,XDG_CONFIG_HOME=str(work/('preferences-'+name+'-'+mode)))
        Path(env['XDG_CONFIG_HOME']).mkdir()
        p=subprocess.run([str(binary)],env=env,capture_output=True,text=True,timeout=30)
        out=p.stdout+p.stderr
        if diagnostic is None: assert p.returncode==0,(name,mode,out)
        else: assert p.returncode==91 and diagnostic in out,(name,mode,out)
        results.append(dict(name=name,mode=mode,exit_code=p.returncode,output=out.strip()))
        print(name,mode,p.returncode,out.strip(),flush=True)
    return results


def validate(source,swiftc):
    plan=source_contract(source);before=previous_sources(source)
    page=(source/PAGE).read_text();menu=before_speech(source, MENU).decode()
    old_menu=before[MENU].decode()
    new_gate='} else if (UserDefaults.standard.object(forKey: "nagramix.context.translate") as? Bool ?? true) && canTranslate {'
    assert menu.replace(new_gate,'} else if canTranslate {',1)==old_menu,'Changes beyond the single rich-menu visibility gate'
    assert page.index('if update.nagramiXUnreadChatsFirst {') < page.index('let displayEntries = Array(entries.reversed())')
    assert 'nagramiXUnreadViewIsExpanding: update.nagramiXUnreadChatsFirst && (update.list.hasEarlier || update.list.isLoading)' in page
    view=(source/'submodules/TelegramUI/Components/ChatList/ChatListV2Screen/Sources/ChatListV2PageView.swift').read_text()
    assert 'else if !self.data.isRequestPending' in view and 'self.data.requestWindow(around: index) || self.data.isRequestPending' in view
    screen=(source/'submodules/SettingsUI/Sources/NagramiXSettingsController.swift').read_text()
    assert 'case .unreadChatsFirst: return 139' in screen and 'case .contextTranslate: return 162' in screen
    # Native API/module access must stay valid; the real functions expose only existing public types.
    location=(source/LOCATION).read_text()
    assert 'public func chatListViewForLocation(' in location
    assert 'unreadOnly: Bool = false' in location
    with tempfile.TemporaryDirectory(prefix='interface-settings-v2-') as name:
        work=Path(name);code=fixture(source)
        runs=probe(swiftc,work,'InterfaceSettingsV2',code)
        variants=[
          ('LostV2Route',code.replace('if unreadChatsFirst, case .chatList = location {','if false, case .chatList = location {',1),'V2 selects unread-folder source'),
          ('LostRanker',code.replace('nagramiXSortUnreadChatListEntries(&entries)','entries = Array(entries)',1),'old chat with largest unread count ranks first'),
          ('LostUnreadOnly',code.replace('shouldLoadCanMessagePeer: false, unreadOnly: unreadOnly)','shouldLoadCanMessagePeer: false, unreadOnly: false)'),'folder predicate and Show Unread preserved together'),
          ('ChronologicalWindowRestarts',code.replace('let current = self.current, !current.nagramiXUnreadChatsFirst','let current = self.current',1),'automatic chronological window cannot restart unread expansion'),
          ('RichBypassesOff',code.replace(new_gate.replace('UserDefaults.standard','testDefaults'),'} else if canTranslate {',1),'ordinary and rich Translate obey checkbox'),
        ]
        negatives=[]
        for label,variant,reason in variants:
            assert variant!=code,label
            negatives+=probe(swiftc,work,label,variant,reason)
        module=work/'ChatListUI.swift';module.write_text(code.split('// TESTS',1)[0])
        client=work/'Client.swift';client.write_text('import ChatListUI\nfunc probe(_ account:Account,_ location:ChatListNodeLocation,_ entries:inout [ChatListNodeEntry]) {\n_ = nagramiXUnreadChatListView(chatListLocation:.chatList,location:location,account:account,unreadOnly:true)\nnagramiXSortUnreadChatListEntries(&entries)\n}\n')
        run([swiftc,'-swift-version','5','-DDEBUG','-parse-as-library','-warnings-as-errors','-module-cache-path',work/'cache','-emit-module','-module-name','ChatListUI',module,'-emit-module-path',work/'ChatListUI.swiftmodule'])
        run([swiftc,'-swift-version','5','-typecheck','-warnings-as-errors','-module-cache-path',work/'cache','-I',work,client])
        for path in plan['outputs']:
            run([swiftc,'-frontend','-parse',source/path])
    report=dict(native_tree=plan['native_tree'],runs=runs,semantic_negatives=negatives,
      public_module_boundary='actual exported view/ranker bodies and real SwiftSignalKit compile; separate importing client typechecks',
      preserved=['fresh ON/saved OFF/stable IDs','full-folder bounded reactive expansion','old-chat high-unread ranking','equal-count native order','pinned/promoted/contact slots','folder predicate','native Show Unread','forum native source','hole filling','subscription/observer disposal','native windows when OFF','keyboard target retained during expansion','rich payload/native handler/privacy branches','Show Original while toggle OFF'],
      new_visible_keys=0,sdk='compile_pending',device='device_pending',
      boundaries='Actual production SwiftSignalKit (Queue DispatchWorkItem host shim), unread expansion/ranker/pipeline/window guards and exact translation predicates. Engine/Postbox/peer/UI DTOs bounded. No server, full Apple SDK or physical iPhone run.')
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True);return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',required=True,type=Path);p.add_argument('--swiftc',required=True,type=Path);p.add_argument('--report',type=Path);a=p.parse_args();result=validate(a.source,a.swiftc)
    if a.report:a.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
