#if canImport(AppKit)
import AppKit
#endif

@main
struct AlertTextTests {
    static func main() {
        func wrap(_ text: String, _ width: Int) -> String {
            NagramiXAlertText.balanced(text, width: CGFloat(width)) { CGFloat($0.count) }
        }

        let reset = "Все настройки оформления будут возвращены к значениям по умолчанию.\nЭто действие отменить нельзя."
        let expected = "Все настройки оформления\nбудут возвращены к значениям\nпо умолчанию.\nЭто действие отменить нельзя."
        precondition(messages.contains(reset))
        precondition(wrap(reset, 29) == expected)
        precondition(wrap("Сбросить настройки оформления?", 22) == "Сбросить настройки\nоформления?")
        let normal = NagramiXAlertText.columnWidth(available: 393, glass: true)
        let compact = NagramiXAlertText.columnWidth(available: 320, glass: true)
        precondition(normal == 232 && compact == 208)
        precondition(NagramiXAlertText.columnWidth(available: 393, glass: false) == 216)
        // Approximate word advances in points from the reference alert. The
        // first sentence should occupy three lines at the ordinary text size.
        let advances: [String: CGFloat] = ["Все": 26, "настройки": 75, "оформления": 89, "будут": 40,
            "возвращены": 87, "к": 8, "значениям": 78, "по": 17, "умолчанию.": 84,
            "Это": 27, "действие": 65, "отменить": 65, "нельзя.": 53]
        for (width, scale) in [(normal, CGFloat(1)), (compact, 1), (normal, 1.4), (compact, 1.8)] {
            func measure(_ part: String) -> CGFloat {
                let words = part.components(separatedBy: " ")
                return (words.reduce(CGFloat.zero) { $0 + advances[$1]! } + CGFloat(words.count - 1) * 4) * scale
            }
            let result = NagramiXAlertText.balanced(reset, width: width, measure: measure)
            let lines = result.components(separatedBy: "\n")
            precondition(lines.allSatisfy { measure($0) <= width })
            precondition(lines.joined(separator: " ") == reset.replacingOccurrences(of: "\n", with: " "))
            precondition(result.contains("\nЭто ") || result.contains("\nЭто\n"))
            if width == normal && scale == 1 {
                precondition(result == expected)
            } else {
                precondition(lines.count > 4)
            }
        }

        let single = "После загрузки фильтр «EasyPrivacy» включится автоматически."
        precondition(wrap(single, 26) == "После загрузки\nфильтр «EasyPrivacy»\nвключится автоматически.")
        let group = "После загрузки включатся фильтр «Фильтр виджетов социальных сетей» и группа «Социальные виджеты»."
        precondition(wrap(group, 28) == "После загрузки включатся\nфильтр «Фильтр виджетов\nсоциальных сетей» и группа\n«Социальные виджеты».")
        precondition(wrap("Скачать фильтр?", 26) == "Скачать фильтр?")
        precondition(wrap("EasyPrivacy", 6) == "EasyPrivacy")
        precondition(wrap("Easy\u{ad}Privacy автомати\u{ad}чески", 14) == "EasyPrivacy\nавтоматически")
        precondition(wrap("Wi‑Fi voice-v2.txt", 12) == "Wi‑Fi\nvoice-v2.txt")
        precondition(wrap("first line\n\nnext line", 12) == "first line\n\nnext line")
        precondition(wrap("a  b\nc\td", 1) == "a  b\nc\td")
        precondition(wrap("Filter\u{a0}1 loaded", 9) == "Filter\u{a0}1\nloaded")
        precondition(wrap("проверка 👨‍👩‍👧‍👦", 1) == "проверка\n👨‍👩‍👧‍👦")
        precondition(wrap(single, 0) == single)
        let long = Array(repeating: single, count: 100).joined(separator: " ")
        for text in [long, "  после  загрузки фильтр включится автоматически  "] {
            let result = wrap(text, 20)
            precondition(result.contains("\n") && result.replacingOccurrences(of: "\n", with: " ") == text)
            precondition(result.components(separatedBy: "\n").allSatisfy { $0.count <= 20 })
        }

        #if canImport(AppKit)
        // Check the two Russian examples against actual system font metrics on macOS.
        for size: CGFloat in [15, 16, 20] {
            let font = NSFont.systemFont(ofSize: size)
            func measure(_ line: String) -> CGFloat {
                ceil((line as NSString).size(withAttributes: [.font: font]).width)
            }
            for prompt in [single, group] {
                let result = NagramiXAlertText.balanced(prompt, width: 216, measure: measure)
                precondition(result.replacingOccurrences(of: "\n", with: " ") == prompt)
                for line in result.components(separatedBy: "\n") {
                    precondition(measure(line) <= 216)
                }
            }
            let result = NagramiXAlertText.balanced(reset, width: normal, measure: measure)
            if expected.components(separatedBy: "\n").allSatisfy({ measure($0) <= normal }) {
                precondition(result == expected)
            }
            precondition(result.components(separatedBy: "\n").allSatisfy { measure($0) <= normal })
        }
        #endif

        // Both actual download prompts in every supported language. The host
        // supplies a repeatable metric in place of UIKit's preferred font.
        precondition(prompts.count == 142 && prompts.contains(single))
        for text in prompts {
            for width in [12, 19, 26, 32, 48] {
                let result = wrap(text, width)
                precondition(result.replacingOccurrences(of: "\n", with: " ") == text)
                precondition(result.contains("EasyPrivacy"))
                precondition(wrap(result, width) == result)
                for line in result.components(separatedBy: "\n") {
                    precondition(!line.isEmpty && (line.count <= width || !line.contains(" ")))
                }
            }
        }
        precondition(messages.count == 71 * 8)
        for message in messages {
            let paragraphs = message.components(separatedBy: "\n")
            for width in [12, 19, 26, 32, 48] {
                let expected = paragraphs.map { paragraph -> String in
                    let result = wrap(paragraph, width)
                    precondition(result.replacingOccurrences(of: "\n", with: " ") ==
                        paragraph.replacingOccurrences(of: "\u{ad}", with: ""))
                    return result
                }
                precondition(wrap(message, width) == expected.joined(separator: "\n"))
            }
        }
        print("Native alerts: reset layout at normal, compact and increased sizes, 142 download prompts and 568 other localized strings at five widths, both mockups and long messages passed")
    }
}
