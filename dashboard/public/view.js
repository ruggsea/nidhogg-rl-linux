const $ = selector => document.querySelector(selector);
const screenImage = $('#live');
let viewer, url, refreshing;

function stop(message) {
  viewer?.abort();
  viewer = null;
  screenImage.hidden = true;
  screenImage.removeAttribute('src');
  if (url) URL.revokeObjectURL(url);
  url = null;
  $('#saved').hidden = false;
  $('#mode').textContent = 'Recordings';
  if ($('#watch')) $('#watch').textContent = 'Watch live';
  if (message) $('#notice').textContent = message;
}

// No background encoder. One outstanding request, only while this tab is visible.
async function watch() {
  if (viewer) return stop('Live viewing stopped.');
  if (document.hidden) return;
  $('video')?.pause();
  const session = viewer = new AbortController();
  $('#watch').textContent = 'Stop live';
  $('#notice').textContent = 'Connecting to the game...';
  const until = performance.now() + 180000;
  try {
    while (viewer === session && !document.hidden && performance.now() < until) {
      const next = performance.now() + 165;
      const response = await fetch('/frame', {headers: {'X-Viewer':'1'}, signal: session.signal});
      if (response.ok) {
        const image = await response.blob();
        if (viewer !== session || document.hidden) return;
        if (url) URL.revokeObjectURL(url);
        url = screenImage.src = URL.createObjectURL(image);
        screenImage.hidden = false;
        $('#saved').hidden = true;
        $('#mode').textContent = 'Live game';
        $('#notice').textContent = 'Live viewing stops when you leave this tab.';
      } else if (response.status !== 429) throw Error();
      await new Promise(resolve => setTimeout(resolve, Math.max(10, next - performance.now())));
    }
    if (viewer === session) stop('Live viewing stopped.');
  } catch {
    if (viewer === session) stop('Live game unavailable.');
  }
}

function hide() {
  if (viewer) stop('Live viewing stopped.');
  $('video')?.pause();
}
window.addEventListener('pagehide', hide);
document.addEventListener('visibilitychange', () => document.hidden ? hide() : refresh());

document.addEventListener('click', event => {
  const button = event.target.closest('button');
  if (!button) return;
  if (button.id === 'watch') return watch();
  if (!button.dataset.clip) return;
  if (viewer) stop('Live viewing stopped.');
  const clip = button.dataset.clip;
  const video = $('video');
  for (const b of document.querySelectorAll('[data-clip]')) b.setAttribute('aria-pressed', b === button);
  video.poster = '/poster/' + clip;
  video.src = '/clip/' + clip;
  const [version, result] = button.querySelector('small').textContent.split(' · ');
  $('#caption').textContent = version + ' / ' + button.querySelector('span').textContent + ' · ' + result;
  video.play().catch(() => { $('#notice').textContent = 'Cannot play this recording.'; });
});

// Keep the current clip, keyboard focus and open definitions across updates.
async function refresh() {
  if (location.pathname === '/b') return monitorRefresh();
  if (document.hidden || refreshing || viewer) return;
  refreshing = true;
  try {
    const response = await fetch('/');
    if (!response.ok) throw Error();
    const next = new DOMParser().parseFromString(await response.text(), 'text/html');
    if (!next.querySelector('main')) throw Error();
    $('#refresh').hidden = true;
    if (viewer || document.hidden) return;
    if (!!$('table') !== !!next.querySelector('table') || !!$('video') !== !!next.querySelector('video')) {
      location.reload();
      return;
    }
    for (const name of ['header b', '.intro', 'tbody', '.source', 'ul', '.heading', '#notice', '.playlist', '.guide']) {
      const node = $(name), fresh = next.querySelector(name);
      if (!node || node.contains(document.activeElement)) continue;
      if (name === '.playlist' && $('video') && !$('video').played.length && $('video').paused &&
          !$('video').src.endsWith('/' + fresh.querySelector('button').dataset.clip)) {
        location.reload();
        return;
      }
      if (name === '.playlist' && $('video')) {
        for (const b of fresh.querySelectorAll('button')) b.setAttribute('aria-pressed', $('video').src.endsWith('/' + b.dataset.clip));
      }
      if (node.innerHTML !== fresh.innerHTML) node.replaceWith(fresh);
    }
  } catch { $('#refresh').hidden = false; }
  finally { refreshing = false; }
}
async function monitorRefresh() {
  if (document.hidden || refreshing) return;
  refreshing = true;
  try {
    const response = await fetch('/b', {signal: AbortSignal.timeout(10000)});
    if (!response.ok) throw Error();
    const next = new DOMParser().parseFromString(await response.text(), 'text/html');
    if (!next.querySelector('#brief')) throw Error();
    $('#refresh').hidden = true;
    for (const selector of ['#brief', '#comparison', '.guide', '.heading', '.playlist', '#notice', '.history']) {
      const old = $(selector), fresh = next.querySelector(selector);
      if (!old || !fresh || old.contains(document.activeElement) || old.closest('details[open]')) continue;
      if (viewer && ['.heading', '#notice'].includes(selector)) continue;
      if (selector === '.playlist' && $('video')) {
        for (const b of fresh.querySelectorAll('button')) b.setAttribute('aria-pressed', $('video').src.endsWith('/' + b.dataset.clip));
      }
      if (old.outerHTML !== fresh.outerHTML) old.replaceWith(fresh);
    }
  } catch { $('#refresh').hidden = false; }
  finally { refreshing = false; }
}
setInterval(refresh, 30000);
