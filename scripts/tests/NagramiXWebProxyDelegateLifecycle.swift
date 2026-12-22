import Foundation

// Host adapters for the Objective-C protocol and the transport outside the connection.
public protocol MTTcpConnectionInterface {}
public protocol WebProxyStreamEndpoint: AnyObject {}
public typealias NSErrorPointer = UnsafeMutablePointer<NSError?>?
public struct MTNetworkUsageCalculationInfo {}

public protocol MTTcpConnectionInterfaceDelegate: AnyObject {
    func connectionInterfaceDidConnect()
    func connectionInterfaceDidReadPartialData(ofLength length: UInt, tag: Int)
    func connectionInterfaceDidRead(_ data: Data, withTag tag: Int, networkType: Int32)
    func connectionInterfaceDidDisconnectWithError(_ error: Error?)
}

final class WebProxyTransport {
    func open(_ connection: WebProxyConnectionInterface, timeout: TimeInterval) {}
    func write(_ connection: WebProxyConnectionInterface, data: Data) {}
    func read(_ connection: WebProxyConnectionInterface, length: Int, timeout: TimeInterval, tag: Int) {}
    func close(_ connection: WebProxyStreamEndpoint) {}
}

// NATIVE_CONNECTION

private enum ConnectionError: Error { case disconnected }

private final class Delegate: MTTcpConnectionInterfaceDelegate {
    enum Event: Equatable { case connected, partial(UInt, Int), read(Data, Int), disconnected(Bool) }
    let queue: DispatchQueue
    var events: [Event] = []
    var onConnect: (() -> Void)?

    init(queue: DispatchQueue) { self.queue = queue }

    private func append(_ event: Event) {
        dispatchPrecondition(condition: .onQueue(self.queue))
        self.events.append(event)
    }

    func connectionInterfaceDidConnect() {
        self.append(.connected)
        self.onConnect?()
    }

    func connectionInterfaceDidReadPartialData(ofLength length: UInt, tag: Int) {
        self.append(.partial(length, tag))
    }

    func connectionInterfaceDidRead(_ data: Data, withTag tag: Int, networkType: Int32) {
        self.append(.read(data, tag))
    }

    func connectionInterfaceDidDisconnectWithError(_ error: Error?) {
        self.append(.disconnected(error is ConnectionError))
    }
}

private struct WeakDelegate {
    weak var value: Delegate?
}

@main
struct WebProxyDelegateLifecycle {
    static func main() {
        let transport = WebProxyTransport()
        let transportQueue = DispatchQueue(label: "test.web-proxy.transport")
        let delegateQueue = DispatchQueue(label: "test.web-proxy.delegate")
        let data = Data([1, 2, 3])

        func connection(_ delegate: Delegate) -> WebProxyConnectionInterface {
            return WebProxyConnectionInterface(transport: transport, delegate: delegate, delegateQueue: delegateQueue)
        }

        func end(_ connection: WebProxyConnectionInterface) {
            transportQueue.sync {
                connection.transportDidOpen()
                _ = connection.enqueueRead(length: data.count, tag: 4)
                precondition(connection.enqueueIncoming(data) == data.count)
                connection.transportDidClose(error: ConnectionError.disconnected)
                connection.transportDidClose(error: nil)
                connection.transportDidOpen()
            }
        }

        let first = Delegate(queue: delegateQueue)
        end(connection(first))
        delegateQueue.sync {
            precondition(first.events == [.connected, .partial(3, 4), .read(data, 4), .disconnected(true)])
        }

        // The delegate queue owns teardown while transport can enqueue callbacks concurrently.
        let resetting = Delegate(queue: delegateQueue)
        let resettingConnection = connection(resetting)
        let ready = DispatchSemaphore(value: 0)
        let finishReset = DispatchSemaphore(value: 0)
        delegateQueue.async {
            ready.signal()
            precondition(finishReset.wait(timeout: .now() + 10) == .success)
            resettingConnection.resetDelegate()
        }
        precondition(ready.wait(timeout: .now() + 10) == .success)
        end(resettingConnection)
        finishReset.signal()
        delegateQueue.sync {
            precondition(resetting.events.isEmpty, "queued callbacks survived delegate reset")
        }

        // A callback can synchronously initiate teardown and cancel events queued behind it.
        let reentrant = Delegate(queue: delegateQueue)
        let reentrantConnection = connection(reentrant)
        reentrant.onConnect = { reentrantConnection.resetDelegate() }
        end(reentrantConnection)
        delegateQueue.sync {
            precondition(reentrant.events == [.connected])
        }

        var transient: Delegate? = Delegate(queue: delegateQueue)
        let weakDelegate = WeakDelegate(value: transient)
        let transientConnection = connection(transient!)
        delegateQueue.suspend()
        end(transientConnection)
        transient = nil
        precondition(weakDelegate.value == nil, "pending callbacks retained the delegate")
        delegateQueue.resume()
        delegateQueue.sync {}
        print("PASS WebProxy delegate ordering, queued reset, reentrant reset, and weak lifetime")
    }
}
