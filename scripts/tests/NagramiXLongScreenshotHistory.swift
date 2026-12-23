// The production job decides which rows to request and when to stop.
// The history reader returns fixture pages. Drawing records the delivered IDs.
typealias ShotRange = NagramiXShotRange<Int>
enum Namespaces { enum Message { static let Cloud = 0 } }
enum Anchor { case upperBound, message(Int) }
struct Entry {
    var index: Int
    var groupingKey: Int?
    var peerId = 1
    var namespace = 0
    var message: Entry { self }
    var id: Entry { self }
    var allowed = true
}
enum NagramiXLongShotBridge { static func allowed(_ item: Entry) -> Bool { item.allowed } }
struct View { var entries: [Entry] }
class Job {
    var start = 2
    var valid = true
    var location = Entry(index: 0)
    var cancelled = false
    var busy = false
    var failed = false
    var complete = false
    var rows = [[Entry]]()
    var range: ShotRange?
    var requested: CGFloat = 0
    var edges: [CGFloat] = []
    var onChange: (() -> Void)?
    var pages: [[Entry]] = []
    var rendered: [[Int]] = []
    var calls = 0
    func fail() { failed = true }
    func read(_ anchor: Anchor, apply: (Job, View) -> Void) {
        calls += 1
        switch anchor {
        case .upperBound:
            precondition(calls == 1)
        case .message(let value):
            precondition(value == (range?.cursor ?? start))
        }
        busy = false
        apply(self, View(entries: pages.removeFirst()))
    }
    func draw(_ group: [Entry]) {
        rendered.append(group.map { $0.index })
        edges.append((edges.last ?? 0) + 32)
        onChange?()
        busy = false
        pump()
    }
    // METHODS
}
@main struct Test {
    static func main() {
        let messages: [Entry] = (0...10).map { Entry(index: $0, groupingKey: (3...5).contains($0) ? 3 : nil) }
        func session() -> Job {
            let j = Job()
            j.pages = [[messages[8]], Array(messages.prefix(7)), Array(messages.suffix(6))]
            return j
        }
        let j = session()
        j.request(32)
        precondition(!j.failed && j.rendered == [[2]] && j.calls == 2)
        j.request(64)
        precondition(!j.failed && j.rendered == [[2], [3, 4, 5]] && j.calls == 2)
        j.request(.greatestFiniteMagnitude)
        precondition(!j.failed && j.complete && j.rendered == [[2], [3, 4, 5], [6], [7], [8]] && j.calls == 3)
        for scenario in 1...4 {
            let x = session()
            switch scenario {
            case 1: x.pages[1][4].allowed = false
            case 2: x.pages[1][5].peerId = 2
            case 3: x.pages[2].removeAll { $0.index == 6 }
            default: x.onChange = { [weak x] in x?.valid = false }
            }
            x.request(.greatestFiniteMagnitude)
            precondition(x.failed && !x.complete)
            precondition(x.rendered == (scenario == 3 ? [[2], [3, 4, 5], [6]] : [[2]]))
        }
        let paused = session()
        paused.onChange = { [weak paused] in paused?.cancelled = true }
        paused.request(.greatestFiniteMagnitude)
        precondition(paused.rendered == [[2]] && !paused.complete)
        print("PASS: actual pump, demand, album, overlapping pages, frozen end, blocked album, peer changes, holes, cancellation")
    }
}
