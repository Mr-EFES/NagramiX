const assert = require('node:assert/strict');
const {createWatchPage} = require('./youtube_watch_page_host.cjs');

const source = process.argv[2];
function panel(selector, action) {
    return {selector, textContent: 'Playback unavailable', closest: () => null, getClientRects: () => [{}],
        querySelectorAll: () => action ? [action] : []};
}
const href = new URL('https://accounts.google.com/ServiceLogin');
const signIn = {protocol: href.protocol, hostname: href.hostname, pathname: href.pathname,
    textContent: 'Anmelden', getClientRects: () => [{}]};
const button = {textContent: 'Войти', getClientRects: () => [{}]};
for (const [renderer, action, expect] of [
    ['yt-player-error-message-renderer', signIn, 'signInRequired'],
    ['yt-player-error-message-view-model', button, 'signInRequired'],
    ['ytd-enforcement-message-view-model', null, 'pageError'],
]) {
    const page = createWatchPage(source);
    page.replace(null);
    const hidden = panel('.ytp-error-content-wrap');
    hidden.getClientRects = () => [];
    const suggestion = panel(renderer, button);
    suggestion.closest = () => ({id: 'related'});
    const blocked = panel(renderer, action);
    page.setErrorPanels([hidden, suggestion]);
    page.observe();
    const results = () => page.events.filter(e => ['signInRequired', 'pageError'].includes(e.event)).map(e => e.event);
    assert.deepEqual(results(), []);
    page.setErrorPanels([hidden, suggestion, blocked]);
    page.observe();
    page.observe();
    assert.deepEqual(results(), [expect]);
}
console.log('Watch-page sign-in and generic errors detected without a video; hidden panels and recommendations ignored');
