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
  const kinds = 'a[href],button,input,textarea,select,[role=button],[contenteditable=true]';
  globalThis.voiThings = Array.from(document.querySelectorAll(kinds)).filter(seen).slice(0, 2000);
  const label = (thing) => {
    const words = thing.getAttribute('aria-label')
      || (thing.labels && thing.labels[0] && thing.labels[0].innerText)
      || (thing.type === 'submit' && thing.tagName === 'INPUT' && thing.value)
      || thing.innerText || thing.placeholder || thing.getAttribute('title') || thing.name || '';
    return words.replace(/\s+/g, ' ').trim().slice(0, 120);
  };
  globalThis.voiAbout = (thing) => ({
    tag: thing.tagName.toLowerCase(),
    type: (thing.type || '').toLowerCase(),
    label: label(thing),
    href: thing.tagName === 'A' ? thing.href : '',
    hint: [thing.autocomplete || '', thing.name || '', thing.id || ''].join(' '),
  });
  return JSON.stringify({
    url: location.href,
    title: document.title.slice(0, 300),
    text: document.body ? document.body.innerText.slice(0, 400000) : '',
    frames: Array.from(document.querySelectorAll('iframe')).map((frame) => frame.src).slice(0, 50),
    things: globalThis.voiThings.map(globalThis.voiAbout),
  });
})()
