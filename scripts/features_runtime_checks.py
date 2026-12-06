"""Execute the Features fixes' real Swift bodies on bounded host adapters."""
from pathlib import Path
from validate_quick_format import block
from full_244_parity_runtime import read_fixture, preferences_fixture
from original_video_mode_runtime import signal_library, SIGNALS
from features_runtime_fixes import ROOT,CORE,APP,STORIES,COMPONENT

def core_fixture(source):
    core=(source/CORE).read_text()
    text=read_fixture(source).replace('@main struct','struct')
    text+='\n'+(ROOT/'scripts/tests/NagramiXFeaturesCoreBoundary.swift').read_text()
    for marker in ('struct SyncCoreReadStateStored:', 'func syncCoreReadMark(_ id:', 'func syncCoreLocalReadState(', 'func syncCoreReadMark(_ readState:', 'func syncCoreStoredReadState(', 'final class SyncCoreReadStateAnswerBox', 'private func syncCorePeerReadPush(', 'private func syncCorePeerReadValidation(', 'private enum SyncCoreThreadReadRequest', 'private func syncCoreThreadReadPush(', 'private func syncCoreQueuedThreadRead(', 'private func syncCoreSettleThreadRead('):
        text+='\n'+block(core,marker)
    sync=(source/'submodules/TelegramCore/Sources/State/SynchronizePeerReadState.swift').read_text()
    text+='\n'+block((source/'submodules/TelegramCore/Sources/State/PendingThreadReads.swift').read_text(),'struct PendingThreadReads:')
    text+='\n'+block(sync,'func pushedReadStateCoversLocalMark(')
    server=(source/'submodules/TelegramCore/Sources/State/ServerReadStateWrite.swift').read_text()
    text+='\n'+block(server,'func readStateKeepingLocalMark(')+'\n'+block(server,'func resetIncomingReadStates(transaction:')
    # Native comparison helper is compiled verbatim, not recoded in the test.
    text+='\n'+block(sync,'func localReadMarkIsAheadOfServer(')
    commit=block(core,'    func syncCoreReadStateCommit(')
    tx=block(commit,'        let signal = self.postbox.transaction { transaction -> (SyncCoreReadStateCommitResult, SyncCoreReadStateStored?) in')
    text+='\nfunc coreCommit(transaction:Transaction,slot:SyncCoreReadStateSlot,mark:UInt64,content:SyncCoreReadStateAnswerBox.Content,committedPush:Bool,chatListResetEpoch:Epoch)->(SyncCoreReadStateCommitResult,SyncCoreReadStateStored?) {\n'+tx.split(' in\n',1)[1][:-1]+'\n}\n'
    text+='\n'+(ROOT/'scripts/tests/NagramiXFeaturesCoreTests.swift').read_text()
    return text

def ui_fixture(source):
    code=preferences_fixture(source).split('func snapshot(',1)[0]
    signals=signal_library(source)+'\n'+(source/(SIGNALS+'Bag.swift')).read_text()+'\n'+block((source/(SIGNALS+'Promise.swift')).read_text(),'public final class ValuePromise<')
    signals+='\n'+block((source/(SIGNALS+'Signal_Mapping.swift')).read_text(),'public func filter<T, E>')
    code+='\n'+signals
    code+='\n'+(ROOT/'scripts/tests/NagramiXFeaturesUI.swift').read_text()
    component=(source/COMPONENT).read_text();stories=(source/STORIES).read_text()
    eligibility=block(component,'        @objc private func pagerGesture(')
    begin=eligibility.index('            let canOpenStoryCamera = ');end=eligibility.index('\n            let hasLiveStream',begin)
    expression=eligibility[begin:end].split(' = ',1)[1]
    directions=block(component,'        private func pagerDirections(')
    line=next(l.strip() for l in directions.splitlines() if l.strip().startswith('storyPostingAvailable:'))
    directions_expression=line.split(': ',1)[1].rstrip(',')
    model=(source/'submodules/TelegramUI/Components/ChatList/ChatListV2Model/Sources/ChatListV2Folders.swift').read_text()
    inserts={
      'MODEL':block(model,'public func chatListV2PagerOpensStoryCamera('),
      'GESTURE':expression,
      'DIRECTIONS':directions_expression,
      'CAMERA_CHANGED':block(stories,'    func storyCameraPanGestureChanged('),
      'CAMERA_ENDED':block(stories,'    func storyCameraPanGestureEnded('),
      'START_CALL':block((source/APP).read_text(),'    func startCall(peerId:'),
    }
    account=(source/'submodules/TelegramUI/Sources/AccountContext.swift').read_text()
    public=block(account,'    public func requestCall(peerId:')
    method=block(account,'    private func requestCall(peerId:')
    branch=block(method,'        if NagramiXTabSettings.current.confirmOutgoingCalls && !skipNagramiXConfirmation')
    # Rest of the native outgoing-call UI remains outside this adapter; the real call-manager entry is compiled.
    native=next(l.strip() for l in method.splitlines() if l.strip().startswith('guard let callResult ='))
    native=native.replace('guard let callResult =','_ =').removesuffix(' else {')
    inserts['REQUEST_CALL']=public+'\n    private func requestCall(peerId: EnginePeer.Id, isVideo: Bool, completion: @escaping () -> Void, skipNagramiXConfirmation: Bool) {\n'+branch+'\n'+native+'\n    }'
    for key,value in inserts.items():
        token='// INSERT '+key+'\n';assert code.count(token)==1,key;code=code.replace(token,value+'\n')
    return code
