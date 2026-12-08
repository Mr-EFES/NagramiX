// Device model and decoding adapters for the production ASR runtime fixture.
enum MessageAudioDecoder {
    static var decodes = 0

    static func decode(url: URL) -> [Float]? {
        decodes += 1
        return [0.2, -0.5, 0.3]
    }
}

enum ChatInputDictationModels {
    static var offered = true
    static var modelHolds = 0
    static var invocations = 0

    static func isOfferedOnDevice(context: AccountContext) -> Bool { offered }
    static func holdModelsForStory() { modelHolds += 1 }
    static func releaseStoryModelsWhenIdle() { modelHolds -= 1 }

    static func makeMessageTranscriber(context: AccountContext, log: @escaping (String) -> Void) -> Recognition {
        Recognition(transcriber: Transcriber(), cancelPreparation: {})
    }

    struct Recognition {
        let transcriber: Transcriber
        let cancelPreparation: () -> Void
    }

    enum Failure { case noSpeech, noModel, otherLanguage(String), tooLong, failed }
    enum Outcome { case transcribed(language: String, text: String, words: [String]), server(Failure), cancelled }

    final class Transcriber {
        func cancel() {}

        func transcribe(_ samples: [Float], callbackQueue: DispatchQueue, downloadProgress: @escaping (Double?) -> Void,
                        update: @escaping (String) -> Void, completion: @escaping (Outcome) -> Void) {
            precondition(samples == [0.2, -0.5, 0.3] && Thread.isMainThread)
            ChatInputDictationModels.invocations += 1
            callbackQueue.async { completion(.transcribed(language: "ru", text: "  локальный текст  ", words: [])) }
        }
    }
}

@main struct RetainedOnDeviceTranscriptionChecks {
    typealias Fixture = PremiumFileTranscriptionChecks

    static func main() throws {
        let archive = NagramiXMessageArchive()
        NagramiXMessageArchive.registered = archive
        defer { NagramiXMessageArchive.registered = nil }
        let path = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try Data([11, 22, 33, 44]).write(to: path)
        defer { try? FileManager.default.removeItem(at: path) }
        fileTestDefaults.set(true, forKey: "nagramix.messages.showDeletedMessages")
        PrivateTemporaryTranscriptionTests.retained(true)

        for round in [false, true] {
            for ttl: Int32? in [nil, viewOnceTimeout] {
                for provider: NagramiXTranscriptionProvider in [.telegram, .apple, .whisper, .vosk, .chatgpt] {
                    for menu in [false, true] {
                        Fixture.configure(provider)
                        let context = Fixture.context()
                        context.engine.data.premium = false
                        let message = Fixture.message(context, round, true, ttl)
                        let file = message.media[0] as! TelegramMediaFile
                        file.resource = LocalFileReferenceMediaResource(path.path, size: 4)
                        message.attributes.append(NagramiXArchivedMessageAttribute(isTemporary: ttl != nil))
                        archive.records[message.id.descriptionKey] = ArchiveRecord(
                            sourceWasTemporary: ttl != nil, message: message, deletedAt: 812, temporary: ttl != nil)
                        context.account.postbox.store.messages.removeValue(forKey: message.id)
                        context.engine.resources.complete = false
                        let prior = ChatInputDictationModels.invocations

                        expectFile(NagramiXTranscriptionRuntime.handlesContext(message, context: context), "local menu is available for all providers")
                        expectFile(Fixture.run(context, message, menu) == .success("локальный текст"), "retained voice and round use the configured device model")
                        expectFile(ChatInputDictationModels.invocations == prior + 1, "knowing the global provider does not change the retained transport")
                        expectFile(context.account.network.file.calls == 0 && context.account.network.transcriptions == 0 && context.engine.resources.fetches == 0,
                                   "retained audio invokes no fetch or server transcription")
                        let saved = archive.transcriptionMessage(id: message.id, liveMessage: nil)
                        expectFile(saved.map(NagramiXTranscriptionRuntime.hasReadyTranscript) == true, "transcript survives reloading the archive row")
                        expectFile(Fixture.run(context, message) == .success("локальный текст") && ChatInputDictationModels.invocations == prior + 1,
                                   "reopening a saved result avoids another decode")
                    }
                }
            }
        }

        for round in [false, true] {
            Fixture.configure()
            let context = Fixture.context()
            let once = Fixture.message(context, round, true, viewOnceTimeout)
            let file = once.media[0] as! TelegramMediaFile
            file.resource = LocalFileReferenceMediaResource(path.path, size: 4)
            expectFile(Fixture.run(context, once) == .success("локальный текст"), "a live one-time recording with local audio can be transcribed")
            expectFile(once.minAutoremoveOrClearTimeout == viewOnceTimeout && archive.records[once.id.descriptionKey] == nil,
                       "transcription neither opens nor captures a new archive copy")
            let missing = Fixture.message(context, round, true, viewOnceTimeout)
            context.engine.resources.complete = false
            expectFile(Fixture.run(context, missing, true) == .failure(.unavailableMedia), "missing one-time audio has a local failure")
            expectFile(context.engine.resources.fetches == 0 && context.account.network.file.calls == 0, "missing one-time audio triggers no download or upload")
        }

        Fixture.configure()
        let premium = Fixture.context()
        let round = Fixture.message(premium, true, true, nil)
        expectFile(!NagramiXTranscriptionRuntime.handles(round, context: premium), "ordinary round leaves local archive routing")
        expectFile(Fixture.run(premium, round, true) == .success(""), "ordinary Premium round uses native message transcription")
        expectFile(premium.account.network.transcriptions == 1 && premium.account.network.file.calls == 0,
                   "ordinary Premium round sends only the live message request")
        Fixture.configure(.apple)
        let explicit = Fixture.context()
        let appleRound = Fixture.message(explicit, true, true, nil)
        expectFile(NagramiXTranscriptionRuntime.handles(appleRound, context: explicit), "ordinary round uses the selected local provider")
        AudioBoundary.started = DispatchSemaphore(value: 0)
        let done = DispatchSemaphore(value: 0)
        var result: Result<String, NagramiXTranscriptionFailure>?
        let job = NagramiXTranscriptionRuntime.transcribe(context: explicit, messageId: appleRound.id).start(next: { value in
            result = value
            done.signal()
        })
        Fixture.wait(AudioBoundary.started, "selected Apple provider is called on an ordinary round")
        expectFile(AudioBoundary.provider == .apple, "ordinary round is delegated to Apple")
        AudioBoundary.finish(.success("текст Apple"))
        Fixture.wait(done, "ordinary selected provider writes the result")
        job.dispose()
        expectFile(result == .success("текст Apple") && explicit.account.network.transcriptions == 0, "ordinary round stores the configured provider response")
        expectFile(ChatInputDictationModels.modelHolds == 0 && MessageAudioDecoder.decodes == ChatInputDictationModels.invocations,
                   "audio decoding and native model lifetime are balanced")
        print("Retained on-device ASR: both entry points, 40 archive cases, one-time media and ordinary round providers passed")
    }
}
