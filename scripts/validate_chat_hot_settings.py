"""Exercise the actual layout predicates with counted settings access."""
from feature_wide_post_envelope_runtime import BOUNDARY, GEOMETRY_IMPORTS, VIEW
from validate_local_copy_delivery import execute
from validate_quick_format import block


def validate(source, swiftc, work):
    settings = (source / 'submodules/NagramiXCore/Sources/NagramiXTabSettings.swift').read_text()
    row = (source / 'submodules/ChatListUI/Sources/Node/ChatListItem.swift').read_text()
    assert 'NagramiXTabSettings.current' not in row
    getters = []
    for key in ('previewMessages', 'chatActionsOnHold', 'wideChannelPosts'):
        assert f'{key}: self.{key}Enabled,' in settings
        getters.append(block(settings, f'public static var {key}Enabled:'))
    chat = source / 'submodules/TelegramUI/Components/Chat'
    bubble = (chat / 'ChatMessageBubbleItemNode/Sources/ChatMessageBubbleItemNode.swift').read_text()
    start = bubble.index('let nagramiXWideChannelPost: Bool')
    predicate = bubble[start:bubble.index('/*let isInlinePage', start)].strip()
    stickers = []
    for kind in ('Sticker', 'AnimatedSticker'):
        name = f'ChatMessage{kind}ItemNode'
        text = (chat / name / 'Sources' / (name + '.swift')).read_text()
        stickers.append(next(line.strip() for line in text.splitlines() if 'let nagramiXWidePost =' in line))
    assert stickers[0] == stickers[1]
    helper = block((source / VIEW).read_text(), 'public func nagramiXIsWideChannelPost(')
    code = (GEOMETRY_IMPORTS + '''
enum ChatMessageBackgroundType { case none }
final class Preferences {
    static let standard = Preferences()
    var reads: [String] = []
    var stored: Bool?
    func object(forKey key: String) -> Any? { reads.append(key); return stored }
}
enum NagramiXTabSettings {
    enum Key {
        static let previewMessages = "preview"
        static let chatActionsOnHold = "hold"
        static let wideChannelPosts = "wide"
    }
''' + '\n'.join(getters).replace('UserDefaults.standard', 'Preferences.standard') + '\n}\n'
            + BOUNDARY + helper.replace('public func ', 'func ') + '''
@main struct HotPreferences {
    static func main() {
        let defaults = Preferences.standard
        for value: Bool? in [nil, false, true] {
            defaults.stored = value
            defaults.reads = []
            precondition(NagramiXTabSettings.previewMessagesEnabled == (value ?? true))
            precondition(NagramiXTabSettings.chatActionsOnHoldEnabled == (value ?? true))
            precondition(defaults.reads == ["preview", "hold"])
            for mode in 0...5 {
                var item = ChatMessageItem()
                switch mode {
                case 1: item.message.peers = [:]
                case 2: item.message.peers = [1: TelegramChannel(.group)]
                case 3: item.presentationData.isPreview = true
                case 4: item.message.adAttribute = 1
                case 5: item.chatLocation = .replyThread(1)
                default: break
                }
                let firstMessage = item.message
                let isPreview = item.presentationData.isPreview
                defaults.reads = []
                ''' + predicate + '\n' + stickers[0] + '''
                precondition(nagramiXWideChannelPost == (mode == 0 && (value ?? true)))
                precondition(nagramiXWidePost == nagramiXWideChannelPost)
                precondition(defaults.reads == (mode == 0 ? ["wide", "wide"] : []))
            }
        }
        print("Fresh, OFF and ON. No width reads for private, group, preview, ad or thread layouts.")
    }
}
''')
    return execute(swiftc, work, 'ChatHotSettings', code)
