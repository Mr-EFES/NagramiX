#if canImport(AppKit)
import AppKit
#endif

@main
struct AlertTextTests {
    static func main() {
        func wrap(_ text: String, _ width: Int) -> String {
            NagramiXAlertText.balanced(text, width: CGFloat(width)) { CGFloat($0.count) }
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
        print("Native alerts: 142 download prompts and 568 other localized strings at five widths, both mockups and long messages passed")
    }
}
