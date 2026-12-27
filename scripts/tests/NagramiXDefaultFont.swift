@main struct DefaultFontTests {
    static func main() {
        let defaults = UserDefaults.standard
        let enabled = "nagramix.fonts.enabled"
        let selection = "nagramix.fonts.selection.v1"
        let previous = [enabled, selection].map { ($0, defaults.object(forKey: $0)) }
        defer {
            for (key, value) in previous { defaults.set(value, forKey: key) }
        }
        for (key, _) in previous { defaults.removeObject(forKey: key) }

        // The very first text request must not depend on opening Settings.
        precondition(Font.regular(17).fontName == "PTAstraSerif-Regular")
        let fresh = NagramiXFontSettings.current
        precondition(fresh == NagramiXFontSettings() && fresh.selectionKey == "on:bundled.astra-serif")
        precondition(NagramiXFontEntry.entry(fresh.fontId).name == "PT Astra Serif")
        var draft = NagramiXFontSelectionDraft(fresh)
        precondition(!draft.canApply && draft.fontId == fresh.fontId)
        precondition(Font.bold(17).fontName == "PTAstraSerif-Bold")
        precondition(Font.italic(17).fontName == "PTAstraSerif-Italic")
        precondition(Font.semiboldItalic(17).fontName == "PTAstraSerif-BoldItalic")
        precondition(defaults.object(forKey: enabled) == nil && defaults.object(forKey: selection) == nil)

        defaults.set(false, forKey: enabled)
        precondition(!NagramiXFontSettings.current.enabled && Font.regular(17).fontName == "System")
        NagramiXFontSettings.update { $0.enabled = true }
        precondition(Font.regular(17).fontName == "PTAstraSerif-Regular")
        draft.select("system")
        precondition(draft.canApply && NagramiXFontSettings.current == fresh)
        NagramiXFontSettings.update { $0 = draft.proposed }
        precondition(defaults.string(forKey: selection) == "system" && Font.regular(17).fontName == "System")

        for entry in NagramiXFontEntry.catalog {
            defaults.set(entry.id, forKey: selection)
            defaults.removeObject(forKey: enabled)
            precondition(NagramiXFontSettings.current == .init(enabled: true, fontId: entry.id))
            for active in [false, true] {
                defaults.set(active, forKey: enabled)
                precondition(NagramiXFontSettings.read(from: defaults) == .init(enabled: active, fontId: entry.id))
                if !active { precondition(Font.regular(17).fontName == "System") }
            }
        }
        defaults.set("unrecognized", forKey: selection)
        precondition(Font.regular(17).fontName == "System" && defaults.string(forKey: selection) == "unrecognized")
        print("PT Astra Serif first use, four faces, explicit system font and \(NagramiXFontEntry.catalog.count) saved families passed")
    }
}
