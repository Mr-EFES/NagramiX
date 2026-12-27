// Extend the recording UIKit host with table rows and layer masks.
struct IndexPath {
    let row: Int
    let section: Int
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
                        precondition(button.name.textColor == (i == 2 ? data.theme.list.itemAccentColor : data.theme.list.itemPrimaryTextColor))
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
                    count += 1
                }
            }
        }
        print("Inset cards and horizontal quality checked for \(count) combinations of language, font and width")
    }
}
