import Foundation

@main
struct NagramiXAlbumEditorTests {
    static func main() {
        let initial = ["photo-a", "video-b", "photo-c", "photo-d"]
        var draft = NagramiXAlbumDraft(items: initial, selectedId: "video-b", id: { $0 })!
        draft.move(from: 1, to: 3)
        precondition(draft.items == ["photo-a", "photo-c", "photo-d", "video-b"])
        precondition(draft.selectedId == "video-b")
        draft.move(from: 3, to: 0)
        precondition(draft.items == ["video-b", "photo-a", "photo-c", "photo-d"])
        precondition(!draft.replaceSelected(with: "photo-c") && draft.selectedId == "video-b")
        precondition(draft.replaceSelected(with: "video-e"))
        precondition(draft.items == ["video-e", "photo-a", "photo-c", "photo-d"])
        precondition(draft.append(["photo-f", "video-g"]))
        precondition(draft.selectedId == "video-g")
        draft.removeSelected()
        precondition(draft.items == ["video-e", "photo-a", "photo-c", "photo-d", "photo-f"])

        // Use the production send planner with the exact order handed off from the editor.
        let caption = NSAttributedString(string: "Выходные у моря", attributes: [NSAttributedString.Key("TestEntity"): "link"])
        let options = draft.items.map { ChatMediaSendItemOptions(spoiler: $0 == "photo-a") }
        let plan = chatMediaSendPlan(items: options, global: ChatMediaSendGlobalOptions(grouping: true, forcedCaption: caption), makeGroupingKey: { 91 })
        precondition(plan.map { draft.items[$0.index] } == draft.items)
        precondition(plan.allSatisfy { $0.groupingKey == 91 })
        precondition(plan.first?.caption == caption && plan.dropFirst().allSatisfy { $0.caption == nil })
        precondition(plan[1].spoiler)

        // A scheduled send holds the order the user previewed while the gallery can still change.
        let sendOrder = NagramiXAlbumSendOrder(ids: draft.items)
        precondition(sendOrder.matches(plan.map { draft.items[$0.index] }))
        var gallery = draft.items
        gallery.swapAt(0, 1)
        precondition(!sendOrder.matches(gallery.map(Optional.some)))
        gallery = draft.items
        gallery[1] = "different-photo"
        precondition(!sendOrder.matches(gallery.map(Optional.some)))
        precondition(!sendOrder.matches([nil] + draft.items.dropFirst().map(Optional.some)))
        precondition(!sendOrder.matches(draft.items.dropFirst().map(Optional.some)))

        var full = NagramiXAlbumDraft(items: Array(1 ... 10), selectedId: 10, id: { $0 })!
        precondition(!full.append([11]))
        full.move(from: 9, to: 0)
        precondition(full.items == [10, 1, 2, 3, 4, 5, 6, 7, 8, 9])
        var minimum = NagramiXAlbumDraft(items: [2, 1], selectedId: nil, id: { $0 })!
        minimum.removeSelected()
        precondition(minimum.items == [2, 1])
        precondition(NagramiXAlbumDraft(items: [1, 1], selectedId: nil, id: { $0 }) == nil)

        let shuffled = NagramiXAlbumShuffle(previous: initial, shuffled: Array(initial.reversed()))!
        precondition(shuffled.applied == Array(initial.reversed()))
        precondition(shuffled.undoOrder(for: shuffled.applied) == initial)
        precondition(shuffled.undoOrder(for: initial) == nil)
        precondition(shuffled.undoOrder(for: shuffled.applied + ["new-photo"]) == nil)
        precondition(NagramiXAlbumShuffle(previous: initial, shuffled: initial)!.applied ==
                     ["video-b", "photo-c", "photo-d", "photo-a"])
        precondition(NagramiXAlbumShuffle(previous: initial, shuffled: Array(repeating: initial[0], count: initial.count)) == nil)
        precondition(NagramiXAlbumShuffle(previous: [1], shuffled: [1]) == nil)
        let beforeInvalidAdd = draft.items
        precondition(!draft.append(["new-photo", beforeInvalidAdd[0]]) && draft.items == beforeInvalidAdd)

        struct Frame: Equatable {
            let slot: Int
            let media: String
        }
        let published: [Frame] = [.init(slot: 101, media: "a"), .init(slot: 102, media: "b"), .init(slot: 103, media: "c")]
        var preview = NagramiXAlbumDraft(items: published, selectedId: 102, id: \.slot)!
        precondition(preview.replaceSelected(with: .init(slot: 102, media: "replacement"), allowSameID: true))
        let originalSlots = published.map(\.slot)
        precondition(preview.items.map(\.slot) == originalSlots)
        precondition(preview.items.map(\.media) == ["a", "replacement", "c"])
        var edits: [(id: Int, caption: String)] = []
        func submit(current: [Frame]) {
            if let id = nagramiXAlbumReplacementTarget(
                originalSlots: originalSlots, currentSlots: current.map(\.slot), selected: 102,
                originalMedia: published[1].media, currentMedia: current.first(where: { $0.slot == 102 })?.media
            ) {
                edits.append((id, "unchanged caption"))
            }
        }
        submit(current: published.filter { $0.slot != 102 })
        submit(current: preview.items) // Media changed after the editor opened.
        submit(current: Array(published.reversed()))
        precondition(edits.isEmpty)
        submit(current: published)
        precondition(edits.count == 1 && edits[0].id == 102 && edits[0].caption == "unchanged caption")
        verifyPublishedBatch()
        print("Album: draft order, caption and spoiler; published preview, full album save, partial retry and stale edit rejection")
    }

