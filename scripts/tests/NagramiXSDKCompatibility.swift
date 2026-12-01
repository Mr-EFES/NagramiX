enum AudioType {
    case play(Bool)
    case record(Bool, Bool, Bool)
    case voiceCall
}

final class Session {
    var category = "record"
    var mode = "voiceChat"
    var categoryOptions: Set<String> = []
    private(set) var operations: [String] = []

    func setCategory(_ category: String, mode: String, options: Set<String>) throws {
        self.category = category
        self.mode = mode
        self.categoryOptions = options
        self.operations.append("combined")
    }

    func setCategory(_ category: String, options: Set<String>) throws {
        self.category = category
        self.categoryOptions = options
        self.operations.append("category")
    }

    func setMode(_ mode: String) throws {
        self.mode = mode
        self.operations.append("mode")
    }
}

func apply(_ type: AudioType, session: Session, nativeCategory: String, mode: String, options: Set<String>) throws {
    // APPLY_AUDIO
}

struct AudioFileError {
    let errorDescription: String?
}

enum Failure: Equatable {
    case premiumRequired, quota, tooLarge, unavailable, network
}

enum Response: Equatable {
    case failure(Failure)
}

enum Signal: Equatable {
    case single(Response)
}

func classify(_ error: AudioFileError) -> Signal {
    // TRANSCRIPTION_ERROR
}

@main
struct SDKCompatibility {
    static func main() throws {
        let session = Session()
        try apply(.play(false), session: session, nativeCategory: "playback", mode: "default", options: [])
        try apply(.play(false), session: session, nativeCategory: "playback", mode: "default", options: [])
        precondition(session.operations == ["combined"])
        try apply(.record(false, false, true), session: session, nativeCategory: "playAndRecord", mode: "default", options: ["mix"])
        precondition(session.operations == ["combined", "combined"])
        try apply(.voiceCall, session: session, nativeCategory: "playAndRecord", mode: "voiceChat", options: [])
        precondition(session.operations == ["combined", "combined", "category", "mode"])

        let errors: [(String?, Failure)] = [(nil, .network), ("UNEXPECTED", .network),
            ("PREMIUM_ACCOUNT_REQUIRED", .premiumRequired), ("FLOOD_WAIT_15", .quota),
            ("FLOOD_PREMIUM_WAIT_30", .quota), ("FILE_TOO_BIG", .tooLarge), ("METHOD_INVALID", .unavailable)]
        for (code, expected) in errors {
            precondition(classify(AudioFileError(errorDescription: code)) == .single(.failure(expected)))
        }
        print("Verified combined playback and recording transitions, and typed transcription error mapping")
    }
}
