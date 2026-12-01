// The validator inserts the four capture lists from the current edit handler.
private final class Pending {
    var confirm: (() -> Void)?
    var fullPost: (() -> Void)?
    var opened = 0

    func accept() {
        confirm?()
        confirm = nil
    }
}

private final class Controller {
    let pending: Pending
    init(_ pending: Pending) { self.pending = pending }

    func prepare(needsFullPost: Bool) {
        let setup = { /* SETUP */ in
            guard let strongSelf = self else { return }
            strongSelf.pending.confirm = { /* ALERT */ in
                let open = { /* OPEN */ in
                    guard let strongSelf else { return }
                    strongSelf.pending.opened += 1
                }
                if needsFullPost {
                    strongSelf.pending.fullPost = { /* FULL */ in
                        guard let strongSelf else { return }
                        strongSelf.pending.fullPost = nil
                        open()
                    }
                } else {
                    open()
                }
            }
        }
        setup()
    }
}

@main private struct EditCallbackCapture {
    static func main() {
        let ready = Pending()
        var controller: Controller? = Controller(ready)
        let held = { [weak controller] in controller }
        controller!.prepare(needsFullPost: false)
        controller = nil
        precondition(held() != nil)
        ready.accept()
        precondition(ready.opened == 1 && held() == nil)

        let loading = Pending()
        controller = Controller(loading)
        controller!.prepare(needsFullPost: true)
        loading.accept()
        precondition(loading.opened == 0)
        loading.fullPost?()
        precondition(loading.opened == 1)

        controller!.prepare(needsFullPost: true)
        loading.accept()
        let closed = { [weak controller] in controller }
        controller = nil
        precondition(closed() == nil)
        loading.fullPost?()
        precondition(loading.opened == 1)
        print("Verified alert lifetime, opening a full post and closing the chat during a fetch.")
    }
}