    static func verifyPublishedBatch() {
        let slots = ["1", "2", "3", "4", "5"]
        var edit = NagramiXPublishedAlbumDraft<String>(slots: slots, selectedId: "4", editableIds: Set(slots))!
        edit.showPreview()
        precondition(!edit.isReviewing)
        precondition(!edit.replace("2", with: "wrong-frame"))
        precondition(edit.replace("4", with: "video"))
        edit.select("2")
        precondition(edit.replace("2", with: "photo"))
        let revision = edit.revision
        edit.showPreview()
        precondition(edit.isReviewing && edit.revision == revision)
        precondition(!edit.replace("2", with: "wrong-mode"))
        precondition(edit.pendingIds == ["2", "4"])
        precondition(slots.map { edit.replacements[$0] ?? $0 } == ["1", "photo", "3", "video", "5"])
        edit.resumeEditing()
        edit.showPreview()
        precondition(edit.pendingIds == ["2", "4"])

        var requests: [(String, String)] = []
        var pending: Subscriber<Bool, NoError>?
        var finished = false
        let requestsToSend = edit.pendingIds.map { (id: $0, asset: edit.replacements[$0]!) }
        let batch = nagramiXSaveAlbumFrames(requestsToSend) { id, asset in
            requests.append((id, asset))
            return Signal { subscriber in
                pending = subscriber
                return EmptyDisposable
            }
        }
        precondition(requests.isEmpty)
        let running = batch.startStrict(next: { edit.recordResult(for: $0.id, saved: $0.saved) }, completed: { finished = true })
        precondition(requests.map(\.0) == ["2"])
        pending!.putNext(true)
        precondition(requests.map(\.0) == ["2", "4"] && requests.map(\.1) == ["photo", "video"])
        precondition(edit.savedIds == ["2"] && !finished)
        pending!.putCompletion() // A transport that completes without confirmation is a failure.
        precondition(finished && edit.failedIds == ["4"] && edit.pendingIds == ["4"])
        running.dispose()

        edit.resumeEditing()
        edit.select("2")
        precondition(!edit.canReplace("2") && !edit.replace("2", with: "already-saved"))
        edit.showPreview()
        let retry = edit.pendingIds.map { (id: $0, asset: edit.replacements[$0]!) }
        let retryDisposable = nagramiXSaveAlbumFrames(retry) { id, asset in
            requests.append((id, asset))
            return .single(true)
        }.startStrict(next: { edit.recordResult(for: $0.id, saved: $0.saved) })
        precondition(requests.map(\.0) == ["2", "4", "4"])
        precondition(edit.savedIds == ["2", "4"] && edit.failedIds.isEmpty && edit.pendingIds.isEmpty)
        retryDisposable.dispose()

        var limited = NagramiXPublishedAlbumDraft<String>(slots: slots, selectedId: "4", editableIds: ["2", "4"])!
        precondition(limited.startGuide() && limited.selectedId == "2")
        precondition(limited.replace("2", with: "photo") && limited.selectedId == "4")
        limited.cancelGuide()
        precondition(limited.pendingIds == ["2"] && limited.replaceableIds == ["2", "4"])

        let fullSlots = (1 ... 10).map { String($0) }
        var full = NagramiXPublishedAlbumDraft<String>(slots: fullSlots, selectedId: "10", editableIds: Set(fullSlots))!
        precondition(full.startGuide())
        for id in fullSlots {
            precondition(full.selectedId == id)
            precondition(full.replace(id, with: "new-\(id)"))
        }
        full.showPreview()
        precondition(full.isReviewing && full.pendingIds == fullSlots)
        var submitted: [String] = []
        let fullBatch = full.pendingIds.map { (id: $0, asset: full.replacements[$0]!) }
        let fullDisposable = nagramiXSaveAlbumFrames(fullBatch) { id, asset in
            precondition(asset == "new-\(id)")
            submitted.append(id)
            return .single(id != "3")
        }.startStrict(next: { full.recordResult(for: $0.id, saved: $0.saved) })
        precondition(submitted == fullSlots && full.savedIds.count == 9 && full.pendingIds == ["3"] && full.failedIds == ["3"])
        fullDisposable.dispose()
        let last = full.pendingIds.map { (id: $0, asset: full.replacements[$0]!) }
        let lastDisposable = nagramiXSaveAlbumFrames(last) { id, asset in
            precondition(id == "3" && asset == "new-3")
            return .single(true)
        }.startStrict(next: { full.recordResult(for: $0.id, saved: $0.saved) })
        precondition(full.savedIds == Set(fullSlots) && full.pendingIds.isEmpty && full.failedIds.isEmpty)
        lastDisposable.dispose()
    }
}
