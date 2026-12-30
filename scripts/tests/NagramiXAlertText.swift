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
        precondition(wrap(group, 28).components(separatedBy: "\n").count == 4)
        precondition(wrap("Скачать фильтр?", 26) == "Скачать фильтр?")
        precondition(wrap("EasyPrivacy", 6) == "EasyPrivacy")
        precondition(wrap("first line\n\nnext line", 12) == "first line\n\nnext line")
        precondition(wrap("a  b\nc\td", 1) == "a  b\nc\td")
        precondition(wrap("Filter\u{a0}1 loaded", 9) == "Filter\u{a0}1\nloaded")
        precondition(wrap("проверка 👨‍👩‍👧‍👦", 1) == "проверка\n👨‍👩‍👧‍👦")
        precondition(wrap(single, 0) == single)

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
        print("Native alerts: 142 localized download prompts at five widths, explicit breaks and intact identifiers passed")
    }
}
