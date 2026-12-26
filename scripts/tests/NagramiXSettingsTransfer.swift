import Foundation

private enum TestError: Error { case expectedFailure, failed(String) }

// Archive review uses the production state and matching functions. UIKit values
// and the Telegram notification enum's persistence are outside this fixture.
struct NagramiXTransferComparison { var changed = true }
enum PeerMessageSound: Equatable {
    case none, `default`, bundledModern(id: Int32), bundledClassic(id: Int32), cloud(fileId: Int64)
}

private func check(_ condition: @autoclosure () throws -> Bool, _ message: String) throws {
    guard try condition() else { throw TestError.failed(message) }
}

private func mustFail(_ operation: () throws -> Void) throws {
    do {
        try operation()
    } catch {
        return
    }
    throw TestError.expectedFailure
}

@main
struct NagramiXSettingsTransferTest {
    static func main() throws {
        var phase = "prepare local preferences"
        do {
            try exercise(phase: &phase)
        } catch {
            throw TestError.failed("Transfer fixture [\(phase)]: \(error)")
        }
    }

    private static func exercise(phase: inout String) throws {
        let arguments = CommandLine.arguments
        guard arguments.count == 6 else {
            throw TestError.failed("Expected fixture paths for photo, movie, poster, ringtone and output directory")
        }
        let directory = URL(fileURLWithPath: arguments[5], isDirectory: true)
        let fm = FileManager.default
        let photo = URL(fileURLWithPath: arguments[1])
        let movie = URL(fileURLWithPath: arguments[2])
        let poster = URL(fileURLWithPath: arguments[3])
        let ringtone = URL(fileURLWithPath: arguments[4])
        let files = ["asset-0": photo, "asset-1": movie, "asset-2": poster, "asset-3": ringtone]
        let origin = UserDefaults(suiteName: UUID().uuidString)!
        let destination = UserDefaults(suiteName: UUID().uuidString)!
        let longShot = "nagramix.messages.longScreenshot"
        let screenshotMenu = "nagramix.contextMenu.showScreenshot"
        let hide = "nagramix.messages.hideBlocked"
        let tabs = "nagramix.tabs.order"
        let font = "nagramix.fonts.selection.v1"
        let squareAvatars = "nagramix.interface.squareAvatars"
        let translucentMessages = "nagramix.interface.translucentMessages"
        let glassMessages = "nagramix.interface.glassMessages"
        let removePhotoMetadata = "nagramix.photos.removeMetadata"
        let secret = "nagramix.transcription.credential.userEntry.v1.test"
        origin.set(false, forKey: hide)
        origin.set(false, forKey: longShot)
        origin.set(false, forKey: screenshotMenu)
        origin.set(["chats", "calls", "contacts", "news", "settings"], forKey: tabs)
        origin.set("serif", forKey: font)
        origin.set(true, forKey: squareAvatars)
        origin.set(false, forKey: translucentMessages)
        origin.set(true, forKey: glassMessages)
        origin.set(false, forKey: removePhotoMetadata)
        origin.set(["online": true, "typing": false, "readMode": "local"], forKey: "nagramix.privacy.individual.v2")
        origin.set(2, forKey: "nagramix.downloads.accelerationMode")
        origin.set(Data(#"{"enabled":true,"provider":"apple"}"#.utf8), forKey: "nagramix.translation.configuration.v1")
        origin.set("private credential", forKey: secret)
        destination.set(true, forKey: hide)
        destination.set("system", forKey: font)
        destination.set(false, forKey: squareAvatars)
        destination.set(true, forKey: translucentMessages)
        destination.set("existing credential", forKey: secret)
        destination.set(true, forKey: "nagramix.messages.antiCaps")

        let clean = UserDefaults(suiteName: UUID().uuidString)!
        let initialRows = try NagramiXTransferPreferences.differences(.messages, values: [:], defaults: clean, includeMatches: true)
        for key in ["messages.hideBlocked", "messages.disableVoiceAutoplay", "messages.longScreenshot", "contextMenu.showScreenshot"] {
            try check(initialRows.contains { $0.key == key && $0.current as? Bool == true && !$0.changed },
                      "Fresh-install comparison respects default-on message settings including long screenshots")
        }
        let date = Date(timeIntervalSince1970: 1797424200)
        var manifest = NagramiXTransferManifest(created: date, account: 123456789, sections: [:])
        for section in NagramiXTransferSection.allCases {
            manifest.sections[section.rawValue] = try .init(
                preferences: NagramiXTransferPreferences.snapshot(section, defaults: origin), payload: nil, files: []
            )
        }
        manifest.sections["wallpapers"]?.files = ["asset-0", "asset-1", "asset-2"]
        manifest.sections["notifications"]?.files = ["asset-3"]
        manifest.sections["wallpapers"]?.payload = Data("photo + movie + poster settings".utf8)
        manifest.sections["notifications"]?.payload = Data("ringtone settings".utf8)
        phase = "export and reopen all seven sections"
        let archiveURL = directory.appendingPathComponent(manifest.filename)
        try NagramiXSettingsArchive.write(manifest, files: files, to: archiveURL)
        let archive = try NagramiXSettingsArchive.read(archiveURL)
        try check(archive.manifest.available == Set(NagramiXTransferSection.allCases), "All seven sections must survive")
        try check(archive.manifest.created == date && archive.manifest.account == 123456789, "Archive metadata")
        try check(archiveURL.lastPathComponent == "NagramiX_123456789_161226.zip", "Archive name")
        try check(archive.manifest.settingsCount == 14, "Last copy count")
        for (name, url) in files {
            try check(archive.file(name) == Data(contentsOf: url), "Asset byte-for-byte match: \(name)")
        }

        // Use the real ZIP reader and the file-backed undo history. Recreate
        // the reader from disk so the second instance has no in-memory state.
        let history = NagramiXUndoHistory(account: manifest.account, root: directory)
        let another = NagramiXUndoHistory(account: manifest.account + 1, root: directory)
        let staged = directory.appendingPathComponent("undo-staging.zip")
        let marker = NagramiXUndoReceipt(id: UUID(), account: manifest.account, created: Date(), sections: manifest.available)
        let state = Data("private state".utf8)
        phase = "stage initial undo"
        try history.begin(marker.id)
        try fm.copyItem(at: archiveURL, to: staged)
        try history.stage(marker, archive: staged, state: state)
        try check(history.latest() == nil, "An unfinished import is not offered for undo")
        phase = "publish initial undo"
        try history.publish(marker)
        let relaunched = NagramiXUndoHistory(account: manifest.account, root: directory)
        try check(relaunched.latest() == marker && another.latest() == nil, "Persistent per-account undo")
        try mustFail { _ = try another.read(marker) }
        let (snapshot, guardData) = try relaunched.read(marker)
        try check(guardData == state && snapshot.manifest.available == manifest.available, "All seven sections in history")
        for (name, url) in files {
            try check(snapshot.file(name) == Data(contentsOf: url), "Undo asset: \(name)")
        }
        let bad = NagramiXUndoReceipt(id: UUID(), account: manifest.account, created: date, sections: [.messages])
        phase = "reject inconsistent undo"
        try history.begin(bad.id)
        try fm.copyItem(at: archiveURL, to: staged)
        try mustFail { try history.stage(bad, archive: staged, state: state) }
        try mustFail { try history.publish(bad) }
        try check(history.latest() == marker, "Failed import preserves the previous generation")
        try fm.removeItem(at: staged)
        var partialManifest = manifest
        partialManifest.sections = partialManifest.sections.filter { $0.key == "messages" }
        phase = "stage a smaller ZIP at the same path"
        try NagramiXSettingsArchive.write(partialManifest, files: [:], to: staged)
        // Model a document provider replacing a ZIP without a run-loop turn.
        // Reusing the URL must not pin the previous file's size on Darwin.
        var cachedURL = staged
        let actualSize = try Data(contentsOf: staged).count
        try check(actualSize != archive.size, "Replacement must have a different size")
        cachedURL.setTemporaryResourceValue(archive.size, forKey: .fileSizeKey)
        let replacement = try NagramiXSettingsArchive.read(cachedURL)
        try check(replacement.size == actualSize && replacement.manifest.available == [.messages],
                  "A replacement ZIP is validated against fresh metadata")
        let newer = NagramiXUndoReceipt(id: UUID(), account: manifest.account, created: date, sections: [.messages])
        try history.begin(newer.id)
        try history.stage(newer, archive: staged, state: state)
        try check(history.latest() == marker, "Staging does not displace a successful import")
        phase = "publish replacement undo"
        try history.publish(newer)
        try mustFail { _ = try history.read(marker) }
        try mustFail { try history.consume(marker) }
        try check(!fm.fileExists(atPath: history.directory(marker.id).path), "Replaced generation removed")
        try check(history.read(newer).0.manifest.available == [.messages], "Only imported sections saved")
        try history.consume(newer)
        try mustFail { try history.consume(newer) }
        try check(history.latest() == nil && fm.fileExists(atPath: archiveURL.path), "One-shot undo keeps user ZIP")
        phase = "undo local preferences"
        let sandbox = UserDefaults(suiteName: UUID().uuidString)!
        sandbox.set(false, forKey: squareAvatars)
        sandbox.set("old", forKey: font)
        let before = try NagramiXTransferPreferences.snapshot(.appearance, defaults: sandbox)
        let applied = try NagramiXTransferPreferences.snapshot(.appearance, defaults: origin)
        NagramiXTransferPreferences.apply(try NagramiXTransferPreferences.prepare(.appearance, values: applied), defaults: sandbox)
        sandbox.set("manual", forKey: font)
        let safe = try NagramiXTransferPreferences.undoKeys(.appearance, before: before, applied: applied, defaults: sandbox)
        try check(safe.contains(squareAvatars) && safe.contains(glassMessages) && !safe.contains(font), "Keep a hand-edited font")
        let rows = try NagramiXTransferPreferences.differences(.appearance, values: before, defaults: sandbox, only: safe)
        try check(!rows.contains { $0.key == "fonts.selection.v1" }, "Manual change absent from undo preview")
        sandbox.set(false, forKey: glassMessages)
        let revised = try NagramiXTransferPreferences.undoKeys(.appearance, before: before, applied: applied, defaults: sandbox)
        try check(!safe.isSubset(of: revised) && revised == [squareAvatars], "Recheck edits and protect coupled modes")
        let previous = try NagramiXTransferPreferences.prepare(.appearance, values: before)
        NagramiXTransferPreferences.apply(previous.filter { revised.contains($0.key) }, defaults: sandbox)
        try check(sandbox.object(forKey: squareAvatars) as? Bool == false && sandbox.string(forKey: font) == "manual",
                  "Explicit OFF and manual values survive")
        let pristine = UserDefaults(suiteName: UUID().uuidString)!
        phase = "undo explicit message switches"
        let messageValues = try NagramiXTransferPreferences.snapshot(.messages, defaults: origin)
        NagramiXTransferPreferences.apply(try NagramiXTransferPreferences.prepare(.messages, values: messageValues), defaults: pristine)
        let absentKeys = try NagramiXTransferPreferences.undoKeys(.messages, before: [:], applied: messageValues, defaults: pristine)
        try check(absentKeys == [hide, longShot, screenshotMenu], "Absent keys differ from stored false")
        NagramiXTransferPreferences.apply(try NagramiXTransferPreferences.prepare(.messages, values: [:]).filter { absentKeys.contains($0.key) }, defaults: pristine)
        try check(pristine.object(forKey: hide) == nil && pristine.object(forKey: longShot) == nil
                  && pristine.object(forKey: screenshotMenu) == nil, "Undo restores key absence")
        print("Undo: persistent 7-section ZIP, partial replacement, account isolation, stale generation, manual edits, media and one-shot consumption passed")


        // Reinstall the movie and poster through the production wallpaper storage path.
        let staging = directory.appendingPathComponent("wallpaper-staging", isDirectory: true)
        try fm.createDirectory(at: staging, withIntermediateDirectories: false)
        phase = "import video wallpaper"
        let video = NagramiXChatVideoWallpaper(blurred: true, dimming: 0.35)
        try archive.writeFile("asset-1", to: video.file(in: staging))
        try archive.file("asset-2").write(to: video.poster(in: staging))
        try NagramiXChatWallpaperSettings.restoreBackup(enabled: false, video: video, staging: staging, in: destination)
        let restored = NagramiXChatWallpaperSettings.configuration(in: destination)
        let restoredDirectory = NagramiXChatWallpaperSettings.directory(for: video)
        try check(!restored.enabled && restored.video == video, "Disabled wallpaper must retain its file and settings")
        try check(Data(contentsOf: video.file(in: restoredDirectory)) == Data(contentsOf: movie), "Restored movie")
        try check(Data(contentsOf: video.poster(in: restoredDirectory)) == Data(contentsOf: poster), "Restored poster")
        let media = NagramiXTransferImportFiles(archive: archive)
        try check(nagramiXTransferVideoMatches(movie: video.file(in: restoredDirectory), poster: video.poster(in: restoredDirectory),
                                               copiedMovie: "asset-1", copiedPoster: "asset-2", media: media),
                  "Reopening the same ZIP recognises the restored video even with a new storage directory")
        try check(!nagramiXTransferVideoMatches(movie: video.file(in: restoredDirectory), poster: photo,
                                                copiedMovie: "asset-1", copiedPoster: "asset-2", media: media),
                  "Different poster stays a change")
        try check(nagramiXTransferComparableSound(.default) == defaultCloudPeerNotificationSound,
                  "Default and concrete built-in sound compare equal")
        try check(nagramiXTransferComparableSound(.bundledModern(id: 0)) == .cloud(fileId: 5078299559046677208),
                  "Legacy and cloud representations of one built-in sound compare equal")
        let sameRingtone = try media.matches("asset-3", bytes: Data(contentsOf: ringtone), section: .notifications, limit: 2 * 1024 * 1024)
        let differentRingtone = try media.matches("asset-3", bytes: Data(contentsOf: photo), section: .notifications, limit: 2 * 1024 * 1024)
        let mappedRingtone = nagramiXTransferComparableSound(.cloud(fileId: 81), remap: sameRingtone ? [81: 91] : [:])
        try check(mappedRingtone == .cloud(fileId: 91) && !differentRingtone,
                  "A re-uploaded ringtone matches by audio bytes. Different contents stay different")
        let missing = NagramiXChatVideoWallpaper()
        try mustFail { try NagramiXChatWallpaperSettings.restoreBackup(enabled: true, video: missing, staging: staging, in: destination) }
        try check(NagramiXChatWallpaperSettings.configuration(in: destination) == restored, "Missing movie cannot change settings")
        try NagramiXChatWallpaperSettings.restoreBackup(enabled: true, video: nil, staging: nil, in: destination)
        try check(!fm.fileExists(atPath: restoredDirectory.path), "Replaced video must be removed")

        phase = "preview preferences"
        let messageDifferences = try NagramiXTransferPreferences.differences(
            .messages, values: archive.manifest.sections["messages"]!.preferences, defaults: destination
        )
        try check(messageDifferences.contains {
            $0.key == "messages.hideBlocked" && ($0.current as? Bool) == true && ($0.archived as? Bool) == false
        }, "Preview shows both sides of an explicit toggle change")
        try check(messageDifferences.contains {
            $0.key == "contextMenu.showScreenshot" && $0.current as? Bool == true && $0.archived as? Bool == false
        }, "Preview shows the separate screenshot menu preference")
        try check(messageDifferences.contains {
            $0.key == "messages.antiCaps" && ($0.current as? Bool) == true && $0.archived == nil
        }, "Preview distinguishes the backup default from an explicit value")
        try check(destination.bool(forKey: hide), "Reading a preview leaves existing preferences intact")
        let privacy = try NagramiXTransferPreferences.differences(
            .privacy, values: archive.manifest.sections["privacy"]!.preferences, defaults: destination
        )
        try check(privacy.contains { $0.key == "privacy.individual.v2.online" && ($0.archived as? Bool) == true },
                  "Preview expands individual preferences from a compound setting")

        var previews: [NagramiXTransferSection: NagramiXTransferSectionPreview] = [:]
        for section in NagramiXTransferSection.allCases {
            let preferences = archive.manifest.sections[section.rawValue]!.preferences
            let values = try NagramiXTransferPreferences.differences(section, values: preferences, defaults: destination)
            previews[section] = .comparison(values.map { _ in NagramiXTransferComparison() })
        }
        previews[.wallpapers] = .comparison([NagramiXTransferComparison()])
        previews[.notifications] = .comparison([NagramiXTransferComparison()])
        var review = NagramiXTransferReview(available: archive.manifest.available, sections: previews)
        let allSections = Set(NagramiXTransferSection.allCases)
        try check(Set(review.changed) == allSections && review.unchanged.isEmpty && review.selected == allSections,
                  "Each changed section has its own initially selected comparison")
        for section in NagramiXTransferSection.allCases {
            review.toggleExpanded(section)
            try check(review.expanded == section && review.selected == allSections,
                      "Opening another section replaces the single expanded comparison without changing selection")
        }
        review.toggleExpanded(.other)
        try check(review.expanded == nil, "Tapping the open row closes it")
        for section in NagramiXTransferSection.allCases where section != .messages {
            review.toggleSelection(section)
        }
        try check(review.selected == [.messages] && review.expanded == nil, "Checks select sections independently of expansion")
        var messageOnly = archive.manifest
        messageOnly.sections["appearance"]?.preferences = [font: Data([0])]
        phase = "import messages only"
        let messages = try NagramiXTransferPreferences.prepareSelection(review.selected, manifest: messageOnly)
        try check(messages[font] == nil, "An excluded section is neither decoded nor applied")
        try mustFail { _ = try NagramiXTransferPreferences.prepareSelection([], manifest: messageOnly) }
        try mustFail { _ = try NagramiXTransferPreferences.prepareSelection([.messages, .appearance], manifest: messageOnly) }
        NagramiXTransferPreferences.apply(messages, defaults: destination)
        try check(destination.object(forKey: longShot) as? Bool == false, "Restore explicit long screenshot OFF")
        try check(destination.object(forKey: screenshotMenu) as? Bool == false, "Restore explicit screenshot menu OFF")
        try check(destination.object(forKey: hide) as? Bool == false, "Restore explicit off")
        try check(destination.object(forKey: "nagramix.messages.antiCaps") == nil, "Restore the source default")
        try check(destination.string(forKey: font) == "system", "Unselected appearance stays intact")
        try check(!destination.bool(forKey: squareAvatars), "Message-only import preserves avatar shape")
        try check(destination.bool(forKey: translucentMessages), "Message-only import preserves bubble translucency")
        try check(!destination.bool(forKey: glassMessages), "Message-only import keeps glass off")
        try check(destination.object(forKey: removePhotoMetadata) == nil, "Message-only import leaves photo privacy at its default")
        for section in NagramiXTransferSection.allCases {
            let values = try NagramiXTransferPreferences.prepare(section, values: archive.manifest.sections[section.rawValue]!.preferences)
            NagramiXTransferPreferences.apply(values, defaults: destination)
            let preferences = archive.manifest.sections[section.rawValue]!.preferences
            let changes = try NagramiXTransferPreferences.differences(section, values: preferences, defaults: destination)
            try check(changes.isEmpty, "Reopening the same ZIP shows matching preferences in \(section.rawValue)")
            let rows = try NagramiXTransferPreferences.differences(section, values: preferences, defaults: destination, includeMatches: true)
            try check(rows.allSatisfy { !$0.changed }, "Equal preference values stay visible without becoming changes")
            if section == .messages { try check(rows.contains { $0.key == "messages.hideBlocked" }, "Matching toggle displayed") }
            previews[section] = .comparison([NagramiXTransferComparison(changed: false)])
        }
        var repeated = NagramiXTransferReview(available: archive.manifest.available, sections: previews)
        try check(Set(repeated.unchanged) == allSections && repeated.allMatch, "A repeated ZIP is fully matched")
        for section in NagramiXTransferSection.allCases {
            repeated.toggleSelection(section)
            repeated.toggleExpanded(section)
            try check(repeated.expanded == section && repeated.selected.isEmpty, "Unchanged sections open read-only")
            repeated.toggleExpanded(section)
            try check(repeated.expanded == nil, "Unchanged sections close independently")
        }
        previews[.notifications] = .unavailable
        previews[.messages] = .comparison([NagramiXTransferComparison()])
        previews[.appearance] = .comparison([NagramiXTransferComparison()])
        var partial = NagramiXTransferReview(available: archive.manifest.available, sections: previews)
        partial.toggleSelection(.notifications)
        partial.toggleSelection(.messages)
        partial.toggleExpanded(.wallpapers)
        try check(partial.unavailable == [.notifications] && partial.selected == [.appearance] && !partial.allMatch,
                  "Only verified changes can be selected")
        previews[.notifications] = .comparison([NagramiXTransferComparison()])
        let retry = NagramiXTransferReview(available: archive.manifest.available, sections: previews, preserving: partial)
        try check(retry.expanded == .wallpapers && retry.selected == [.appearance] && retry.unavailable.isEmpty,
                  "Retry preserves user choices and does not silently select a newly compared section")
        let subsets = directory.appendingPathComponent("partial.zip")
        let ordered = NagramiXTransferSection.allCases
        for mask in 1..<(1 << ordered.count) {
            phase = "ZIP subset \(mask)"
            var subset = manifest
            let chosen = Set(ordered.indices.filter { (mask & (1 << $0)) != 0 }.map { ordered[$0] })
            subset.sections = manifest.sections.filter { key, _ in chosen.contains(NagramiXTransferSection(rawValue: key)!) }
            let assets = Set(subset.sections.values.flatMap { $0.files })
            try NagramiXSettingsArchive.write(subset, files: files.filter { assets.contains($0.key) }, to: subsets)
            let reopened = try NagramiXSettingsArchive.read(subsets)
            try check(reopened.manifest.available == chosen, "Partial export includes exactly the requested sections")
            let visible = NagramiXTransferReview(available: reopened.manifest.available, sections: previews)
            try check(Set(visible.changed + visible.unchanged) == chosen, "Only sections present in the ZIP can appear")
            let values = try NagramiXTransferPreferences.prepareSelection(chosen, manifest: manifest)
            try check(values.keys.contains(longShot) == chosen.contains(.messages)
                      && values.keys.contains(screenshotMenu) == chosen.contains(.messages)
                      && values.keys.contains(hide) == chosen.contains(.messages) && values.keys.contains(font) == chosen.contains(.appearance)
                      && values.keys.contains(tabs) == chosen.contains(.tabs) && values.keys.contains(removePhotoMetadata) == chosen.contains(.other)
                      && values.keys.contains("nagramix.privacy.individual.v2") == chosen.contains(.privacy),
                      "Selection gates all five local preference groups")
            try FileManager.default.removeItem(at: subsets)
        }
        print("127 ZIP subsets, 7 read-only expansions and comparison retry passed")
        try check(destination.string(forKey: font) == "serif", "Restore selected appearance")
        try check(destination.bool(forKey: squareAvatars), "Restore square avatars from appearance")
        try check(destination.bool(forKey: glassMessages) && !destination.bool(forKey: translucentMessages), "Restore only glass from appearance")
        try check(destination.object(forKey: removePhotoMetadata) as? Bool == false, "Restore explicit photo metadata opt-out")
        let enabled = try PropertyListSerialization.data(fromPropertyList: [true], format: .binary, options: 0)
        phase = "import legacy preferences"
        let legacy = try NagramiXTransferPreferences.prepare(.appearance, values: [translucentMessages: enabled])
        NagramiXTransferPreferences.apply(legacy, defaults: destination)
        try check(destination.bool(forKey: translucentMessages) && destination.object(forKey: glassMessages) == nil,
                  "A legacy appearance backup turns glass off and restores translucency")
        let conflicting = try NagramiXTransferPreferences.prepare(.appearance, values: [translucentMessages: enabled, glassMessages: enabled])
        NagramiXTransferPreferences.apply(conflicting, defaults: destination)
        try check(destination.bool(forKey: glassMessages) && !destination.bool(forKey: translucentMessages), "A conflicting appearance backup restores only glass")
        try check(destination.stringArray(forKey: tabs) == origin.stringArray(forKey: tabs), "Restore tab order")
        try check(destination.string(forKey: secret) == "existing credential", "Credentials must stay intact")
        try check(destination.dictionary(forKey: "nagramix.privacy.individual.v2")?["online"] as? Bool == true, "Restore privacy preferences")
        try check(destination.integer(forKey: "nagramix.downloads.accelerationMode") == 2, "Restore other preferences")
        try check(destination.data(forKey: "nagramix.translation.configuration.v1") == origin.data(forKey: "nagramix.translation.configuration.v1"), "Restore structured settings")
        try check(archive.manifest.sections["wallpapers"]?.payload == manifest.sections["wallpapers"]?.payload, "Wallpaper settings stay associated with assets")
        try check(archive.manifest.sections["notifications"]?.payload == manifest.sections["notifications"]?.payload, "Ringtone settings stay associated with assets")
        try mustFail { _ = try NagramiXTransferPreferences.prepare(.other, values: [secret: Data()]) }

        let damaged = directory.appendingPathComponent("damaged.zip")
        phase = "reject damaged archives"
        var data = try Data(contentsOf: archiveURL)
        data[60] ^= 0x80
        try data.write(to: damaged)
        try mustFail { _ = try NagramiXSettingsArchive.read(damaged) }
        try Data(data.prefix(80)).write(to: damaged)
        try mustFail { _ = try NagramiXSettingsArchive.read(damaged) }
        try mustFail { _ = try archive.file("asset-0", limit: 1) }

        let invalid = directory.appendingPathComponent("invalid.zip")
        manifest.sections["notifications"]?.files = ["../outside"]
        try mustFail { try NagramiXSettingsArchive.write(manifest, files: files, to: invalid) }
        manifest.sections["notifications"]?.files = ["asset-3"]
        manifest.version = NagramiXTransferManifest.stockWallpaperVersion + 1
        try mustFail { try NagramiXSettingsArchive.write(manifest, files: files, to: invalid) }

        print("PASS: seven sections, independent selection, photo/movie/poster/ringtone bytes, native video storage, metadata and invalid archives")
    }
}
