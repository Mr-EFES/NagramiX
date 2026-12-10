function beginPiP(youtube, locked) {
    const player = fixture({ blocked: false, hasFrame: false, seedYouTube: youtube });
    player.dispatch({ command: 'probe', request: 'video' });
    const candidate = player.messages.find(message => message.kind === 'candidate' && message.request === 'video');
    check(candidate && player.dispatch({ command: 'enter', request: 'video', video: candidate.video }), 'starts PiP');
    player.flush();
    check(player.messages.some(message => message.kind === 'state' && message.active), 'observes active PiP');
    player.dispatch({ command: 'application', active: !locked });
    return player;
}

function stops(player) {
    return player.messages.filter(message => message.kind === 'state' && !message.active);
}

for (const youtube of [false, true]) {
    for (const locked of [false, true]) {
        const player = beginPiP(youtube, locked);
        const other = player.appendVideo();
        other.ended = true;
        other.media('ended');
        player.video.paused = true;
        player.video.media('pause');
        player.flush();
        check(stops(player).length === 0, 'pause and another video ending keep the selected PiP open');
        player.video.ended = true;
        player.video.media('ended');
        player.flush();
        check(stops(player).length === 1 && stops(player)[0].restore === false, 'natural end closes the selected PiP without restoration');
    }

    const deferred = beginPiP(youtube, true);
    const setPresentationMode = deferred.video.webkitSetPresentationMode;
    deferred.video.webkitSetPresentationMode = () => {};
    deferred.video.ended = true;
    deferred.video.media('ended');
    deferred.flush();
    check(stops(deferred).length === 0, 'a deferred stop preserves the WebKit owner until confirmation');
    deferred.video.webkitSetPresentationMode = setPresentationMode;
    deferred.dispatch({ command: 'application', active: true });
    deferred.flush();
    check(stops(deferred).length === 1 && stops(deferred)[0].restore === false, 'unlock retries a deferred end stop');

    const missedEvent = beginPiP(youtube, true);
    missedEvent.video.ended = true;
    missedEvent.dispatch({ command: 'status', request: 'video' });
    missedEvent.flush();
    check(stops(missedEvent).length === 1, 'reconcile completion without a DOM ended event');
}

const ad = beginPiP(true, true);
ad.video.closest = () => ({});
ad.video.ended = true;
ad.video.media('ended');
ad.dispatch({ command: 'application', active: true });
ad.flush();
check(stops(ad).length === 0, 'an advertisement ending keeps YouTube PiP open');
console.log('WebKit PiP completion checks: ' + checks);
