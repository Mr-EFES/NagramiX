#if canImport(AppKit)
import AppKit
#endif

// Exercise the real legacy label cache with deterministic word advances.
// The iOS SDK probe checks the production attributed renderer separately.
public final class ASTextNode {
    var attributedText: NSAttributedString?
    var accessibilityLabel: String?

    func measure(_ limit: CGSize) -> CGSize {
        let lines = attributedText?.string.components(separatedBy: "\n") ?? []
        return CGSize(width: lines.map { $0.count }.max() ?? 0, height: lines.count)
    }
}

private func nagramiXAlertDisplayText(_ source: NSAttributedString, width: CGFloat) -> NSAttributedString {
    NagramiXAlertText.attributed(source, width: width) { CGFloat($0.string.count) }
}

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
        precondition(NagramiXAlertText.sheetWidth(available: 320) == 256)
        precondition(NagramiXAlertText.sheetWidth(available: 393) == 320)
        precondition(NagramiXAlertText.sheetWidth(available: 1024) == 320)
        func rich(_ source: NSAttributedString, _ width: Int) -> NSAttributedString {
            NagramiXAlertText.attributed(source, width: CGFloat(width)) { CGFloat($0.string.count) }
        }
        let resetSource = NSAttributedString(string: reset)
        let label = ASTextNode()
        let layout = NagramiXAlertLabelLayout()
        layout.source = resetSource
        precondition(layout.measure(label, width: 29) == CGSize(width: 29, height: 4))
        precondition(layout.rendered(width: 29) === label.attributedText)
        precondition(label.accessibilityLabel == reset && label.attributedText?.string == expected)
        precondition(layout.rendered(width: 120)?.string == reset)
        layout.source = NSAttributedString(string: "Обновлено")
        precondition(layout.measure(label, width: 120) == CGSize(width: 120, height: 1))
        precondition(label.attributedText?.string == "Обновлено")
        layout.source = nil
        precondition(layout.rendered(width: 120) == nil)
        precondition(rich(resetSource, 29).string == expected)
        precondition(rich(resetSource, 16).string == wrap(reset, 16))
        precondition(rich(resetSource, 120).string == reset)
        let source = "👨‍👩‍👧‍👦 Это ссылка на сайт\n\nОткрыть файл на сайте"
        let link = NSAttributedString.Key("AlertTestLink")
        let range = (source as NSString).range(of: "ссылка на сайт")
        let original = NSMutableAttributedString(string: source)
        original.addAttribute(link, value: "site", range: range)
        for width in [7, 18, 30, 7] {
            let result = rich(original, width)
            precondition(result.string == wrap(source, width) && result.length == original.length)
            var actual = NSRange()
            precondition(result.attribute(link, at: range.location, effectiveRange: &actual) as? String == "site")
            precondition(actual == range && original.string == source)
        }
        let weighted = NSMutableAttributedString(string: "abc def ghi")
        weighted.addAttribute(link, value: "wide", range: NSRange(location: 0, length: 3))
        let mixed = NagramiXAlertText.attributed(weighted, width: 7) { part in
            let extra = part.attribute(link, at: 0, effectiveRange: nil) == nil ? 0 : 3
            return CGFloat(part.string.count + extra)
        }
        precondition(mixed.string == "abc\ndef ghi")
        for value in ["  первый  текст   вопрос", "пункт\n\nтекст", "слово\u{a0}1 и вопрос", "نص عربي طويل",
                      Array(repeating: "слово", count: 80).joined(separator: " ")] {
            precondition(rich(NSAttributedString(string: value), 10).string == wrap(value, 10))
        }
        let soft = "Easy\u{ad}Privacy включён"
        let protected = rich(NSAttributedString(string: soft), 14)
        precondition(protected.string == "Easy\u{2060}Privacy\nвключён" && protected.length == soft.utf16.count)
        for value in ["до \u{fffc} после", String(repeating: "пример ", count: 200)] {
            precondition(rich(NSAttributedString(string: value), 4).string == value)
        }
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
