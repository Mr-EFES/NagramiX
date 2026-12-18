#!/usr/bin/env python3
"""Validate the three Features audit fixes; no SDK/IPA build or device claim."""
import argparse,json,tempfile
from pathlib import Path
from album_editor import previous_bytes as before_album
from features_runtime_fixes import source_contract,previous_sources,ROOT,APP,CORE,GHOST,STORIES,COMPONENT
from features_runtime_checks import core_fixture,ui_fixture
from validate_telegram_13_5_interface_settings import probe
from validate_local_copy_delivery import run
from validate_quick_format import block

def validate(source,swiftc):
    plan=source_contract(source);before=previous_sources(source)
    ghost=(source/GHOST).read_text()
    assert block(ghost,'func nagramiXNativePushState(')==block(before[GHOST].decode(),'func nagramiXNativePushState('),'Frozen legacy sender changed'
    # The system route preserves unlock/account readiness; only the endpoint changes.
    app=(source/APP).read_text();old=before[APP].decode()
    assert 'let context: AccountContextImpl' in app and 'self.scheduledCallPeerDisposable.dispose()' in app
    assert 'func requestCall(peerId: EnginePeer.Id, isVideo: Bool, completion: @escaping () -> Void)' in (source/'submodules/AccountContext/Sources/AccountContext.swift').read_text()
    app_at_checkpoint = before_album(source, APP, app.encode()).decode()
    assert old.replace('let _ = strongSelf.context.sharedContext.callManager?.requestCall(context: strongSelf.context, peerId: peerId, isVideo: isVideo, endCurrentIfAny: false)','strongSelf.context.requestCall(peerId: peerId, isVideo: isVideo, completion: {})',1)==app_at_checkpoint
    # Camera buttons are unchanged: only swipe direction/entry/active transition gates change.
    story=(source/STORIES).read_text();old_story=before[STORIES].decode()
    assert block(story,'    public func storyCameraTransitionOut(')==block(old_story,'    public func storyCameraTransitionOut(')
    core=(source/CORE).read_text()
    assert 'import NagramiXMediaSettings' in core
    assert '//submodules/NagramiXMediaSettings:NagramiXMediaSettings' in (source/'submodules/TelegramCore/BUILD').read_text()
    assert 'Int32(exactly: threadId)' in core and 'msgId: Int32(clamping: threadId)' not in core
    # Lean's server-behind rule is what requires a separate private comparison snapshot.
    lean=(source/'submodules/TelegramCore/SyncCore/SyncCore/ReadState/Step.lean').read_text()
    assert 'if mark < o.want.mark then s.toPush o else s.commit o (.validated o.want.key mark content)' in lean
    runs=[];negatives=[]
    with tempfile.TemporaryDirectory(prefix='features-runtime-') as name:
        work=Path(name);core_code=core_fixture(source);ui_code=ui_fixture(source)
        runs+=probe(swiftc,work,'FeaturesCore',core_code)
        runs+=probe(swiftc,work,'FeaturesUI',ui_code)
        variants=[
            ('RawPrivatePush',core_code.replace('allowed = nagramiXCoreNativePushState(transaction: transaction, peerId: peerId, state: state)','allowed = state',1),'queued peer push sends previous authorized prefix'),
            ('PrivateValidationLoop',core_code.replace('nagramiXCorePrivateValidationState(transaction: transaction, peerId: peerId, server: state) ?? state','state',1),'validation compares private snapshot without scheduling a raw push'),
            ('ThreadPrivacyBypass',core_code.replace('guard let allowed = nagramiXCoreNativePushState(transaction: transaction, peerId: peerId, state: snapshot, threadId: threadId),','guard let allowed: PeerReadState = snapshot as PeerReadState?,',1),'private thread does not leak through discussion or saved history'),
            ('SwipeCheckboxIgnored',ui_code.replace('!NagramiXTabSettings.current.disableStoryCameraSwipe && chatListV2PagerOpensStoryCamera(','true && chatListV2PagerOpensStoryCamera(',1),'V2 gesture uses live swipe checkbox'),
            ('SystemConfirmationBypass',ui_code.replace('strongSelf.context.requestCall(peerId: peerId, isVideo: isVideo, completion: {})','_ = strongSelf.context.sharedContext.callManager?.requestCall(context: strongSelf.context, peerId: peerId, isVideo: isVideo, endCurrentIfAny: false)',1),'system call waits for confirmation after unlock'),
        ]
        for label,variant,diagnostic in variants:
            assert variant not in [core_code,ui_code],label
            negatives+=probe(swiftc,work,label,variant,diagnostic)
        settings=work/'MediaSettings.swift'
        settings.write_text('\n'.join((source/'submodules/NagramiXMediaSettings/Sources'/('NagramiX'+x+'Settings.swift')).read_text() for x in ['ReadMode','Privacy','Ghost','Story']))
        client=work/'CoreClient.swift';client.write_text('import NagramiXMediaSettings\nfunc gate()->Bool { !NagramiXGhostSettings.current.hidesMessageReads }\n')
        run([swiftc,'-swift-version','5','-warnings-as-errors','-parse-as-library','-module-cache-path',work/'cache','-emit-module','-module-name','NagramiXMediaSettings',settings,'-emit-module-path',work/'NagramiXMediaSettings.swiftmodule'])
        run([swiftc,'-swift-version','5','-warnings-as-errors','-module-cache-path',work/'cache','-typecheck','-I',work,client])
        for path in plan['outputs']:run([swiftc,'-frontend','-parse',source/path])
    report=dict(native_tree=plan['native_tree'],runs=runs,semantic_negatives=negatives,legacy_native_push_unchanged=True,telegram_base='13.5',sdk='compile_pending',device='device_pending',boundaries='Actual preference models, Core peer/thread sender, validation, full commit transaction, read comparison/merge helpers, V2 swipe gates and coordinator bodies, system unlock route and shared confirmation branch. Postbox/RPC/Core DTOs and UIKit are bounded adapters. No server, full Apple SDK or physical iPhone run.')
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True);return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',required=True,type=Path);p.add_argument('--swiftc',required=True,type=Path);p.add_argument('--report',type=Path);a=p.parse_args();result=validate(a.source,a.swiftc)
    if a.report:a.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
