import Foundation

// Host substitutes for Telegram's account and peer records. The row definitions,
// settings projection and ID-to-year estimate come from the composed iOS source.
struct NagramiXTabSettings {
    var showMutualContactIcon: Bool
    var showProfileIds: Bool
    var showRegistrationDate: Bool
}

struct PeerId: Equatable {
    struct Id: Equatable {
        var value: Int64
        func _internalGetInt64Value() -> Int64 { value }
    }
    var id: Id
    init(_ value: Int64) { self.id = Id(value: value) }
}

struct User {
    enum Flag { case mutualContact }
    var id: PeerId
    var firstName: String?
    var lastName: String?
    var botInfo: Bool?
    var flags: Set<Flag> = []
}

enum EnginePeer {
    typealias Id = PeerId
    case user(User), channel(Id), legacyGroup(Id), secretChat(Id), community(Id)
    var id: Id {
        switch self {
        case let .user(user): return user.id
        case let .channel(id), let .legacyGroup(id), let .secretChat(id), let .community(id): return id
        }
    }
}

// MODEL
// POLICY

@main
enum ProfileMetadataTests {
    static func main() {
        let account = PeerId(17)
        let id: Int64 = 383233575
        let peerId = PeerId(id)
        let mutual = User(id: peerId, firstName: nil, lastName: "Пример", botInfo: nil, flags: [.mutualContact])
        let expectedUser: [ProfileInfoRow] = [.nagramiXProfileId(id), .nagramiXRegistration(year: 2017)]
        for contactOn in [false, true] {
            for idOn in [false, true] {
                for yearOn in [false, true] {
                    let options = NagramiXProfileRowSettings(NagramiXTabSettings(showMutualContactIcon: contactOn, showProfileIds: idOn, showRegistrationDate: yearOn))
                    let legacyOrder: [ProfileInfoRow] = (contactOn ? [.nagramiXMutualContact] : [])
                        + (idOn ? [.nagramiXProfileId(id)] : []) + (yearOn ? [.nagramiXRegistration(year: 2017)] : [])
                    precondition(options.rows(for: .user(mutual), accountPeerId: account, isMediaOnly: false) == legacyOrder)
                    for peer in [EnginePeer.channel(peerId), .legacyGroup(peerId)] {
                        precondition(options.rows(for: peer, accountPeerId: account, isMediaOnly: false) == (idOn ? [.nagramiXProfileId(id)] : []))
                    }
                }
            }
        }
        let settings = NagramiXProfileRowSettings(NagramiXTabSettings(showMutualContactIcon: true, showProfileIds: true, showRegistrationDate: true))
        func rows(_ peer: EnginePeer?, viewer: PeerId = account, mediaOnly: Bool = false) -> [ProfileInfoRow] {
            settings.rows(for: peer, accountPeerId: viewer, isMediaOnly: mediaOnly)
        }
        var other = mutual
        other.flags = []
        precondition(rows(.user(other)) == expectedUser)
        other = mutual
        other.botInfo = true
        precondition(rows(.user(other)) == expectedUser)
        other = mutual
        other.lastName = ""
        precondition(rows(.user(other)) == expectedUser)
        precondition(rows(.user(mutual), viewer: peerId) == expectedUser)
        precondition(rows(.user(mutual), viewer: peerId, mediaOnly: true).isEmpty)
        precondition(rows(nil).isEmpty && rows(.community(peerId)).isEmpty && rows(.secretChat(peerId)).isEmpty)
        let largeId: Int64 = 8_000_000_001
        precondition(rows(.channel(PeerId(largeId))) == [.nagramiXProfileId(largeId)])
        print("Profile V2 metadata passed for all eight setting combinations, peer types and media-only pages")
    }
}
