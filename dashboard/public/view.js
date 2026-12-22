const $ = selector => document.querySelector(selector);
const screenImage = $('#live');
let viewer, url, refreshing, selectedCamera, deadline;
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
  clearTimeout(deadline);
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
  deadline = setTimeout(() => {
    if (viewer === session) stop('Three minutes elapsed. Choose Watch live to continue.');
  }, 180000);
  let first = true, failures = 0;
  while (viewer === session && !document.hidden) {
    const next = performance.now() + 165;
    try {
      const response = await fetch('/frame', {headers: {'X-Viewer':game}, signal: session.signal});
      if (viewer !== session || document.hidden) return;
      if (response.status === 404) return stop('This game is no longer available.');
      if (response.status === 429) {
        notice('The camera is busy. Retrying...');
        await new Promise(resolve => setTimeout(resolve, 750 + Math.random()*500));
        continue;
      }
      if (!response.ok) throw Error();
      const blob = await response.blob();
      if (viewer !== session || document.hidden) return;
      // Do not discard the displayed frame until WebKit has decoded its replacement.
      const pending = URL.createObjectURL(blob);
      try {
        const image = new Image();
        image.src = pending;
        await image.decode();
        if (viewer !== session || document.hidden) return;
        const previous = url;
        screenImage.src = url = pending;
        screenImage.hidden = false;
        $('#saved').hidden = true;
        if (previous) URL.revokeObjectURL(previous);
      } finally {
        if (url !== pending) URL.revokeObjectURL(pending);
      }
      const match = response.headers.get('X-Match');
      const label = camera.dataset.name + ' · Game ' + game + (match ? ' · Match ' + match : '') + ' · live';
      if ($('#notice').textContent !== label) notice(label);
      if (first) {
        const rect = screenImage.getBoundingClientRect();
        if (rect.top < 0 || rect.bottom > innerHeight) screenImage.scrollIntoView({block:'center'});
        first = false;
      }
      failures = 0;
    } catch {
      if (viewer !== session) return;
      if (++failures >= 4) return stop('Live game unavailable.');
      notice('Reconnecting to the game...');
      await new Promise(resolve => setTimeout(resolve, failures*300));
    }
    await new Promise(resolve => setTimeout(resolve, Math.max(10, next - performance.now())));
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
