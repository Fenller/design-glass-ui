"""Capture a local UI at several sizes and check explicit visibility expectations."""
import argparse
import ipaddress
import json
import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit

DEFAULT = [(360, 800), (390, 844), (768, 1024), (1440, 900)]
SELECT = """(s) => [...document.querySelectorAll(s)].filter(el => {
  const style = getComputedStyle(el);
  return el.getClientRects().length && style.visibility === 'visible' &&
    style.display !== 'none' && el.getBoundingClientRect().width > 0 &&
    el.getBoundingClientRect().height > 0;
})"""
WAIT = """() => new Promise(resolve => {
  const done = () => requestAnimationFrame(() => requestAnimationFrame(() => resolve(true)));
  Promise.race([document.fonts.ready, new Promise(r => setTimeout(r, 2200))]).then(done);
})"""
AUDIT = """() => {
  const root = document.documentElement;
  const hint = el => el.localName + (el.id ? '#' + el.id : el.classList.length ? '.' + el.classList[0] : '');
  const overflow = Math.max(0, root.scrollWidth - root.clientWidth);
  const results = {width:root.clientWidth, height:innerHeight, overflow_px:overflow,
     possible_sources:[], text_leaks:[], check_names:[], small_targets:[]};
  if (overflow > 1) {
    for (const el of document.body.querySelectorAll('*')) {
      const b = el.getBoundingClientRect();
      if (b.width && (b.left < -1 || b.right > root.clientWidth + 1))
        results.possible_sources.push(hint(el));
      if (results.possible_sources.length >= 8) break;
    }
  }
  const tree = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const range = document.createRange();
  let count = 0;
  for (let n = tree.nextNode(); n && count < 4000 && results.text_leaks.length < 10; n = tree.nextNode()) {
    if (!n.textContent.trim()) continue;
    count++;
    let el = n.parentElement;
    if (!(el instanceof HTMLElement)) continue;
    while (el && ['inline','contents'].includes(getComputedStyle(el).display)) el = el.parentElement;
    if (!el || !el.clientWidth || getComputedStyle(el).overflowX !== 'visible') continue;
    const b = el.getBoundingClientRect();
    range.selectNodeContents(n);
    if ([...range.getClientRects()].some(r=>r.width && (r.left < b.left-2 || r.right > b.right+2)))
      results.text_leaks.push(hint(el));
  }
  for (const el of document.querySelectorAll('a[href],button,[role=button],[role=tab],input,select,textarea')) {
    const b = el.getBoundingClientRect();
    if (!b.width || !b.height || getComputedStyle(el).visibility !== 'visible') continue;
    if (results.check_names.length < 10 && !el.innerText?.trim() && !el.labels?.length &&
        !['aria-label','aria-labelledby','title','alt'].some(a=>el.getAttribute(a)?.trim()) &&
        !el.querySelector('img[alt]:not([alt=""]),svg title') &&
        !(el.tagName==='INPUT' && ['submit','button','reset'].includes(el.type) && el.value))
      results.check_names.push(hint(el));
    if (results.small_targets.length < 10 && (b.width < 43.5 || b.height < 43.5))
      results.small_targets.push([hint(el),Math.round(b.width),Math.round(b.height)]);
  }
  return results;
}"""
PROBE = """({s,last}) => {
  const items = (""" + SELECT + """)(s);
  const el = items[last ? items.length-1 : 0];
  if (!el) return {state:'missing'};
  const rect = el.getBoundingClientRect();
  const l = Math.max(0,rect.left), t = Math.max(0,rect.top);
  const r = Math.min(rect.right,document.documentElement.clientWidth), b = Math.min(rect.bottom,innerHeight);
  const report = {top_px:Math.round(rect.top),top_ratio:+(rect.top/innerHeight).toFixed(3),
    visible_area_ratio:+(Math.max(0,r-l)*Math.max(0,b-t)/(rect.width*rect.height)).toFixed(3)};
  if (r<=l || b<=t) return {...report,state:'outside'};
  for (let p=el;p;p=p.parentElement) {
    if (getComputedStyle(p).opacity === '0') return {...report,state:'transparent'};
  }
  let hits = 0;
  for (const x of [.15,.5,.85]) for (const y of [.15,.5,.85]) {
    const node = document.elementFromPoint(l+x*(r-l),t+y*(b-t));
    if (node && (el.contains(node) || (node.contains(el) && getComputedStyle(el).pointerEvents==='none'))) hits++;
  }
  const state = !hits ? 'covered' : hits<9 || report.visible_area_ratio<.995 ? 'partial' : 'visible';
  return {...report,hits_of_9:hits,state};
}"""


def local(url):
    try:
        u = urlsplit(url)
        if u.scheme not in ('http', 'https') or u.username is not None or u.password is not None:
            return False
        return u.hostname == 'localhost' or ipaddress.ip_address(u.hostname or '').is_loopback
    except ValueError:
        return False


def size(value):
    if re.fullmatch(r'[0-9]{2,4}x[0-9]{2,4}', value):
        w, h = map(int, value.split('x'))
        if 160 <= w <= 4096 and 160 <= h <= 4096:
            return w, h
    raise argparse.ArgumentTypeError('Use WIDTHxHEIGHT, 160 to 4096 per side')


