// Voi's own look at a page. It runs in a world of its own inside the tab, so the page's
// scripts cannot change what it uses. It reads, and changes nothing.
//
// voiThings keeps what can be followed, filled or pressed, so that a number means the same
// thing later. voiAbout describes one of them, without what somebody typed into it.
(() => {
  const seen = (thing) => {
    const box = thing.getBoundingClientRect();
    const style = getComputedStyle(thing);
    return box.width > 0 && box.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
  };
  const kinds = 'a[href],button,input,textarea,select,[role=button],'
    + '[contenteditable]:not([contenteditable=false])';
  // Measuring is slow, so it stops once there are enough.
  const found = [];
  for (const thing of document.querySelectorAll(kinds)) {
    if (found.length >= 2000) break;
    if (seen(thing)) found.push(thing);
  }
  globalThis.voiThings = found;
  const clean = (words) => (words || '').replace(/\s+/g, ' ').trim();
  const isInput = (thing) => thing.tagName === 'INPUT';
  // What a person sees on it. For a button made of an input, that is its value.
  const visible = (thing) => clean(
    isInput(thing) && ['submit', 'button', 'reset'].includes(thing.type) ? thing.value : thing.innerText);
  // Every name a page gives it. A page could hide "Password" behind a harmless
  // aria-label, or print "Send" on a button labelled "Save", so all of them are shown.
  const names = (thing) => [
    visible(thing),
    ...Array.from(thing.labels || [], (one) => clean(one.innerText)),
    clean(thing.getAttribute('aria-label')),
    clean(thing.placeholder),
    clean(thing.getAttribute('title')),
  ].filter((one, place, all) => one && all.indexOf(one) === place);
  const label = (thing) => (names(thing).join(' / ') || clean(thing.name)).slice(0, 120);
  globalThis.voiAbout = (thing) => ({
    tag: thing.tagName.toLowerCase(),
    type: (thing.type || '').toLowerCase(),
    label: label(thing),
    href: thing.tagName === 'A' ? thing.href : '',
    hint: [
      thing.autocomplete || '', thing.name || '', thing.id || '',
      thing.getAttribute('inputmode') || '', ...names(thing),
    ].join(' ').slice(0, 600),
    // Where pressing it would send things, and whether it can be used at all.
    form: thing.form ? `${thing.form.method} ${thing.form.action}` : '',
    action: thing.getAttribute('formaction') ? thing.formAction : '',
    off: Boolean(thing.disabled),
    shown: seen(thing),
  });
  return JSON.stringify({
    url: location.href,
    title: document.title.slice(0, 300),
    text: document.body ? document.body.innerText.slice(0, 400000) : '',
    frames: Array.from(document.querySelectorAll('iframe')).map((frame) => frame.src).slice(0, 50),
    things: globalThis.voiThings.map(globalThis.voiAbout),
  });
})()
