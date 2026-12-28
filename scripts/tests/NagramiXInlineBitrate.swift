extension Font {
    static func semibold(_ size: CGFloat) -> UIFont { regular(size) }
}

@main struct InlineBitrate {
    static func main() {
        precondition(fixtureTranslations.count == 71)
        for language in fixtureTranslations.keys.sorted() {
            fixtureLanguageCode = language
            let cell = NagramiXRoundBitRateCell(presentationData: PresentationData())
            let slider = cell.slider
            slider.bounds = CGRect(x: 0, y: 0, width: 300, height: 44)
            var sent: [Int] = []
            cell.changed = { rate in sent.append(rate) }
            slider.action = { cell.valueChanged() }
            for rtl in [true, false] {
                slider.effectiveUserInterfaceLayoutDirection = rtl ? .rightToLeft : .leftToRight
                for (i, level) in NagramiXRoundVideoSettings.BitRateLevel.allCases.enumerated() {
                    cell.update(.init(enabled: true, bitRate: level.rawValue))
                    cell.layoutSubviews()
                    precondition(slider.value == Float(i) && slider.accessibilityStep == 1)
                    precondition(cell.levelLabels[i].text == fixtureTranslations[language]![level.localizationKey])
                    precondition(slider.accessibilityValue == cell.levelLabels[i].text)
                    precondition(cell.stopViews[i].isHidden && cell.stopViews.filter { !$0.isHidden }.count == 3)
                    let touch = UITapGestureRecognizer(target: cell, action: "tap")
                    touch.locationValue = CGPoint(x: cell.stopViews[i].frame.midX, y: 22)
                    slider.value = 0
                    cell.sliderTapped(touch)
                    precondition(sent.last == level.rawValue)
                    slider.accessibilityIncrement()
                    precondition(slider.value == Float(min(3, i + 1)))
                }
            }
            slider.isTracking = true
            slider.value = 1.65
            cell.valueChanged()
            cell.update(.init(enabled: true, bitRate: sent.last!))
            precondition(sent.last == 1_200_000 && slider.value == 1.65)
            slider.isTracking = false
            cell.sliderTrackingEnded()
            precondition(slider.value == 2 && sent.last == 1_200_000)
            let before = sent.count
            slider.value = .nan
            cell.valueChanged()
            cell.sliderTrackingEnded()
            cell.update(.init(enabled: false))
            slider.value = 3
            cell.valueChanged()
            slider.accessibilityIncrement()
            cell.sliderTrackingEnded()
            precondition(sent.count == before)
            precondition(sent.allSatisfy { NagramiXRoundVideoSettings.BitRateLevel(rawValue: $0) != nil })
        }
        print("Inline bitrate: 71 catalogs, taps in both directions, free drag, snapping, accessibility and OFF")
    }
}
