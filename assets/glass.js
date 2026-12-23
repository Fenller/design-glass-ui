// Optional visual enhancement only. The host owns state, keyboard handling and actions.
const current = '[aria-current]:not([aria-current="false"]),[aria-selected="true"],[aria-pressed="true"]';
const mounts = new WeakMap();

export function attachGlass(bar, { scrollRoot = null, edge = 'top' } = {}) {
  if (!(bar instanceof HTMLElement) || !bar.classList.contains('dg-bar')) {
    throw new TypeError('Expected a .dg-bar element');
  }
  mounts.get(bar)?.();
  const root = scrollRoot === document || scrollRoot === window ? document.scrollingElement : scrollRoot;
  const target = root === document.scrollingElement ? window : root;
  const fine = matchMedia('(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)');
  let active = null, frame = 0, pointerX = null, disposed = false;
  let layout = true, scrolling = true, instant = true;
  const flag = (name, value) => bar.toggleAttribute('data-dg-' + name, !!value);
  const items = () => [...bar.children].filter(el => el.classList.contains('dg-item'));
  function update() {
    frame = 0;
    if (disposed) return;
    if (layout) {
      const chosen = items().filter(el => el.matches(current) && el.offsetWidth && el.offsetHeight);
      const next = chosen.length === 1 ? chosen[0] : null;
      if (next) {
        const box = [next.offsetLeft, next.offsetTop, next.offsetWidth, next.offsetHeight];
        const vars = ['x', 'y', 'w', 'h'];
        const moved = box.some((v, i) => bar.style.getPropertyValue('--dg-' + vars[i]) !== v + 'px');
        if (moved || next !== active || instant) {
          flag('shift', active && !instant && (next !== active || !active.isConnected));
          box.forEach((v, i) => bar.style.setProperty('--dg-' + vars[i], v + 'px'));
        }
      } else flag('shift', false);
      flag('ready', next);
      active = next;
      layout = instant = false;
    }
    if (scrolling && root) {
      const hidden = edge === 'bottom' ? root.scrollHeight - root.scrollTop - root.clientHeight : root.scrollTop;
      flag('over', hidden > 1);
      scrolling = false;
    }
    if (pointerX !== null && fine.matches) {
      const rect = bar.getBoundingClientRect();
      const percent = Math.min(100, Math.max(0, (pointerX - rect.left) * 100 / Math.max(rect.width, 1)));
      bar.style.setProperty('--dg-light', percent.toFixed(1) + '%');
      flag('lit', true);
    } else flag('lit', false);
  }
  function queue() {
    if (!frame && !disposed) frame = requestAnimationFrame(update);
  }
  function resize() { layout = scrolling = instant = true; queue(); }
  function scroll() { scrolling = true; queue(); }
  function point(e) { if (fine.matches) { pointerX = e.clientX; queue(); } }
  function leave() { pointerX = null; queue(); }
  const sizes = typeof ResizeObserver === 'function' ? new ResizeObserver(() => {
    layout = scrolling = true;
    queue();
  }) : null;
  function watch() {
    sizes?.disconnect();
    sizes?.observe(bar);
    items().forEach(el => sizes?.observe(el));
    if (root && root !== document.scrollingElement) sizes?.observe(root);
  }
  const changes = new MutationObserver(records => {
    if (records.some(m => m.type === 'childList' || m.attributeName === 'class')) watch();
    layout = scrolling = true;
    queue();
  });
  changes.observe(bar, { childList: true, subtree: true, attributes: true,
    attributeFilter: ['aria-current', 'aria-pressed', 'aria-selected', 'hidden', 'class', 'dir'] });
  watch();
  window.addEventListener('resize', resize);
  document.fonts?.addEventListener?.('loadingdone', resize);
  target?.addEventListener('scroll', scroll, { passive: true });
  bar.addEventListener('pointermove', point, { passive: true });
  bar.addEventListener('pointerleave', leave);
  bar.addEventListener('pointercancel', leave);
  function destroy() {
    if (disposed) return;
    disposed = true;
    cancelAnimationFrame(frame);
    changes.disconnect();
    sizes?.disconnect();
    window.removeEventListener('resize', resize);
    document.fonts?.removeEventListener?.('loadingdone', resize);
    target?.removeEventListener('scroll', scroll);
    bar.removeEventListener('pointermove', point);
    bar.removeEventListener('pointerleave', leave);
    bar.removeEventListener('pointercancel', leave);
    for (const name of ['shift', 'ready', 'over', 'lit']) flag(name, false);
    for (const name of ['x', 'y', 'w', 'h', 'light']) bar.style.removeProperty('--dg-' + name);
    mounts.delete(bar);
  }
  mounts.set(bar, destroy);
  update();
  return destroy;
}
