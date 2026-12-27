@main private enum RoundCardRows {
    static func main() {
        defer { fixtureDefaults.removePersistentDomain(forName: fixtureSuite) }
        let page = Page()
        func tap(_ section: NagramiXRoundQualitySection, _ row: Int) {
            page.tableView(page.table, didSelectRowAt: IndexPath(section: section.rawValue, row: row))
        }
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
                            let single = section == .quality || section == .bitRate
                            precondition(page.tableView(page.table, numberOfRowsInSection: section.rawValue) == (single ? 1 : 2))
                            if single {
                                let beforeTap = NagramiXRoundVideoSettings.current
                                let changes = page.changes
                                tap(section, 0)
                                precondition(NagramiXRoundVideoSettings.current == beforeTap && page.changes == changes)
                                continue
                            }
                            for row in 0...1 {
                                NagramiXRoundVideoSettings.update(base)
                                page.showsCinematic = page.shouldShowCinematic(base)
                                var expected = base
                                if section == .frameRate { expected.frameRate = row == 0 ? .standard : .smooth }
                                if section == .codec { expected.codec = row == 0 ? .h264 : .hevc }
                                if section == .cinematic { expected.cinematic = row == 0 && fps == .standard }
                                tap(section, row)
                                precondition(NagramiXRoundVideoSettings.current == expected)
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
        tap(.frameRate, 1)
        tap(.cinematic, 0)
        precondition(NagramiXRoundVideoSettings.current == disabled)
        print("Round settings: row selection, 48 stored configurations, cinematic visibility and disabled state passed")
    }
}
