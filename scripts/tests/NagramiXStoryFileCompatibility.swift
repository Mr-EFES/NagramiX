public protocol StoryContentContext: AnyObject {
    // STORY_REQUIREMENT
}

private enum NagramiXStorySettings {
    static var effectiveAnonymousViewingEnabled = false
}

// STORY_DEFAULT

private final class StoryList: StoryContentContext {}

private final class FileNode {
    struct Arguments {
        let controllerInteraction: (Int) -> Void
    }

    var arguments: Arguments?
    var context: Int?
    var message: Int?

    func transcribe() {
        // TRANSCRIBE_GUARD
        arguments.controllerInteraction(context + message)
    }
}

@main private enum StoryFileCompatibilityTest {
    static func main() {
        let list: StoryContentContext = StoryList()
        precondition(!list.nagramiXAnonymousViewing)
        NagramiXStorySettings.effectiveAnonymousViewingEnabled = true
        precondition(list.nagramiXAnonymousViewing)

        var updates: [Int] = []
        let node = FileNode()
        node.context = 2
        node.message = 3
        node.transcribe()
        node.arguments = .init(controllerInteraction: { updates.append($0) })
        node.transcribe()
        node.arguments = nil
        node.transcribe()
        precondition(updates == [5])
        print("Verified story protocol conformance and optional file-node arguments")
    }
}
