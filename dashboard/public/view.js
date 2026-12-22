const $ = selector => document.querySelector(selector);
const screenImage = $('#live');
let viewer, url, refreshing, selectedCamera;
function notice(text) {
  $('#notice').hidden = !text;
  $('#notice').textContent = text;
}
function recording(button, play) {
  const video = $('video');
  if (!video || !button) return;
  for (const b of document.querySelectorAll('[data-clip]')) b.setAttribute('aria-pressed', b === button);
  video.poster = '/poster/' + button.dataset.clip;
  video.src = '/clip/' + button.dataset.clip;
  $('#caption').textContent = button.getAttribute('aria-label');
  if (play) video.play().catch(() => notice('Cannot play this recording.'));
}
function stop(message) {
  viewer?.abort();
  viewer = null;
  screenImage.hidden = true;
  screenImage.removeAttribute('src');
  if (url) URL.revokeObjectURL(url);
  url = null;
  $('#saved').hidden = false;
  if (selectedCamera) {
    const button = selectedCamera.querySelector('button');
    button.textContent = 'Watch live';
    button.removeAttribute('aria-pressed');
    button.setAttribute('aria-label', 'Watch live: ' + selectedCamera.dataset.name);
    const saved = $('[data-clip^="' + selectedCamera.dataset.clipRun + '/"]');
    if (saved) recording(saved, false);
    selectedCamera = null;
  }
  notice(message);
}

async function watch(camera, change=false) {
  if (viewer && camera === selectedCamera && !change) return stop('');
  if (viewer) stop('');
  if (document.hidden) return;
  $('video')?.pause();
  const session = viewer = new AbortController();
  selectedCamera = camera;
  const game = camera.querySelector('select').value;
  const button = camera.querySelector('button');
  button.textContent = 'Stop live';
  button.setAttribute('aria-label', 'Stop live: ' + camera.dataset.name);
  button.setAttribute('aria-pressed','true');
  notice('Connecting to the game...');
  const until = performance.now() + 180000;
  try {
    while (viewer === session && !document.hidden && performance.now() < until) {
      const next = performance.now() + 165;
      const response = await fetch('/frame', {headers: {'X-Viewer':game}, signal: session.signal});
      if (response.ok) {
        const image = await response.blob();
        if (viewer !== session || document.hidden) return;
        if (url) URL.revokeObjectURL(url);
        url = screenImage.src = URL.createObjectURL(image);
        screenImage.hidden = false;
        $('#saved').hidden = true;
        const match = response.headers.get('X-Match');
        const label = camera.dataset.name + ' · Game ' + game + ' · ' + (match ? 'Match ' + match : 'Match not confirmed') + ' · live';
        if ($('#notice').textContent !== label) notice(label);
      } else if (response.status !== 429) throw Error();
      await new Promise(resolve => setTimeout(resolve, Math.max(10, next - performance.now())));
    }
    if (viewer === session) stop('Live viewing stopped.');
  } catch {
    if (viewer === session) stop('Live game unavailable.');
  }
}

function hide() {
  if (viewer) stop('');
  $('video')?.pause();
}
window.addEventListener('pagehide', hide);
document.addEventListener('visibilitychange', () => document.hidden ? hide() : refresh());

document.addEventListener('click', event => {
  const button = event.target.closest('button');
  if (!button) return;
  if (button.matches('.watch')) return watch(button.closest('.camera'));
  if (!button.dataset.clip) return;
  if (viewer) stop('');
  notice('');
  recording(button, true);
});
document.addEventListener('change', event => {
  const camera = event.target.closest('.camera');
  if (camera && camera === selectedCamera) watch(camera, true);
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
    const runs = doc => [...doc.querySelectorAll('[data-strip]')].map(e => e.dataset.strip).join();
    if (!!$('.restart') !== !!next.querySelector('.restart') || runs(document) !== runs(next)) {
      hide();
      location.reload();
      return;
    }
    if ($('.restart')) {
      $('.restart time').textContent = next.querySelector('.restart time').textContent;
      return;
    }
    if (!$('video') && next.querySelector('video') && !viewer) location.reload();
    for (const selector of ['header b','h1','.activity','.intro','.sequence','.trends','.ledger','.filter','.history','.guide','.cameras','.groups']) {
      const old = $(selector), fresh = next.querySelector(selector);
      if (!old || !fresh || old.contains(document.activeElement) || old.closest('details[open]') || old.querySelector('details[open]')) continue;
      if (viewer && selector === '.cameras') continue;
      if (selector === '.groups' && $('video')) {
        for (const b of fresh.querySelectorAll('button')) b.setAttribute('aria-pressed', $('video').src.endsWith('/' + b.dataset.clip));
      }
      if (old.outerHTML !== fresh.outerHTML) old.replaceWith(fresh);
    }
  } catch { $('#refresh').hidden = false; }
  finally { refreshing = false; }
}
setInterval(refresh, 30000);
