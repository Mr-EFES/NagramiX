// The validator prepends the production settings, formatters and strings factory.
@main
struct CounterDisplayTests {
    static func main() {
        let defaults = UserDefaults.standard
        let key = "nagramix.interface.roundNumbers"
        let saved = defaults.object(forKey: key)
        defer { defaults.set(saved, forKey: key) }
        defaults.removeObject(forKey: key)
        let separator = Locale.current.decimalSeparator ?? "."
        let grouping = Locale.current.groupingSeparator ?? "\u{00a0}"
        let exact = "8" + grouping + "574"
        let compact = "8" + separator + "6K"
        let strings = nagramiXCounterStrings(primaryComponent: .init(), secondaryComponent: nil, groupingSeparator: grouping)
        precondition(strings.displayCountFormatter?(8_574) == exact)
        for enabled in [true, false, false, true] {
            NagramiXNumberSettings.setRoundingEnabled(enabled)
            let expected = enabled ? compact : exact
            precondition(compactNumericCountString(8_574) == expected)
            precondition(countString(8_574) == expected)
            // The very same localized getter instance formats the unchanged count again.
            precondition(strings.displayCountFormatter?(8_574) == expected)
        }
        precondition(previousCompactCount(8_574, decimalSeparator: ".") == "8.5K")
        let cases: [(Int64, String)] = [
            (0, "0"), (999, "999"), (1_000, "1K"), (1_049, "1K"), (1_050, "1.1K"),
            (8_549, "8.5K"), (8_550, "8.6K"), (8_574, "8.6K"), (-8_574, "-8.6K"),
            (999_949, "999.9K"), (999_950, "1M"), (1_000_000, "1M"),
            (1_250_000, "1.3M"), (999_950_000, "1B"), (Int64(Int32.max), "2.1B"),
            (999_950_000_000, "1T"), (.min, "-9223372T"), (.max, "9223372T")
        ]
        for (value, expected) in cases {
            precondition(nagramiXDisplayCount(value, decimalSeparator: ".") == expected)
            precondition(nagramiXDisplayCount(value, decimalSeparator: ",") == expected.replacingOccurrences(of: ".", with: ","))
        }
        precondition(compactNumericCountString(8_574, showDecimalPart: false) == "9K")
        precondition(compactNumericCountString(999_500, showDecimalPart: false) == "1M")
        precondition(countString(1_000, forceDecimal: true) == "1" + separator + "0K")
        NagramiXNumberSettings.setRoundingEnabled(false)
        for (value, _) in cases {
            precondition(countString(value, forceDecimal: true).replacingOccurrences(of: grouping, with: "") == String(value))
            precondition(compactNumericCountString(Int(value), showDecimalPart: false) == countString(value))
        }
        print("Exact, compact, live preference, localized separators and signed boundaries passed")
    }
}
