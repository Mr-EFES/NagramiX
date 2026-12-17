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
        print("Album: draft order, group, caption and spoiler; one published edit and stale edit rejection")
    }
}
