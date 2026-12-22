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
  $('#caption').textContent = button.getAttribute('aria-label');
  video.play().catch(() => { $('#notice').textContent = 'Cannot play this recording.'; });
});

async function refresh() {
  if (document.hidden || refreshing) return;
  refreshing = true;
  try {
    const response = await fetch(location.pathname + location.search, {signal: AbortSignal.timeout(15000)});
    if (!response.ok) throw Error();
    const next = new DOMParser().parseFromString(await response.text(), 'text/html');
    if (!next.querySelector('main')) throw Error();
    $('#refresh').hidden = true;
    if (document.hidden) return;
    if (!$('video') && next.querySelector('video') && !viewer) location.reload();
    for (const selector of ['header b','h1','.activity','.intro','.trends','.ledger','.filter','.history','.guide','.heading','.groups','#notice']) {
      const old = $(selector), fresh = next.querySelector(selector);
      if (!old || !fresh || old.contains(document.activeElement) || old.closest('details[open]') || old.querySelector('details[open]')) continue;
      if (viewer && ['.heading','#notice'].includes(selector)) continue;
      if (selector === '.groups' && $('video')) {
        for (const b of fresh.querySelectorAll('button')) b.setAttribute('aria-pressed', $('video').src.endsWith('/' + b.dataset.clip));
      }
      if (old.outerHTML !== fresh.outerHTML) old.replaceWith(fresh);
    }
  } catch { $('#refresh').hidden = false; }
  finally { refreshing = false; }
}
setInterval(refresh, 30000);
