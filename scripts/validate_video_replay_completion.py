#!/usr/bin/env python3
"""Check real end/replay commands, completion generations, AVPlayer rewind and gallery dismissal."""
import argparse
from pathlib import Path
import shutil
import sys
import tempfile

from validate_local_copy_delivery import execute,run
from validate_quick_format import block
from validate_release_095_apple_preflight import canonical_projection
from validate_upstream_13_2_release import OVERLAY,checked_plan,digest,guard_checks
from validate_pip_playback_focus import renderer_host
from validate_pip_swipe_handoff import clean
from pip_playback_completion_runtime import fixture as gallery_fixture

STAGE='video_replay_completion'
TESTS=Path(__file__).with_name('tests')
BASE='submodules/TelegramUniversalVideoContent/Sources/'
CHUNK='submodules/MediaPlayer/Sources/ChunkMediaPlayerV2.swift'
LEGACY='submodules/MediaPlayer/Sources/MediaPlayer.swift'
GALLERY='submodules/GalleryUI/Sources/Items/UniversalVideoGalleryItem.swift'
ATOMIC='submodules/SSignalKit/SwiftSignalKit/Source/Atomic.swift'


def chunk_host(source,previous_play=None):
    text=(source/CHUNK).read_text()
    methods=['    private func nagramiXRestartCompletedPlayback()', '    public func play()',
             '    public func playOnceWithSound(', '    public func continuePlayingWithoutSound(',
             '    public func pause()', '    public func togglePlayPause(', '    public func seek(timestamp: Double, play: Bool?) {']
    members='\n'.join(block(text,m) for m in methods)
    if previous_play:members=members.replace(block(text,'    public func play()'),previous_play)
    end=block(text,'        if self.isPlaying && self.pendingSeekTimestamp == nil && duration > 0.0 &&')
    assert text.index('self.stoppedAtEnd = false',text.index('    private func seek(timestamp:')) < text.index('self.updateInternalState()',text.index('    private func seek(timestamp:'))
    return (TESTS/'NagramiXVideoReplayCore.swift').read_text().replace('// PRODUCTION_END',end).replace('// PRODUCTION_METHODS',members)


def legacy_host(source,previous=None):
    host=renderer_host(source).split('@main struct AudioResumeTests')[0]
    if previous:
        text=(source/LEGACY).read_text()
        current=clean(block(text,'fileprivate func playOnceWithSound('))
        assert host.count(current)==1, 'exact legacy playback command must be replaced'
        host=host.replace(current,clean(block(previous,'fileprivate func playOnceWithSound(')))
    return host+'\n'+(TESTS/'NagramiXVideoReplayLegacy.swift').read_text()


def callback_host(source,name,previous_action=None):
    text=(source/(BASE+name)).read_text()
    text=text[text.index('private final class NativeVideoContentNode:'):] if name=='NativeVideoContent.swift' else text
    method=block(text,'    func playOnceWithSound(')
    counter=next(s for s in text.splitlines() if 'private let nagramiXPlaybackCommandId =' in s).replace('private ','')
    action=block(method,'        let action = ')
    for marker in ['    func play()', '    func togglePlayPause()', '    func setSoundEnabled(', '    func seek(_ timestamp:', '    func continuePlayingWithoutSound(']:
        assert 'nagramiXPlaybackCommandId.modify' in block(text,marker),marker
    fixture=(TESTS/'NagramiXVideoReplayCallbacks.swift').read_text()
    return (source/ATOMIC).read_text()+'\n'+fixture.replace('// PRODUCTION_COUNTER',counter).replace('// PRODUCTION_ACTION',previous_action or action)


def system_host(source,previous_play=None):
    text=(source/(BASE+'SystemVideoContent.swift')).read_text()
    observer='        self.nagramiXObservePlaybackEnd()'
    methods='\n'.join(block(text,m) for m in ['    private func nagramiXObservePlaybackEnd()', '    func play()', '    func pause()', '    func seek(_ timestamp:'])
    if previous_play:methods=methods.replace(block(text,'    func play()'),previous_play)
    return (TESTS/'NagramiXVideoReplaySystem.swift').read_text().replace('// PRODUCTION_OBSERVER',observer).replace('// PRODUCTION_METHODS',methods)


def gallery_host(source,previous_callback=None):
    text=(source/GALLERY).read_text()
    counter=next(s for s in text.splitlines() if 'private let nagramiXPlaybackCommandId =' in s).replace('private ','')
    callback=block(text,'            videoNode.playbackCompleted = ')
    return (source/ATOMIC).read_text()+'\n'+(TESTS/'NagramiXVideoReplayGallery.swift').read_text().replace('// PRODUCTION_COUNTER',counter).replace('// PRODUCTION_CALLBACK',previous_callback or callback)


def storage_host(source):
    body=block((source/GALLERY).read_text(),'    private func maybeStorePlaybackStatus(').replace('private func','func').replace('status: MediaPlayerStatus','status: StorageStatus')
    return (TESTS/'NagramiXVideoReplayStorage.swift').read_text().replace('// PRODUCTION_STORAGE',body)


