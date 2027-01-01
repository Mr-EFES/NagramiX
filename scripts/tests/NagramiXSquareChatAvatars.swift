import Foundation
#if canImport(CoreGraphics)
import CoreGraphics
#endif

// Use a dedicated preference domain so the cold processes can share state without
// touching the preferences of the machine running the test.
private let squareAvatarSuite = CommandLine.arguments[2]
private let squareAvatarDefaults = UserDefaults(suiteName: squareAvatarSuite)!

// SETTINGS_MODEL

private final class AvatarMaskLayer {
    var cornerRadius: CGFloat = 0.0
    var lastDuration: Double = 0.0
    func removeAnimation(forKey key: String) {
        precondition(key == "cornerRadius")
        self.lastDuration = 0.0
    }
}

private struct ComponentTransition {
    struct Animation {
        let duration: Double
        var isImmediate: Bool { self.duration == 0.0 }
    }
    let animation: Animation
    static var immediate: Self { Self(animation: .init(duration: 0.0)) }
    static func easeInOut(duration: Double) -> Self { Self(animation: .init(duration: duration)) }
    func setCornerRadius(layer: AvatarMaskLayer, cornerRadius: CGFloat) {
        guard layer.cornerRadius != cornerRadius else { return }
        layer.cornerRadius = cornerRadius
        layer.lastDuration = self.animation.duration
    }
}

private enum UIAccessibility {
    static var isReduceMotionEnabled = false
}

private struct ChatListItem {
    struct PresentationData { let theme = 0 }
    let presentationData = PresentationData()
}

private final class AvatarNode {
    struct StoryStats {}
    struct Colors { init(theme: Int) {} }
    struct StoryPresentationParams {
        let colors: Colors
        let lineWidth: CGFloat
        let inactiveLineWidth: CGFloat
        let forceRoundedRect: Bool
    }
    final class Content {
        var clipsToBounds = false
        let layer = AvatarMaskLayer()
    }
    var bounds = CGRect(x: 0, y: 0, width: 60, height: 60)
    let contentNode = Content()
    let storyStats: StoryStats? = StoryStats()
    private(set) var hasSquareStoryRing = false

    func setStoryStats(storyStats: StoryStats?, presentationParams: StoryPresentationParams, transition: ComponentTransition) {
        self.hasSquareStoryRing = presentationParams.forceRoundedRect
    }
}

private final class ChatListRowProbe {
    struct Context { func cancelGesture() {} }
    let contextContainer = Context()
    let avatarNode = AvatarNode()
    let item: ChatListItem? = ChatListItem()
    var nagramiXUsesAvatarMask = false
    var nagramiXLastPreviewMessages = true
    var nagramiXLastActionsOnHold = true
    var nagramiXRevealSettingsObserver: NSObjectProtocol?
    var avatarTapRecognizer: Gesture?
    final class Gesture { var isEnabled = true }
    func nagramiXUpdateAvatarInteraction() {}
    func nagramiXApplyRevealSettings(actionsOnHold: Bool) {}

    init() {
        // SETTINGS_OBSERVER
        self.nagramiXSetAvatarMaskEnabled(true)
    }

    deinit {
        if let observer = self.nagramiXRevealSettingsObserver {
            NotificationCenter.default.removeObserver(observer)
        }
    }

    // AVATAR_METHODS

    func layoutCompact() {
        self.avatarNode.bounds.size = CGSize(width: 36.0, height: 36.0)
        self.nagramiXUpdateAvatarMask(square: NagramiXTabSettings.squareAvatarsEnabled, transition: .immediate)
    }

    func setEligible(_ value: Bool) {
        self.nagramiXSetAvatarMaskEnabled(value)
    }
}

@main struct SquareChatAvatarsTests {
    static func main() {
        let key = "nagramix.interface.squareAvatars"
        switch CommandLine.arguments[1] {
        case "fresh":
            squareAvatarDefaults.removePersistentDomain(forName: squareAvatarSuite)
            precondition(squareAvatarDefaults.object(forKey: key) == nil)
            precondition(!NagramiXTabSettings.current.squareAvatars)
            let row = ChatListRowProbe()
            let layer = row.avatarNode.contentNode.layer
            precondition(row.avatarNode.contentNode.clipsToBounds && layer.cornerRadius == 30.0 && layer.lastDuration == 0.0)

            NagramiXTabSettings.update { $0.squareAvatars = true }
            precondition(layer.cornerRadius == 15.0 && layer.lastDuration == 0.22 && row.avatarNode.hasSquareStoryRing)
            NagramiXTabSettings.update { $0.squareAvatars = false }
            precondition(layer.cornerRadius == 30.0 && layer.lastDuration == 0.22 && !row.avatarNode.hasSquareStoryRing)
            NagramiXTabSettings.update { $0.squareAvatars = true }
            precondition(layer.cornerRadius == 15.0 && layer.lastDuration == 0.22)
            row.layoutCompact()
            precondition(layer.cornerRadius == 9.0 && layer.lastDuration == 0.0)
            row.setEligible(false)
            precondition(!row.avatarNode.contentNode.clipsToBounds && layer.cornerRadius == 0.0)
            row.setEligible(true)
            precondition(layer.cornerRadius == 9.0)
            UIAccessibility.isReduceMotionEnabled = true
            NagramiXTabSettings.update { $0.squareAvatars = false }
            precondition(layer.cornerRadius == 18.0 && layer.lastDuration == 0.0)
            NagramiXTabSettings.update { $0.squareAvatars = true }
            precondition(squareAvatarDefaults.synchronize())
        case "read-on":
            precondition(NagramiXTabSettings.current.squareAvatars)
            let row = ChatListRowProbe()
            precondition(row.avatarNode.contentNode.layer.cornerRadius == 15.0)
            NagramiXTabSettings.update { $0.squareAvatars = false }
            precondition(squareAvatarDefaults.synchronize())
        case "read-off":
            precondition(squareAvatarDefaults.object(forKey: key) as? Bool == false)
            precondition(!NagramiXTabSettings.current.squareAvatars)
            let row = ChatListRowProbe()
            precondition(row.avatarNode.contentNode.layer.cornerRadius == 30.0)
            squareAvatarDefaults.removePersistentDomain(forName: squareAvatarSuite)
        default:
            preconditionFailure("Unknown test command")
        }
    }
}
