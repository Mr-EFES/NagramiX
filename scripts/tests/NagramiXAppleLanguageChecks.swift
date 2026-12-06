
@main struct AppleLanguageTests {
 static func main() {
 let key="nagramix.transcription.configuration.v1",defaults=UserDefaults.standard,old=UserDefaults.standard.object(forKey:"nagramix.transcription.configuration.v1")
 defaults.removeObject(forKey:key);defer{defaults.set(old,forKey:key)}
 var checks=0
 func check(_ value:Bool,_ reason:String){if !value{print("FAIL "+reason);exit(91)};checks+=1}
 func flush(){RunLoop.main.run(until:Date().addingTimeInterval(0.03))}
 let ui=AppleProbe()
 for provider in [NagramiXTranscriptionProvider.apple,.whisper,.vosk,.gemini,.telegram] {
 NagramiXTranscriptionSettings.update{$0.usesAccountDefaultProvider=false;$0.provider=provider}
 let rows=ui.makeSections().flatMap{$0.1}
 let applePages=rows.filter{if case .open(.apple,_ )=$0.action{return true};return false}
 check(applePages.count==(provider == .apple ? 1:0),"selected Apple has its settings route")
 check(rows.filter{if case .provider = $0.action{return true};return false}.count==7,"non-Premium providers remain present")
 }
 NagramiXTranscriptionSettings.update{$0.provider = .apple;$0.language="ru-RU";$0.enabled=true}
 ui.page = .apple;ui.loadAppleLocales();flush()
 check(ui.appleSupported.count==3 && ui.appleInstalled.count==1,"real locale loader populates UI from OS inventory boundary")
 var rows=ui.makeSections().flatMap{$0.1}
 check(rows.contains{if case .open(.appleLanguages,_)=$0.action{return true};return false},"Apple page opens language inventory")
 check(rows.contains{if case .unavailable=$0.action{return true};return false},"Apple auto detection is honestly unavailable")
 ui.page = .appleLanguages;rows=ui.makeSections().flatMap{$0.1}
 check(rows.count==3 && rows.allSatisfy{if case .appleLanguage=$0.action{return true};return false},"every supported language has a real select/download action")
 ui.selectApple("ru_RU")
 check(NagramiXTranscriptionSettings.current.language=="ru-RU" && NagramiXTranscriptionAnalyzer.installs==0,"installed language normalizes without download")
 ui.selectApple("en-US");check(NagramiXTranscriptionAnalyzer.installs==1 && ui.appleLoading=="en-US","missing language starts one installation")
 ui.selectApple("fr-FR");check(NagramiXTranscriptionAnalyzer.installs==1,"duplicate installation is blocked")
 NagramiXTranscriptionAnalyzer.installed.append(Locale(identifier:"en-US"))
 NagramiXTranscriptionAnalyzer.finish(.success("installed"));flush()
 check(NagramiXTranscriptionSettings.current.language=="en-US" && ui.appleLoading==nil,"successful installation selects requested language")
 let pops=ui.navigationController!.pops
 ui.selectApple("fr-FR");NagramiXTranscriptionSettings.update{$0.language="ru-RU"}
 NagramiXTranscriptionAnalyzer.finish(.success("installed"));flush()
 check(NagramiXTranscriptionSettings.current.language=="ru-RU" && ui.navigationController!.pops==pops,"late installation cannot overwrite newer language")
 ui.selectApple("fr-FR");NagramiXTranscriptionSettings.update{$0.provider = .vosk}
 NagramiXTranscriptionAnalyzer.finish(.success("installed"));flush()
 check(NagramiXTranscriptionSettings.current.provider == .vosk && ui.navigationController!.pops==pops,"late installation cannot override provider")
 NagramiXTranscriptionSettings.update{$0.provider = .apple}
 ui.selectApple("fr-FR");NagramiXTranscriptionSettings.update{$0.enabled=false}
 NagramiXTranscriptionAnalyzer.finish(.success("installed"));flush()
 check(!NagramiXTranscriptionSettings.current.enabled && ui.navigationController!.pops==pops,"master OFF blocks late install activation")
 let installs=NagramiXTranscriptionAnalyzer.installs;ui.selectApple("fr-FR")
 check(NagramiXTranscriptionAnalyzer.installs==installs,"master OFF cannot start installation")
 NagramiXTranscriptionSettings.update{$0.enabled=true}
 ui.selectApple("fr-FR");NagramiXTranscriptionAnalyzer.finish(.failure(.network));flush()
 check(ui.alerts.count==1 && ui.appleLoading==nil && ui.navigationController!.pops==pops,"failed installation releases busy state without changing selection")
 ui.selectApple("fr-FR");check(NagramiXTranscriptionAnalyzer.installs==installs+2,"failed installation can be retried")
 NagramiXTranscriptionAnalyzer.finish(.success("installed"));flush()
 check(NagramiXTranscriptionSettings.current.language=="fr-FR","retry commits valid language")
 managedAssetsAvailable=false;let legacyUI=AppleProbe();legacyUI.page = .apple;legacyUI.loadAppleLocales()
 check(!legacyUI.appleHasManagedDownloads && legacyUI.appleSupported.count==2,"legacy iOS lists on-device supported locales")
 check(legacyUI.appleInstalled.count==2,"legacy picker offers supported device languages")
 let legacyInstalls=NagramiXTranscriptionAnalyzer.installs;legacyUI.selectApple("en_US")
 check(NagramiXTranscriptionSettings.current.language=="en-US" && NagramiXTranscriptionAnalyzer.installs==legacyInstalls,"legacy language choice uses installed recognizer without new assets API")
 managedAssetsAvailable=true;SpeechTranscriber.isAvailable=false
 let unsupported=AppleProbe();unsupported.page = .apple;unsupported.loadAppleLocales()
 check(!unsupported.appleHasManagedDownloads && unsupported.appleSupported.count==2,"iOS26 without SpeechTranscriber uses legacy locale inventory")
 let unavailableInstalls=NagramiXTranscriptionAnalyzer.installs;unsupported.selectApple("ru_RU")
 check(NagramiXTranscriptionSettings.current.language=="ru-RU" && NagramiXTranscriptionAnalyzer.installs==unavailableInstalls,"unsupported new engine retains real legacy language selection")
 ui.loadAppleLocales()
 check(!ui.appleHasManagedDownloads,"refresh clears stale managed-download status when unavailable")
 print("Apple language UI checks: \(checks)")
 }
}
