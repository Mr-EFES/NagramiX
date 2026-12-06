
// Explicit UI, locale inventory and install boundary. No Speech API or network request.
var managedAssetsAvailable=true
enum SpeechTranscriber {static var isAvailable=true}
enum Page {case settings,apple,appleLanguages,whisper,vosk,credential(NagramiXTranscriptionProvider)}
enum Action {case automatic,localFallback,unavailable,provider(NagramiXTranscriptionProvider),open(Page,String),language(String),appleLanguage(String)}
struct Row {let title:String;let subtitle:String?;let action:Action}
struct Strings {func nagramiXUILocalized(_ value:String)->String {value};func nagramiXLocalized(_ value:String)->String {value}}
struct PresentationData {let strings=Strings()}
struct Account {struct Id {let int64:Int64=777};let id=Id()}
struct AccountContext {let account=Account()}
final class NavigationController {var pops=0;func popViewController(animated:Bool){pops+=1}}
final class SFSpeechRecognizer {
 static func supportedLocales()->Set<Locale>{[Locale(identifier:"ru_RU"),Locale(identifier:"en_US")]}
 let supportsOnDeviceRecognition=true
 init?(locale:Locale){}
}
enum NagramiXTranscriptionAnalyzer {
 static var available=[Locale(identifier:"ru-RU"),Locale(identifier:"en-US"),Locale(identifier:"fr-FR")]
 static var installed=[Locale(identifier:"ru-RU")]
 static var pending:((Result<String,NagramiXTranscriptionFailure>)->Void)?
 static var installs=0
 static func locales(completion:@escaping([Locale],[Locale])->Void){completion(available,installed)}
 static func install(language:String,completion:@escaping(Result<String,NagramiXTranscriptionFailure>)->Void){installs+=1;pending=completion}
 static func finish(_ result:Result<String,NagramiXTranscriptionFailure>){let callback=pending;pending=nil;callback?(result)}
}
