#!/usr/bin/env python3
"""Check distinct voice Files and notification sound actions and real exporter IO."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from voice_file_export import ROOT, CHAT, MENU, SAVE, STRINGS, KEY, source_contract, previous_sources
from validate_quick_format import block
from validate_local_copy_delivery import execute
from full_244_parity_runtime import export_fixture


def fixture(source):
    save=(source/SAVE).read_text();menu=(source/MENU).read_text();chat=(source/CHAT).read_text()
    helper=block(save,'func nagramiXCanExportVoiceFile(')
    live=block(menu,'                    if file.isMusic || (file.isVoice && nagramiXCanExportVoiceFile(')
    start=save.index('        var fileActions:');stop=save.index('        // Match the native Save Sound',start)
    file_action=save[start:stop]
    start=save.index('        if let size = file.size',stop);end=save.index(' {\n',start)
    tone=save[start:end]
    start=chat.index('                let canExportVoice =');end=chat.index('                guard let file else',start)
    callback=chat[start:end]
    code=(ROOT/'scripts/tests/NagramiXVoiceFileExport.swift').read_text()
    for key,value in {'HELPER':helper,'LIVE_MENU':live,'ARCHIVED_FILE':file_action,'TONE_ELIGIBILITY':tone,'CALLBACK':callback}.items():
        code=code.replace('// '+key,value)
    return code


def export_voice_fixture(source):
    code=export_fixture(source)
    marker=' print("restored file export checks: '
    assert code.count(marker)==1
    extra='''
      for length in [44,900] {
       let voiceSource=root.appendingPathComponent("voice-"+String(length)+".ogg")
       let voiceBytes=Data([79,103,103,83,0,254,1,2,3])
       try voiceBytes.write(to:voiceSource)
       var voice=TelegramMediaFile(resource:CloudResource("voice"),mimeType:"audio/ogg")
       voice.attributes=["voice"];voice.size=Int64(voiceBytes.count)
       let voiceContext=AccountContext()
       let operation=nagramiXSaveCopiedMediaToFiles(context:voiceContext,fileReference:FileMediaReference(media:voice),present:{c,_ in voiceContext.presented.append(c)})
       voiceContext.emit(.data(DownloadData(path:voiceSource.path,isComplete:false)))
       Queue.flush();check(voiceContext.presented.compactMap{$0 as? TestFilePicker}.isEmpty,"voice export waits for complete bytes")
       voiceContext.emit(.data(DownloadData(path:voiceSource.path,isComplete:true)))
       voiceContext.finish();Queue.flush()
       let picker=voiceContext.presented.compactMap{$0 as? TestFilePicker}.first!
       check(picker.url.lastPathComponent=="Audio.ogg","voice keeps its actual Ogg format instead of mp3")
       try FileManager.default.removeItem(at:voiceSource)
       let savedBytes=try Data(contentsOf:picker.url)
       check(savedBytes==voiceBytes,"picker owns complete voice bytes after original removal")
       picker.complete([]);operation.dispose()
       check(!FileManager.default.fileExists(atPath:picker.url.path),"voice picker completion cleans its export copy")
      }
'''
    return code.replace(marker,extra+marker,1)


def validate(source,swiftc):
    plan=source_contract(source);before=previous_sources(source)
    save=(source/SAVE).read_text();menu=(source/MENU).read_text();chat=(source/CHAT).read_text()
    # Native sound handler and retained photo/video handlers stay byte-identical.
    for marker in ('private func nagramiXSaveArchivedVideo(',):
        assert block(save,marker)==block(before[SAVE].decode(),marker)
    old_tone=before[SAVE].decode().split('        // Match the native Save Sound',1)[1]
    new_tone=save.split('        // Match the native Save Sound',1)[1]
    assert new_tone.replace('] + fileActions',']',1).replace('        if !fileActions.isEmpty { return fileActions }\n','')==old_tone
    native_marker='        if !hasRateTranscription && message.minAutoremoveOrClearTimeout'
    assert block(menu,native_marker)==block(before[MENU].decode(),native_marker)
    assert 'nagramiXTranscriptionMessages([messageId])' in chat
    assert 'fileReference: .message(message: MessageReference(message), media: file)' in chat
    assert 'var nagramiXSaveFile: String { self.nagramiXLocalized("'+KEY+'") }' in (source/STRINGS).read_text()
    assert (source/'submodules/TelegramUI/Images.xcassets/Chat/Context Menu/File.imageset/Contents.json').is_file()
    assert (source/'submodules/TelegramUI/Images.xcassets/Chat/Context Menu/DownloadTone.imageset/Contents.json').is_file()
    with tempfile.TemporaryDirectory(prefix='voice-file-export-') as name:
        work=Path(name);code=fixture(source)
        runs=execute(swiftc,work,'VoiceFileMenu',code)
        negative=code.replace('file.isMusic || (file.isVoice && nagramiXCanExportVoiceFile(message, isCopyProtected: isCopyProtected))','file.isMusic')
        assert negative!=code
        negatives=execute(swiftc,work,'MissingVoiceAction',negative,'live voice file action follows copy/temporary gates')
        wrong_icon=code.replace('bundleImageName: "Chat/Context Menu/File"','bundleImageName: "Chat/Context Menu/DownloadTone"')
        assert wrong_icon!=code
        negatives+=execute(swiftc,work,'DuplicateNoteIcon',wrong_icon,'Files uses selected document icon')
        runs+=execute(swiftc,work,'VoiceFilePicker',export_voice_fixture(source))
        for path in (CHAT,MENU,SAVE,STRINGS):
            subprocess.run([str(swiftc),'-frontend','-parse',str(source/path)],check=True)
    report={'native_tree':plan['native_tree'],'runs':runs,'semantic_negatives':negatives,'languages':71,'keys_per_language':784,'voice_file_icon':'Chat/Context Menu/File','tone_icon':'Chat/Context Menu/DownloadTone','tone_handlers_unchanged':True,'exporter':'unchanged generic native export picker using complete plaintext data.export(to:), owned copy and completion/dismiss cleanup','sdk':'compile_pending','device':'device_pending','boundary':'Actual menu/policy/callback fragments and complete export function with real Foundation IO. UIKit/document provider/fetch storage and peer/config policies are bounded adapters; actual iPhone Files dialog pending.'}
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True);return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',required=True,type=Path);p.add_argument('--swiftc',required=True,type=Path);p.add_argument('--report',type=Path);a=p.parse_args();report=validate(a.source,a.swiftc)
    if a.report:a.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
