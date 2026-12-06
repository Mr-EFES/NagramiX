import Foundation
#if canImport(Glibc)
import Glibc
#else
import Darwin
#endif
var checks=0, saved:[Int]=[], toneCalls=0, allowCopy=true, allowTemporary=true
func check(_ value:Bool,_ reason:String){guard value else {fputs("FAIL voice file: \(reason)\n",stderr);exit(91)};checks += 1}
struct MessageId{let peerId:Int;let value:Int}
struct Message{
 let id:MessageId;let media:[Any];var temporary=false;var protected=false;var exportProtected=false
 var nagramiXAllowsContentCopy:Bool{allowCopy}
 func isCopyProtected()->Bool{protected}
}
typealias EngineRawMessage=Message
func nagramiXIsTemporaryMessage(_ message:Message)->Bool{message.temporary}
func nagramiXCanUseTemporaryMediaActions(_ message:Message)->Bool{message.temporary && allowTemporary}
func nagramiXAllowsProtectedContentExport(_ message:Message)->Bool{message.exportProtected}
struct TelegramMediaFile{let fileId:Int;var isVoice=true;var isMusic=false;var size:Int64?=1000;var duration:Double?=30;var mimeType="audio/ogg"}
struct NotificationSoundList{struct Sound{let file:TelegramMediaFile};let sounds:[Sound]}
struct Image{let name:String;init?(bundleImageName:String){name=bundleImageName}}
typealias UIImage=Image
struct Theme{struct Sheet{let primaryTextColor=1};let actionSheet=Sheet()}
func generateTintedImage(image:Image?,color:Int)->Image?{image}
enum Finish{case `default`}
struct Strings{let nagramiXSaveFile="Сохранить файл",Conversation_SaveToFiles="Сохранить в Файлы"}
struct Presentation{let strings=Strings()}
struct Interaction{func saveMediaToFiles(_ id:MessageId){saved.append(id.value)}}
struct ContextMenuActionItem{
 let text:String,iconName:String;let invoke:()->Void
 init(text:String,icon:(Theme)->Image?,action:@escaping(Int?,(Finish)->Void)->Void){self.text=text;iconName=icon(Theme())?.name ?? "";invoke={action(nil,{_ in})}}
}
enum ContextMenuItem{case action(ContextMenuActionItem),separator}
// HELPER
func live(_ message:Message,_ file:TelegramMediaFile,_ isCopyProtected:Bool)->[ContextMenuItem]{
 var actions:[ContextMenuItem]=[];let chatPresentationInterfaceState=Presentation(),controllerInteraction=Interaction()
 // LIVE_MENU
 return actions
}
func archived(_ message:Message,_ file:TelegramMediaFile,_ isCopyProtected:Bool,_ notificationSoundList:NotificationSoundList?)->[ContextMenuItem]{
 let strings=Strings(),controllerInteraction=Interaction()
 // ARCHIVED_FILE
 // TONE_ELIGIBILITY {
  let tone=ContextMenuItem.action(ContextMenuActionItem(text:"Сохранить звук",icon:{_ in UIImage(bundleImageName:"Chat/Context Menu/DownloadTone")},action:{_,_ in toneCalls += 1}))
  return [tone,.separator]+fileActions
 }
 return fileActions
}
final class Owner{
 struct State{let copyProtectionEnabled:Bool};struct Location{let peerId:Int}
 let presentationInterfaceState=State(copyProtectionEnabled:false),chatLocation=Location(peerId:7)
 func resolve(_ message:Message)->TelegramMediaFile?{
  // CALLBACK
  return file
 }
}
@main struct Tests{
 static func main(){
  let owner=Owner()
  for temporary in [false,true]{for copyAllowed in [false,true]{for temporaryAllowed in [false,true]{for blocked in [false,true]{
   allowCopy=copyAllowed;allowTemporary=temporaryAllowed
   for size in [Int64(1000),2_000_000]{for duration in [30.0,90.0]{for added in [false,true]{
    let file=TelegramMediaFile(fileId:42,size:size,duration:duration)
    let message=Message(id:MessageId(peerId:7,value:123),media:[file],temporary:temporary)
    let expected=copyAllowed && !blocked && (!temporary || temporaryAllowed)
    let rows=live(message,file,blocked).compactMap{row->ContextMenuActionItem? in if case let .action(action)=row{return action};return nil}
    check(rows.count==(expected ? 1:0),"live voice file action follows copy/temporary gates")
    let sounds=added ? NotificationSoundList(sounds:[.init(file:file)]):nil
    // The production helper's outer copy guard applies before the tested suffix.
    let local=(!blocked && copyAllowed) ? archived(message,file,blocked,sounds):[]
    let localRows=local.compactMap{row->ContextMenuActionItem? in if case let .action(action)=row{return action};return nil}
    let files=localRows.filter{$0.text=="Сохранить файл"}
    check(files.count==(expected ? 1:0),"archived voice has exactly one Files action independent of ringtone limits")
    if let action=files.first{
     check(action.iconName=="Chat/Context Menu/File","Files uses selected document icon")
     saved=[];toneCalls=0;action.invoke();check(saved==[123] && toneCalls==0,"file action exports the message and never creates a ringtone")
     allowCopy=false;saved=[];action.invoke();check(saved.isEmpty,"stale action rechecks copy permission");allowCopy=copyAllowed
    }
    let tones=localRows.filter{$0.text=="Сохранить звук"}
    check(tones.count==((!blocked && copyAllowed && size<1_048_576 && duration<60 && !added) ? 1:0),"native ringtone eligibility is separate")
    if let tone=tones.first{check(tone.iconName=="Chat/Context Menu/DownloadTone","ringtone retains note icon")}
    if expected{check(rows.first?.text=="Сохранить файл","voice label is unambiguous")}
    if !blocked{check((owner.resolve(message) != nil)==(copyAllowed && (!temporary || temporaryAllowed) || temporary && temporaryAllowed),"consumer accepts eligible voice instead of music only")}
   }}}
  }}}}
  allowCopy=true;allowTemporary=true
  let music=TelegramMediaFile(fileId:5,isVoice:false,isMusic:true)
  let message=Message(id:MessageId(peerId:7,value:123),media:[music])
  if case let .action(action)=live(message,music,false)[0]{check(action.text=="Сохранить в Файлы" && action.iconName=="Chat/Context Menu/Save","existing music action remains native")}
  print("voice file menu/callback checks: \(checks)")
 }
}
