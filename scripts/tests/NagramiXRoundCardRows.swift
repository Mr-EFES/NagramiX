// PREVIEW_PROFILE
private final class PreviewProbe {
    var profile: NagramiXRoundPreviewProfile?
    func update(_ settings: NagramiXRoundVideoSettings) { self.profile = NagramiXRoundPreviewProfile(settings) }
}
private let observer = PreviewProbe()
private extension Page { var preview: PreviewProbe? { observer } }

@main private enum RoundCardRows {
    static func main() {
        defer { fixtureDefaults.removePersistentDomain(forName: fixtureSuite) }
        let page = Page()
        func tap(_ section: NagramiXRoundQualitySection, _ row: Int) {
            if section == .cinematic {
                page.tableView(page.table, didSelectRowAt: IndexPath(section: section.rawValue, row: row))
            } else {
                page.select(section, index: row)
            }
        }
        precondition(NagramiXRoundPreviewProfile.position(.nan) == 0)
        precondition(NagramiXRoundPreviewProfile.position(5.25) == 0.25)
        precondition(NagramiXRoundPreviewProfile.position(-1) == 0)
        for quality in NagramiXRoundVideoSettings.Quality.allCases {
            page.cinematicModes[quality.rawValue * 100 + 30] = true
            for fps in NagramiXRoundVideoSettings.FrameRate.allCases {
                for codec in NagramiXRoundVideoSettings.Codec.allCases {
                    for level in NagramiXRoundVideoSettings.BitRateLevel.allCases {
                        let base = NagramiXRoundVideoSettings(enabled: true, quality: quality, frameRate: fps,
                                                             codec: codec, bitRate: level.rawValue)
                        NagramiXRoundVideoSettings.update(base)
                        page.showsCinematic = page.shouldShowCinematic(base)
                        for section in [NagramiXRoundQualitySection.quality, .frameRate, .bitRate, .codec, .cinematic] {
                            let single = section != .cinematic
                            precondition(page.tableView(page.table, numberOfRowsInSection: section.rawValue) == (single ? 1 : 2))
                            if single {
                                let beforeTap = NagramiXRoundVideoSettings.current
                                let changes = page.changes
                                page.tableView(page.table, didSelectRowAt: IndexPath(section: section.rawValue, row: 0))
                                precondition(NagramiXRoundVideoSettings.current == beforeTap && page.changes == changes)
                            }
                            if section == .bitRate {
                                let beforeRate = NagramiXRoundVideoSettings.current
                                for other in NagramiXRoundVideoSettings.BitRateLevel.allCases {
                                    page.updateBitRate(other.rawValue)
                                    var target = beforeRate
                                    target.bitRate = other.rawValue
                                    precondition(NagramiXRoundVideoSettings.current == target)
                                    precondition(observer.profile == NagramiXRoundPreviewProfile(target))
                                }
                                NagramiXRoundVideoSettings.update(base)
                                continue
                            }
                            for row in 0..<(section == .quality ? 3 : 2) {
                                NagramiXRoundVideoSettings.update(base)
                                page.showsCinematic = page.shouldShowCinematic(base)
                                var expected = base
                                if section == .quality { expected.quality = NagramiXRoundVideoSettings.Quality.allCases[row] }
                                if section == .frameRate { expected.frameRate = row == 0 ? .standard : .smooth }
                                if section == .codec { expected.codec = row == 0 ? .h264 : .hevc }
                                if section == .cinematic { expected.cinematic = row == 0 && fps == .standard }
                                tap(section, row)
                                precondition(NagramiXRoundVideoSettings.current == expected)
                                let profile = NagramiXRoundPreviewProfile(expected)
                                precondition(observer.profile == profile)
                                precondition(profile.edge == expected.quality.rawValue && profile.fps == expected.frameRate.rawValue)
                                precondition(profile.hevc == (expected.codec == .hevc) && profile.bitRate == level.rawValue)
                                let choices = page.options(section, value: expected)
                                precondition(choices.filter { $0.selected }.count == 1)
                                if section != .cinematic || fps == .standard { precondition(choices[row].selected) }
                            }
                        }
                    }
                }
            }
        }
        let cinema = NagramiXRoundVideoSettings(enabled: true, frameRate: .standard, cinematic: true)
        NagramiXRoundVideoSettings.update(cinema)
        page.showsCinematic = true
        tap(.frameRate, 1)
        precondition(!page.showsCinematic && !NagramiXRoundVideoSettings.current.cinematic && page.table.deleted.last == 4)
        tap(.frameRate, 0)
        precondition(page.showsCinematic && page.table.inserted.last == 4)
        let disabled = NagramiXRoundVideoSettings(enabled: false)
        NagramiXRoundVideoSettings.update(disabled)
        tap(.codec, 1)
        tap(.quality, 2)
        page.updateBitRate(1_300_000)
        tap(.frameRate, 1)
        tap(.cinematic, 0)
        precondition(NagramiXRoundVideoSettings.current == disabled)
        print("Round settings: row selection, 48 stored configurations, cinematic visibility and disabled state passed")
    }
}
