// The validator inserts the production connection methods at the marked locations.
#import <Foundation/Foundation.h>
#import <CoreFoundation/CFStream.h>
#import <dispatch/dispatch.h>
#include <assert.h>
#include <fcntl.h>
#include <sys/socket.h>
#include <poll.h>
#include <stdlib.h>
#include <unistd.h>

// Exercise the iOS branches on the host. A socket pair provides real descriptors.
#undef TARGET_OS_IPHONE
#define TARGET_OS_IPHONE 1
#define SOCKET_NULL (-1)
#define LogTrace()
#define LogInfo(...)
#define LogVerbose(...)
#define dispatch_get_current_queue() ((__bridge dispatch_queue_t)dispatch_get_specific(&queueKey))
static char queueKey;
/* SOCKET_FLAGS */
/* SOCKET_CONFIG */

@protocol SocketReadBuffer
- (unsigned long)availableBytes;
- (void)reset;
@end

@interface GCDAsyncSocket : NSObject {
@public
    int connectIndex, flags, config, socket4FD, socket6FD;
    int creates, registers, schedules, opens, sources, reads, writes;
    __unsafe_unretained id delegate;
    id<SocketReadBuffer> preBuffer;
    id currentRead, currentWrite;
    NSMutableArray *readQueue, *writeQueue;
    dispatch_source_t accept4Source, accept6Source, readSource, writeSource;
    CFReadStreamRef readStream;
    CFWriteStreamRef writeStream;
    unsigned long socketFDBytesAvailable;
    dispatch_queue_t socketQueue, delegateQueue;
}
- (id)initWithDelegate:(id)aDelegate delegateQueue:(dispatch_queue_t)dq;
/* STREAM_INIT_DECLARATION */
- (void)didConnect:(int)index;
- (void)doReadEOF;
@end

@protocol MTTcpConnectionInterfaceDelegate
@end

@interface MTGcdAsyncSocketTcpConnectionInterface : NSObject {
@public
    GCDAsyncSocket *_socket;
    id<MTTcpConnectionInterfaceDelegate> _delegate;
    BOOL disconnectInCallback;
    int callbacks, disconnects;
}
- (instancetype)initWithDelegate:(id<MTTcpConnectionInterfaceDelegate>)delegate delegateQueue:(dispatch_queue_t)dq;
- (void)socket:(GCDAsyncSocket *)socket didConnectToHost:(NSString *)host port:(uint16_t)port;
- (void)socketDidCloseReadStream:(GCDAsyncSocket *)socket;
- (void)socketDidDisconnect:(GCDAsyncSocket *)socket withError:(NSError *)error;
@end

@implementation GCDAsyncSocket
- (id)initWithDelegate:(id)aDelegate delegateQueue:(dispatch_queue_t)dq {
    if ((self = [super init])) {
        delegate = aDelegate;
        delegateQueue = dq;
        socketQueue = dispatch_queue_create("test.socket", DISPATCH_QUEUE_SERIAL);
        dispatch_queue_set_specific(socketQueue, &queueKey, (__bridge void *)socketQueue, NULL);
        socket4FD = socket6FD = SOCKET_NULL;
    }
    return self;
}
/* STREAM_INIT */
- (void)endConnectTimeout { connectIndex++; }
- (NSString *)connectedHost { return @"localhost"; }
- (uint16_t)connectedPort { return 443; }
- (BOOL)createReadAndWriteStream { creates++; return YES; }
- (BOOL)registerForStreamCallbacksIncludingReadWrite:(BOOL)readWrite { assert(!readWrite); registers++; return YES; }
- (BOOL)addStreamsToRunLoop { schedules++; return YES; }
- (BOOL)openStreams { opens++; return YES; }
- (NSError *)otherError:(NSString *)message { abort(); }
- (NSError *)connectionClosedError { return [NSError errorWithDomain:@"peer EOF" code:1 userInfo:nil]; }
- (BOOL)usingCFStreamForTLS { return NO; }
- (BOOL)usingSecureTransportForTLS { return NO; }
- (void)flushSSLBuffers { abort(); }
- (void)endCurrentRead { abort(); }
- (void)endCurrentWrite { abort(); }
- (void)suspendReadSource { abort(); }
- (void)removeStreamsFromRunLoop { abort(); }
- (void)resumeReadSource {}
- (void)resumeWriteSource {}
/* CLOSE_WITH_ERROR */
/* READ_EOF */
- (void)setupReadAndWriteSourcesForNewlyConnectedSocket:(int)fd { assert(fd == socket4FD); sources++; }
- (void)maybeDequeueRead { reads++; }
- (void)maybeDequeueWrite { writes++; }
/* DID_CONNECT */
@end