def capture(browser, args, width, height, mode, error):
    name = f'{width}x{height}-{mode}'
    issues, warnings = [], []
    row = dict(view=name, issues=issues, warnings=warnings)
    context = browser.new_context(viewport=dict(width=width, height=height), service_workers='block',
        accept_downloads=False, color_scheme='dark' if args.dark else 'light',
        reduced_motion='reduce' if mode == 'reduced' else 'no-preference')
    blocked = 0

    def route(req):
        nonlocal blocked
        if local(req.request.url):
            req.continue_()
        else:
            blocked += 1
            req.abort()

    def probe(key, selector, last=False):
        result = page.evaluate(PROBE, dict(s=selector, last=last))
        row[key] = result
        state = result['state']
        if state != 'visible':
            (warnings if state == 'partial' else issues).append(f'{key}_{state}')

    try:
        context.route('**/*', route)
        if hasattr(context, 'route_web_socket'):
            context.route_web_socket('**/*', lambda ws: ws.connect_to_server()
                                     if local('http' + ws.url[2:]) else ws.close())
        page = context.new_page()
        page.on('pageerror', lambda _: issues.append('page_error') if 'page_error' not in issues else None)
        page.set_default_timeout(10000)
        stage = 'load'
        response = page.goto(args.url, wait_until='domcontentloaded')
        if not response or not response.ok or not local(page.url):
            issues.append('invalid_response')
            return row
        stage = 'ready_selector'
        page.wait_for_function('s=>(' + SELECT + ')(s).length>0', arg=args.ready)
        stage = 'layout'
        if mode == 'text200':
            page.evaluate("""() => {
              const root=document.documentElement;
              root.style.setProperty('font-size', parseFloat(getComputedStyle(root).fontSize)*2+'px','important');
            }""")
        elif mode == 'reduced':
            page.evaluate("document.documentElement.dataset.solid='true'")
        page.evaluate(WAIT)
        page.screenshot(path=str(args.out / (name + '.png')), animations='disabled')
        data = page.evaluate(AUDIT)
        row.update(data)
        if data['overflow_px'] > 1:
            issues.append('page_overflow')
        for key in ('text_leaks', 'check_names', 'small_targets'):
            if data[key]:
                warnings.append(key)
        if args.focus:
            stage = 'focus_selector'
            probe('focus', args.focus)
        if args.last:
            stage = 'last_selector'
            page.evaluate('s=>(' + SELECT + """)(s).slice(-1)[0]?.scrollIntoView({
                block:'center',inline:'nearest',behavior:'instant'})""", args.last)
            page.evaluate(WAIT)
            page.screenshot(path=str(args.out / (name + '-last.png')), animations='disabled')
            probe('last', args.last, True)
    except error as exc:
        issues.append(stage + '_' + type(exc).__name__)
    finally:
        context.close()
        if blocked:
            warnings.append('blocked_external_requests')
            row['blocked_requests'] = blocked
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('url', help='HTTP(S) localhost or loopback test page without credentials')
    parser.add_argument('--out', type=Path, required=True, help='New private directory')
    parser.add_argument('--ready', default='body', help='CSS selector of a loaded, nonempty box')
    parser.add_argument('--focus', help='CSS selector expected in the initial viewport')
    parser.add_argument('--last', help='CSS selector to check after scrolling into view')
    parser.add_argument('--size', type=size, action='append', help='Repeat to override the default sizes')
    parser.add_argument('--basic', action='store_true', help='Skip reduced and enlarged-root-font cases')
    parser.add_argument('--dark', action='store_true', help='Emulate dark preference')
    parser.add_argument('--browser-path')
    args = parser.parse_args()
    if not local(args.url):
        parser.error('Use a loopback preview URL without embedded credentials')
    if args.out.exists():
        parser.error('Choose a new output directory')
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        parser.error('Python Playwright is missing; use project tests or an environment with Playwright')
    sizes = list(dict.fromkeys(args.size or DEFAULT))
    views = [(w, h, 'base') for w, h in sizes]
    if not args.basic:
        views.extend([(*min(sizes), 'reduced'), (*min(sizes), 'text200')])
    with sync_playwright() as p:
        exe = args.browser_path
        if not exe and not Path(p.chromium.executable_path).exists():
            exe = shutil.which('chromium') or shutil.which('google-chrome')
        try:
            browser = p.chromium.launch(executable_path=exe, headless=True)
        except Error:
            parser.error('Cannot launch Chromium. Check --browser-path or use a working Playwright browser')
        try:
            args.out.mkdir(parents=True, mode=0o700)
            rows = []
            for w, h, mode in views:
                result = capture(browser, args, w, h, mode, Error)
                rows.append(result)
                print(result['view'], 'issues', result['issues'], 'warnings', result['warnings'])
            (args.out / 'report.json').write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding='utf-8')
        finally:
            browser.close()
    return int(any(r['issues'] for r in rows))


if __name__ == '__main__':
    raise SystemExit(main())
