// Extend the recording UIKit host with table rows and layer masks.
struct IndexPath {
    let row: Int
    let section: Int
}
typealias UIFont = CGFloat
extension UILayoutPriority { static let defaultLow = Self() }
extension UILabel {
    func setContentHuggingPriority(_ value: UILayoutPriority, for axis: NSLayoutConstraint.Axis) {}
}
final class UISlider: UIView {}
final class UITextField: UIView {
    func removeFromSuperview() { superview?.subviews.removeAll { $0 === self } }
}
struct CACornerMask: OptionSet {
    let rawValue: Int
    static let layerMinXMinYCorner = Self(rawValue: 1), layerMaxXMinYCorner = Self(rawValue: 2)
    static let layerMinXMaxYCorner = Self(rawValue: 4), layerMaxXMaxYCorner = Self(rawValue: 8)
}
final class UITableView: UIView {
    enum Style { case grouped }
    enum Separator { case none, singleLine }
    var separatorStyle = Separator.singleLine
    var separatorColor = UIColor(id: 5)
    var layoutMargins = UIEdgeInsets()
    var insetsContentViewsToSafeArea = true
    var cellLayoutMarginsFollowReadableWidth = true
    var rows = 1
    init(frame: CGRect, style: Style) { super.init(frame: frame) }
    func numberOfRows(inSection section: Int) -> Int { rows }
}
// Capture the frame passed by the real cell. The full gradient is checked by the UIKit probe.
private final class NagramiXRoundSelection: UIView {
    private(set) var picked: Int?
    init(presentationData: PresentationData) { super.init() }
    func move(to rect: CGRect, index: Int) { self.frame = rect; self.picked = index }
}
private extension NagramiXRoundSegmentButton {
    var name: UILabel { nameLabel }
    var detail: UILabel { detailLabel }
    func tap() { tapped() }
}
private extension NagramiXRoundSegmentCell {
    var picks: [NagramiXRoundSegmentButton] { buttons }
    var stack: UIStackView { row }
    var scroll: UIScrollView { qualityScroll }
    var rowWidth: CGFloat { qualityWidth!.constant }
    var highlight: NagramiXRoundSelection { selection }
}

// CARDS

