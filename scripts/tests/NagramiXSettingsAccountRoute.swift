private protocol SettingsTabScreen: AnyObject {
    // SETTINGS_REQUIREMENT
}

private enum Destination {
    case addAccount
}

private final class SettingsNode {
    var destinations: [Destination] = []
    func openSettings(section: Destination) { destinations.append(section) }
}

private final class LegacySettings: SettingsTabScreen {
    let controllerNode = SettingsNode()
    // LEGACY_HANDLER
}

private final class ModernSettings: SettingsTabScreen {
    var destinations: [Destination] = []
    func openSettings(_ destination: Destination) { destinations.append(destination) }
    // MODERN_HANDLER
}

private final class RootController {
    var screen: AnyObject?
    func getSettingsController() -> AnyObject? { screen }
}

private func selectSearchResult(_ rootController: RootController) {
    // SEARCH_ROUTE
}

@main private enum SettingsAccountRouteTest {
    static func main() {
        let root = RootController()
        let legacy = LegacySettings()
        let modern = ModernSettings()
        root.screen = legacy
        selectSearchResult(root)
        root.screen = modern
        selectSearchResult(root)
        root.screen = nil
        selectSearchResult(root)
        precondition(legacy.controllerNode.destinations == [.addAccount])
        precondition(modern.destinations == [.addAccount])
        print("Verified Add Account from search on both settings screens")
    }
}
