import Foundation
#if canImport(Glibc)
import Glibc
#else
import Darwin
#endif
var menuChecks=0,calls:[String]=[]
func expectMenu(_ value:Bool,_ label:String){guard value else {fputs("FAIL archived menu: \(label)\n",stderr);exit(91)};menuChecks += 1}
struct Image {init?(bundleImageName:String){}}
typealias UIImage=Image
struct Theme {struct Sheet{let destructiveActionTextColor=1,primaryTextColor=2};let actionSheet=Sheet()}
func generateTintedImage(image:Image?,color:Int,flipHorizontally:Bool=false)->Image?{image}
func nagramiXSelectByAuthorIcon(_ color:Int)->Image?{Image(bundleImageName:"")}
enum Finish {case `default`,dismissWithoutContent,custom(Int)}
final class MenuController {func dismiss(completion:()->Void){completion()}}
struct ContextMenuActionItem {
 enum Color{case primary,destructive};struct IconAnimation{init(name:String){}}
 struct Action{}
 let text:String;let invoke:()->Void
 init(text:String,textColor:Color = .primary,icon:@escaping(Theme)->Image?,iconAnimation:IconAnimation?=nil,action:@escaping(MenuController?,@escaping(Finish)->Void)->Void){self.text=text;self.invoke={action(MenuController(),{_ in})}}
 init(text:String,icon:@escaping(Theme)->Image?,action:@escaping(Action)->Void){self.text=text;self.invoke={action(Action())}}
}
enum ContextMenuItem{case action(ContextMenuActionItem),separator}
struct Strings {
 let Conversation_ContextMenuDelete="Delete",Conversation_ContextMenuCopy="Copy",Conversation_ContextMenuSelect="Select"
 let nagramiXReplyWithQuote="Quote",nagramiXEditLocalCopy="Edit",nagramiXForwardWithoutAuthor="Forward",nagramiXBroadcastMessages="Broadcast",nagramiXSelectFromAuthor="Author"
 func Conversation_ContextMenuSelectAll(_ count:Int32)->String{"SelectAll"}
}
struct Presentation {let strings=Strings()}
struct Settings {var showDeletedMessages=true,showForwardWithoutAuthor=true,showBroadcastMessages=true,showSelectByAuthor=true}
enum NagramiXTabSettings {static var current=Settings()}
struct Message {struct Author{let id:Int};let id:Int,text:String;let author:Author?;let archived:Bool}
struct Archive {func isLocallyDeletedMessage(id:Int)->Bool{true}}
struct Account {let nagramiXMessageArchive=Archive();let peerId=1}
struct Context {let account=Account()}
struct Input {var inputText=NSAttributedString(string:"draft")}
struct ChatTextInputState {let inputText:NSAttributedString,selectionRange:Range<Int>}
enum InputMode {case text}
struct Interface {
 var forwardMessagesWithoutSource:(([Message])->Void)?={_ in calls.append("forward")}
 var copyMessagesWithoutSource:(([Message])->Void)?={_ in calls.append("broadcast")}
 var selectMessagesByAuthor:((Int,ContextMenuActionItem.Action)->Void)?={_,_ in calls.append("author")}
 func deleteMessages(_ ids:[Int],_ menu:MenuController?,_ completion:@escaping(Finish)->Void){calls.append("delete");completion(.default)}
 func updateTextInputStateAndMode(_ update:(Input,InputMode)->(ChatTextInputState,InputMode)){_ = update(Input(),.text);calls.append("quote")}
 func beginMessageSelection(_ ids:[Int],_ completion:(Int)->Void){calls.append("select");completion(1)}
}
struct Interaction{func presentController(_ controller:Int,_ args:Int?){}}
func nagramiXWholePostMessages(_ message:Message,messages:[Message])->[Int]{messages.map(\.id)}
func nagramiXArchivedSaveMediaActions(context:Context,message:Message,isCopyProtected:Bool,notificationSoundList:Int?,controllerInteraction:Interaction,strings:Strings)->[ContextMenuItem]{[.action(.init(text:"Save",icon:{_ in nil},action:{_,_ in calls.append("save")}))]}
func storeChatMessageTextInPasteboard(_ text:String,entities:[Int]){expectMenu(text=="caption" && entities==[5],"archived copy preserves text and entities");calls.append("copy")}
func nagramiXEditArchivedMessage(context:Context,message:Message,present:(Int)->Void){calls.append("edit")}
func nagramiXCanCopyMessagesAsNew(_ messages:[Message],accountPeerId:Int)->Bool{!messages.isEmpty}
func build(_ message:Message,_ temporary:Bool,_ textOnly:Bool=false,selectAll:Bool=false)->[ContextMenuItem]{
 let messages=[message,Message(id:2,text:"",author:nil,archived:true)]
 let context=Context(),interfaceInteraction=Interface(),controllerInteraction=Interaction(),chatPresentationInterfaceState=Presentation()
 let isCopyProtected=false,notificationSoundList:Int?=nil,currentEntities=[5],archivedAttribute:Int?=message.archived ? 1:nil
 let nagramiXTemporaryActions=temporary
 struct Data{let canReply=true};let data=Data()
 let transcriptionActions:[ContextMenuItem]=textOnly ? []:[.action(.init(text:"Transcribe",icon:{_ in nil},action:{_,_ in calls.append("transcribe")}))]
 let editHistoryAction:ContextMenuItem? = .action(.init(text:"History",icon:{_ in nil},action:{_,_ in calls.append("history")}))
 var actions:[ContextMenuItem]=[.action(.init(text:"Native",icon:{_ in nil},action:{_,_ in calls.append("native")}))]
 // ARCHIVED_MENU
 return actions
}
@main struct Tests {
 static func main(){
  let message=Message(id:1,text:"caption",author:.init(id:7),archived:true)
  let actions=build(message,false)
  let labels=actions.compactMap{item->String? in if case let .action(action)=item{return action.text};return nil}
  expectMenu(labels==["Delete","Save","Transcribe","Copy","Quote","Edit","Forward","Broadcast","History","Select","SelectAll","Author"],"complete #244 local action list replaces unavailable server actions")
  for item in actions{if case let .action(action)=item{action.invoke()}}
  expectMenu(calls==["delete","save","transcribe","copy","quote","edit","forward","broadcast","history","select","select","author"],"all archived actions dispatch to local/copy/ASR callbacks")
  calls=[];let temporary=build(message,true);if case let .action(first)=temporary[0]{expectMenu(first.text=="Native","working temporary menu remains untouched")}
  let live=build(Message(id:1,text:"",author:nil,archived:false),false);if case let .action(first)=live[0]{expectMenu(first.text=="Native","ordinary live menu remains untouched")}
  print("archived context action checks: \(menuChecks)")
 }
}