@main private enum SettingsCardsTests {
    @MainActor static func main() {
        let table = NagramiXSettingsCards.makeTable()
        precondition(table.separatorStyle == .none && !table.insetsContentViewsToSafeArea)
        // Premium is a single row. The online section grows and shrinks on provider changes.
        for rows in [1, 2, 3, 4, 5, 4, 3] {
            table.rows = rows
            for row in 0..<rows {
                NSLayoutConstraint.active = []
                let cell = UITableViewCell(style: .default, reuseIdentifier: nil)
                NagramiXSettingsCards.style(cell, at: IndexPath(row: row, section: 0), in: table)
                let mask = (row == 0 ? 3 : 0) | (row == rows - 1 ? 12 : 0)
                precondition(cell.clipsToBounds && cell.layer.maskedCorners.rawValue == mask)
                precondition(cell.layer.cornerRadius == (mask == 0 ? 0 : 20))
                precondition(cell.layoutMargins.left == 16 && cell.layoutMargins.right == 16)
                if row == rows - 1 {
                    precondition(cell.subviews.count == 1)
                } else {
                    let line = cell.subviews.last!
                    precondition(cell.subviews.count == 2 && !line.isUserInteractionEnabled)
                    precondition(NSLayoutConstraint.active.contains { $0.first == line.leadingAnchor && $0.constant == 16 })
                    precondition(NSLayoutConstraint.active.contains { $0.first == line.trailingAnchor && $0.constant == -16 })
                    precondition(NSLayoutConstraint.active.contains { $0.first == line.heightAnchor && $0.constant == 0.5 })
                }
            }
        }
        // All provider counts, including the extra settings row and the single-row license links.
        for scale: CGFloat in [1, 2, 3] {
            table.traitCollection.displayScale = scale
            for count in [1, 2, 3, 4, 5, 4, 3, 100] {
                table.rows = count
                for row in 0..<count {
                    NSLayoutConstraint.active = []
                    let cell = UITableViewCell(style: .default, reuseIdentifier: nil)
                    NagramiXSettingsCards.style(cell, at: IndexPath(row: row, section: 0), in: table, preferenceRow: true)
                    let last = row == count - 1
                    precondition(cell.layer.maskedCorners.rawValue == ((row == 0 ? 3 : 0) | (last ? 12 : 0)))
                    precondition(cell.subviews.count == (last ? 1 : 2))
                    if !last {
                        let divider = cell.subviews.last!
                        precondition(!divider.isUserInteractionEnabled && divider.backgroundColor == table.separatorColor)
                        let edges = NSLayoutConstraint.active
                        precondition(edges.contains { $0.first == divider.leadingAnchor && $0.constant == 16 })
                        precondition(edges.contains { $0.first == divider.trailingAnchor && $0.constant == -16 })
                        precondition(edges.contains { $0.first == divider.heightAnchor && $0.constant * scale == min(scale, 2) })
                        precondition(edges.contains { $0.first == divider.bottomAnchor && $0.constant * scale == -1 })
                    }
                }
            }
        }
        let data = PresentationData()
        let colors = data.theme.list
        let field = UITextField()
        for title in ["API", "ID"] {
            let cell = UITableViewCell(style: .default, reuseIdentifier: nil)
            NagramiXSettingsCards.installField(field, in: cell, title: title, font: 17, color: colors.itemPrimaryTextColor)
            let pair = cell.contentView.subviews.last as! UIStackView
            precondition(pair.axis == .horizontal && pair.arrangedSubviews.last === field)
            precondition((pair.arrangedSubviews.first as? UILabel)?.text == title && field.accessibilityLabel == title)
            precondition(NSLayoutConstraint.active.contains { $0.first == pair.leadingAnchor && $0.constant == 16 })
            precondition(NSLayoutConstraint.active.contains { $0.first == pair.trailingAnchor && $0.constant == -16 })
        }
        let cell = UITableViewCell(style: .default, reuseIdentifier: nil)
        let slider = UISlider()
        let label = NagramiXSettingsCards.installTemperature(slider, in: cell, title: "T", font: 17,
            color: colors.itemPrimaryTextColor, accent: colors.itemAccentColor)
        let stack = cell.contentView.subviews.last as! UIStackView
        let pair = stack.arrangedSubviews.first as! UIStackView
        precondition(stack.axis == .vertical && stack.arrangedSubviews.last === slider)
        precondition(pair.arrangedSubviews.last === label && label.textColor == colors.itemAccentColor)
        precondition(actualTitles.count == 71)
        var count = 0
        for titles in actualTitles {
            let options = titles.enumerated().map {
                NagramiXRoundSegmentOption(title: $0.element, subtitle: ["480×480", "512×512", "640×640"][$0.offset],
                                          selected: $0.offset == 2, enabled: true)
            }
            for font: CGFloat in [14, 17, 26, 34] {
                for width: CGFloat in [320, 375, 390, 440, 768, 852] {
                    let safe = UIEdgeInsets(left: width == 852 ? 59 : 0, right: width == 852 ? 47 : 0)
                    let frame = NagramiXSettingsCards.frame(size: CGSize(width: width, height: 640), safeInsets: safe)
                    precondition(frame.minX == safe.left + 16 && frame.maxX == width - safe.right - 16)
                    NSLayoutConstraint.active = []
                    let data = PresentationData(font)
                    let cell = NagramiXRoundSegmentCell(presentationData: data, count: 3)
                    cell.contentView.frame.size.width = frame.width
                    cell.update(options, availableWidth: frame.width)
                    precondition(cell.stack.axis == .horizontal && cell.stack.distribution == .fillEqually)
                    precondition(cell.scroll.isScrollEnabled == (cell.rowWidth > frame.width - 8 + 0.5))
                    let column = (cell.rowWidth - 2) / 3
                    for (i, button) in cell.picks.enumerated() {
                        precondition(button.name.text == titles[i] && button.detail.text == options[i].subtitle)
                        precondition(button.name.numberOfLines == 1 && button.name.font == font)
                        precondition(column >= max(button.name.intrinsicContentSize.width, button.detail.intrinsicContentSize.width) + 8)
                        precondition(button.name.textColor == data.theme.list.itemPrimaryTextColor)
                        precondition(button.detail.textColor == (i == 2 ? data.theme.list.itemPrimaryTextColor : data.theme.list.itemSecondaryTextColor))
                        precondition(button.accessibilityTraits.contains(.selected) == (i == 2))
                        precondition(button.accessibilityLabel == titles[i] && button.accessibilityValue == options[i].subtitle)
                        var picked = -1
                        cell.changed = { picked = $0 }
                        button.tap()
                        precondition(picked == i)
                        button.frame = CGRect(x: CGFloat(i) * column, y: 0, width: column, height: 72)
                    }
                    cell.layoutSubviews()
                    precondition(cell.scroll.revealed.last == cell.picks[2].frame)
                    precondition(cell.highlight.frame == cell.picks[2].frame && cell.highlight.picked == 2)
                    count += 1
                }
            }
        }
        for titles in [["30", "60"], ["H.264 (AVC)", "H.265 (HEVC)"]] {
            let cell = NagramiXRoundSegmentCell(presentationData: PresentationData(), count: 2)
            for pick in [1, 0, 1] {
                let options = titles.enumerated().map {
                    NagramiXRoundSegmentOption(title: $0.element, subtitle: nil, selected: $0.offset == pick, enabled: true)
                }
                cell.update(options, availableWidth: 358)
                var tapped: Int?
                cell.changed = { tapped = $0 }
                for (i, button) in cell.picks.enumerated() {
                    button.frame = CGRect(x: CGFloat(i) * 175, y: 0, width: 174, height: 54)
                    precondition(button.accessibilityTraits.contains(.selected) == (i == pick))
                }
                cell.layoutSubviews()
                precondition(cell.highlight.frame == cell.picks[pick].frame)
                cell.picks[pick].tap()
                precondition(tapped == pick)
            }
        }
        print("Inset cards, direct selection and horizontal quality checked for \(count) combinations of language, font and width")
    }
}