def full_gallery_host(source,previous_finish=None):
    host=gallery_fixture(source)
    if previous_finish:
        current=clean(block((source/GALLERY).read_text(),'private func nagramiXFinishPlayback('))
        assert host.count(current)==1
        host=host.replace(current,clean(previous_finish))
    host=host.replace('    static func main() {','    static func main() {\n        checkEndDuringPiPEntry()')
    return (source/ATOMIC).read_text()+'\n'+host+'''
extension GalleryLifecycleBoundary {func maybeStorePlaybackStatus(status: MediaPlayerStatus) {}}
func checkEndDuringPiPEntry() {
    for ready in [false, true] {
        let video=GalleryLifecycleBoundary()
        var dismisses=0
        video.controller!.galleryNode.onDismiss={dismisses+=1}
        if !ready {video.videoNode!.sourceLayer=nil}
        video.pictureInPictureButtonPressed()
        check(video.nagramiXPiPVisualState.phase == (ready ? .starting : .waiting), "PiP entry is pending")
        let content=video.native
        video.nagramiXFinishPlayback(video.videoNode!)
        check(dismisses==1, "end during PiP entry closes the gallery once")
        check(video.nagramiXPiPVisualState.phase == .idle, "end must cancel pending PiP entry")
        content?.finish()
        check(video.context.sharedContext.mediaManager.currentPictureInPictureNode == nil,
              "late PiP start cannot reclaim completed playback")
    }
}
'''


def apple_system_check(source,swiftc,work):
    if sys.platform!='darwin':return
    text=system_host(source).split('@main struct SystemReplayTests')[0]
    text=text.replace('import Foundation','import Foundation\nimport AVFoundation',1)
    for marker in ['final class Observation:NSObject {','final class NotificationCenter {',
                   'struct CMTime {','final class Item:NSObject {','final class Player {','extension Notification.Name {']:
        text=text.replace(block(text,marker),'')
    text=text.replace('let playerItem=Item(),player:Player','let playerItem=AVPlayerItem(url:URL(fileURLWithPath:"/tmp/video-replay-api-check.mp4")),player:AVPlayer')
    text=text.replace('player=Player(playerItem)','player=AVPlayer(playerItem:playerItem)')
    file=work/'AVPlayerReplayAPI.swift';file.write_text(text)
    sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path']).stdout.strip()
    run([swiftc,'-swift-version','5','-warnings-as-errors','-typecheck','-sdk',sdk,'-target','arm64-apple-ios15.0',file])
    print('Real AVFoundation iPhoneOS replay API typecheck passed',flush=True)


def validate(source,swiftc,work):
    plan=checked_plan(STAGE)
    for name,value in {**plan['outputs'],**plan['guards']}.items():assert digest(source/name)==value,name
    for name in plan['outputs']:run([swiftc,'-frontend','-parse',source/name])
    print('Guard checks:',len(guard_checks(source,STAGE,plan,work/'guards')),flush=True)
    # Full gallery/PiP stop handlers, including their previously verified focus and replacement tests.
    full=full_gallery_host(source)
    cases=[('ReplayCore',chunk_host(source)),('ReplayLegacy',legacy_host(source)),
           ('NativeCallbacks',callback_host(source,'NativeVideoContent.swift')),
           ('HLSCallbacks',callback_host(source,'HLSVideoNativeContentNode.swift')),
           ('SystemReplay',system_host(source)),('GalleryCallbacks',gallery_host(source)),
           ('StoredPlayback',storage_host(source)),('GalleryCompletion',full)]
    for name,text in cases:
        for result in execute(swiftc,work,name,text):print(result['mode'],result['output'],flush=True)
    negatives=[('PreviousCore',chunk_host(source,block((OVERLAY/plan['previous'][CHUNK]).read_text(),'    public func play()')),'end restart begins at zero'),
               ('PreviousLegacy',legacy_host(source,(OVERLAY/plan['previous'][LEGACY]).read_text()),'legacy replay must distinguish ended video and partial pause'),
               ('PreviousSystem',system_host(source,block((OVERLAY/plan['previous'][BASE+'SystemVideoContent.swift']).read_text(),'    func play()')),'AVPlayer must rewind a completed item before Play'),
               ('PreviousGallery',gallery_host(source,block((OVERLAY/plan['previous'][GALLERY]).read_text(),'            videoNode.playbackCompleted = ')),'old gallery end cannot close the next playback'),
               ('PreviousPiPEntry',full_gallery_host(source,block((OVERLAY/plan['previous'][GALLERY]).read_text(),'private func nagramiXFinishPlayback(')),'end must cancel pending PiP entry')]
    old_native=(OVERLAY/plan['previous'][BASE+'NativeVideoContent.swift']).read_text()
    old_action=block(block(old_native[old_native.index('private final class NativeVideoContentNode:'):],'    func playOnceWithSound('),'        let action = ')
    negatives.append(('PreviousNativeCallback',callback_host(source,'NativeVideoContent.swift',old_action),'previous end callback cannot finish a restarted video'))
    for name,text,diagnostic in negatives:
        code=96 if name=='PreviousPiPEntry' else 91
        for result in execute(swiftc,work,name,text,diagnostic,failure_code=code):print(result['mode'],name,'regression reproduced',flush=True)
    apple_system_check(source,swiftc,work)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True);mode.add_argument('--source',type=Path);mode.add_argument('--canonical',action='store_true')
    parser.add_argument('--swiftc',required=True);args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='video-replay-') as temp:
        work=Path(temp);source=args.source
        if source is None:
            source=work/'source';canonical_projection(source,STAGE)
            plan=checked_plan(STAGE)
            for name,template in plan['guard_sources'].items():
                path=source/name
                if not path.exists():path.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(OVERLAY/template,path)
        validate(source,args.swiftc,work)


if __name__=='__main__':main()