@implementation MTGcdAsyncSocketTcpConnectionInterface
/* TRANSPORT_INIT */
- (void)socket:(GCDAsyncSocket *)socket didConnectToHost:(NSString *)host port:(uint16_t)port {
    assert(host && port == 443);
    callbacks++;
    if (disconnectInCallback) {
        dispatch_sync(socket->socketQueue, ^{ socket->connectIndex++; });
    }
}
- (void)socketDidCloseReadStream:(GCDAsyncSocket *)socket { abort(); }
- (void)socketDidDisconnect:(GCDAsyncSocket *)socket withError:(NSError *)error {
    assert(error.code == 1);
    disconnects++;
}
@end

static void checkConnection(BOOL mtproto, BOOL hasDelegate, BOOL disconnectInCallback) {
    dispatch_queue_t dq = dispatch_queue_create("test.delegate", DISPATCH_QUEUE_SERIAL);
    MTGcdAsyncSocketTcpConnectionInterface *transport =
        [[MTGcdAsyncSocketTcpConnectionInterface alloc] initWithDelegate:nil delegateQueue:hasDelegate ? dq : NULL];
    transport->disconnectInCallback = disconnectInCallback;
    GCDAsyncSocket *socket = mtproto ? transport->_socket :
        [[GCDAsyncSocket alloc] initWithDelegate:hasDelegate ? transport : nil delegateQueue:dq];
    for (int attempt = 1; attempt <= 2; attempt++) {
        int pair[2];
        assert(socketpair(AF_UNIX, SOCK_STREAM, 0, pair) == 0);
        socket->socket4FD = pair[0];
        socket->flags = kSocketStarted;
        dispatch_sync(socket->socketQueue, ^{
            [socket didConnect:socket->connectIndex - 1];  // Ignore a stale completion.
            [socket didConnect:socket->connectIndex];
        });
        dispatch_sync(dq, ^{});
        dispatch_sync(socket->socketQueue, ^{});  // Drain any deferred stream setup.
        int expectedCreates = mtproto ? 0 : attempt;
        int expectedOpens = disconnectInCallback ? 0 : expectedCreates;
        assert(socket->creates == expectedCreates && socket->registers == expectedCreates);
        assert(socket->schedules == expectedOpens && socket->opens == expectedOpens);
        assert(transport->callbacks == (hasDelegate ? attempt : 0));
        assert(socket->sources == attempt && socket->reads == attempt && socket->writes == attempt);
        assert(fcntl(pair[0], F_GETFL) & O_NONBLOCK);
        close(pair[1]);
        char byte;
        assert(recv(pair[0], &byte, 1, 0) == 0);
        dispatch_sync(socket->socketQueue, ^{ [socket doReadEOF]; });
        dispatch_sync(dq, ^{});
        assert(socket->socket4FD == SOCKET_NULL && socket->flags == 0);
        assert(transport->disconnects == (hasDelegate ? attempt : 0));
    }
}

int main(void) {
    @autoreleasepool {
        for (int mtproto = 0; mtproto <= 1; mtproto++) {
            checkConnection(mtproto, NO, NO);
            checkConnection(mtproto, YES, NO);
            checkConnection(mtproto, YES, YES);
        }
    }
    return 0;
}
