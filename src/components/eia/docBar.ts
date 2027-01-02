// 문서 아래에 늘 보이는 막대 — 목차, 지금 보는 장, 문서 안 찾기, 환평준비로. 인쇄에는 나오지 않는다
import { escapeRegExp } from '@/lib/utils';
const BLOCK = 'p,li,td,th,h1,h2,h3,h4,dt,dd,summary,figcaption,blockquote,div,section,a[href^="#"]';
const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">';

/** 앱의 색을 그대로 쓴다. 문서를 쓰면 앱의 모양이 걷히므로 그 전에 읽어 둔다 */
export function appColors(): string {
  const now = getComputedStyle(document.documentElement);
  return ['card', 'foreground', 'muted-foreground', 'border', 'secondary', 'primary', 'warning-soft', 'warning-border']
    .map(name => `--app-${name}:${now.getPropertyValue(`--${name}`).trim()};`).join('');
}

export function addDocBar(colors: string, toc: boolean, home: string): { home: HTMLAnchorElement; /** 막대 위에 한 줄 알린다 */ tell: (text: string) => void } {
  const style = document.createElement('style');
  style.textContent = `.eia-bar{display:none}@media screen{:root{${colors}}html{scroll-padding-bottom:var(--bar,72px)}body{padding-bottom:calc(var(--bar,72px) + 12px)!important}
.eia-bar{position:fixed;inset:auto 0 0;z-index:9;display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:6px 8px;padding:6px 12px calc(6px + env(safe-area-inset-bottom));border-top:1px solid var(--app-border);background:var(--app-card);color:var(--app-foreground);font-size:.875rem;line-height:1.3}
.eia-bar *{box-sizing:border-box}.eia-bar b{color:inherit;font-weight:600}.eia-bar [hidden]{display:none!important}
.eia-bar :is(a,button){display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:44px;min-width:44px;padding:4px 14px;border:1px solid var(--app-border);border-radius:6px;background:var(--app-card);color:var(--app-foreground);font:inherit;font-weight:500;text-decoration:none;cursor:pointer}
.eia-bar :is(a,button):hover{background:var(--app-secondary)}.eia-bar :is(a,button,input):focus-visible{outline:2px solid var(--app-primary);outline-offset:2px}.eia-bar svg{width:16px;height:16px;flex:none}
.eia-tell{order:-2;width:100%;margin:0;text-align:center}.eia-tell:empty{display:none}
.eia-here{max-width:22em;padding:0 8px;overflow-wrap:anywhere}.eia-here span{color:var(--app-muted-foreground)}
.eia-find{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:6px}.eia-find label{font-weight:500}
.eia-find input{flex:0 1 auto;width:16em;min-width:8em;min-height:44px;padding:4px 12px;border:1px solid var(--app-primary);border-radius:6px;background:var(--app-card);color:var(--app-foreground);font:inherit;font-size:1rem}.eia-find input::-webkit-search-cancel-button{display:none}.eia-find output{min-width:4em;text-align:center;font-variant-numeric:tabular-nums}
::highlight(eia-hit){background:var(--app-warning-soft);color:var(--app-foreground);text-decoration:underline}::highlight(eia-now){background:var(--app-warning-border);color:var(--app-foreground)}}
@media screen and (max-width:640px),screen and (max-height:30rem){.eia-find:not([hidden])~*{display:none!important}}
@media screen and (max-width:640px){.eia-find{width:100%}.eia-bar>:is(a,button){flex:1 1 auto;padding-inline:8px}.eia-here{order:-1;width:100%;max-width:none;text-align:center;font-size:.75rem}.eia-find label{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}.eia-find input{flex:1 1 7em;min-width:7em}.eia-find output{min-width:3em}}`;
  document.head.append(style);

  const bar = document.createElement('div');
  bar.className = 'eia-bar';
  bar.setAttribute('role', 'navigation');
  bar.setAttribute('aria-label', '문서 이동');
  bar.innerHTML = `<form class="eia-find" role="search" hidden><label for="eia-in">문서 안 찾기</label><input id="eia-in" type="search" placeholder="찾을 말" autocomplete="off" enterkeyhint="search"><output for="eia-in"></output>
<button type="button" data-go="-1" aria-label="앞의 것">${ICON}<path d="m18 15-6-6-6 6"/></svg></button><button type="button" data-go="1" aria-label="다음 것">${ICON}<path d="m6 9 6 6 6-6"/></svg></button><button type="button" data-close>닫기</button></form>
${toc ? '<a href="#toc">목차</a>' : ''}<div class="eia-here" hidden><span>지금 </span><b></b></div><button type="button" data-find aria-expanded="false">${ICON}<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>찾기</button><a data-home>환평준비로</a><p class="eia-tell" role="status"></p>`;
  const at = <T extends Element>(css: string) => bar.querySelector<T>(css)!;
  const back = at<HTMLAnchorElement>('[data-home]');
  back.setAttribute('href', home);
  document.body.prepend(bar); // 키보드로는 문서 맨 앞에서 만난다
  new ResizeObserver(() => document.documentElement.style.setProperty('--bar', `${bar.offsetHeight + 8}px`)).observe(bar);
  showHere(at('.eia-here'));
  addFind(bar, at('.eia-find'), at('[data-find]'));
  return { home: back, tell: (text) => { setTimeout(() => { at('.eia-tell').textContent = text; }, 100); } };
}

/** 화면 위쪽 절반에 들어온 장의 이름 */
function showHere(box: HTMLElement) {
  const spots = [...document.querySelectorAll<HTMLAnchorElement>('#toc a[href^="#"]')].flatMap(a => {
    const el = document.getElementById(decodeURIComponent(a.getAttribute('href')!.slice(1)));
    const name = [a.querySelector('i'), a.querySelector('b')].map(x => x?.textContent?.trim()).filter(Boolean).join(' ') || a.textContent!.trim();
    return el ? [{ el: el.closest('.part') ?? el, name }] : []; // 장 묶음으로 재야 화면 밖의 장을 미리 그리지 않는다
  });
  if (!spots.length) return;
  const name = box.querySelector('b')!;
  let waiting = false;
  const look = () => {
    waiting = false;
    const now = spots.filter(s => s.el.getBoundingClientRect().top < innerHeight / 3).at(-1)?.name ?? '';
    if (name.textContent === now) return;
    name.textContent = now;
    box.hidden = !now;
  };
  const ask = () => { if (!waiting) { waiting = true; requestAnimationFrame(look); } };
  window.addEventListener('scroll', ask, { passive: true });
  window.addEventListener('resize', ask);
  look();
}

/** 굵은 글자나 링크로 나뉜 말도 찾도록 한 문단의 글을 이어 붙여 본다 */
function findAll(word: string): Range[] {
  const chars = [...word.replace(/\s+/g, '')];
  if (!chars.length) return [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, n =>
    (n.parentElement?.closest('.eia-bar,script,style') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT));
  const nodes: { node: Text; from: number }[] = [];
  let text = '';
  let block: Element | null | undefined;
  while (walker.nextNode()) {
    const node = walker.currentNode as Text;
    const now = node.parentElement?.closest(BLOCK);
    if (now !== block) { text += '\n'; block = now; }
    nodes.push({ node, from: text.length });
    text += node.data.replace(/\n/g, ' ');
  }
  // 띄어쓰기와 보이지 않는 이음 글자는 있어도 없어도 같다고 본다
  const like = new RegExp(chars.map(escapeRegExp).join('[ \\t\\u00a0\\u2060\\u200b]*'), 'giu');
  let i = 0;
  const spot = (pos: number, end: boolean) => {
    while (i + 1 < nodes.length && (end ? nodes[i + 1].from < pos : nodes[i + 1].from <= pos)) i++;
    return [nodes[i].node, pos - nodes[i].from] as const;
  };
  return [...text.matchAll(like)].map(m => {
    const range = document.createRange();
    range.setStart(...spot(m.index, false));
    range.setEnd(...spot(m.index + m[0].length, true));
    return range;
  });
}

function addFind(bar: HTMLElement, form: HTMLFormElement, opener: HTMLButtonElement) {
  const input = form.querySelector('input')!;
  const said = form.querySelector('output')!;
  const paint = 'highlights' in CSS && typeof Highlight === 'function';
  let found: Range[] = [];
  let now = 0;
  const mark = () => {
    if (!paint) return;
    CSS.highlights.set('eia-hit', new Highlight(...found));
    const here = new Highlight(...found.slice(now, now + 1));
    here.priority = 1;
    CSS.highlights.set('eia-now', here);
  };
  function show() {
    said.textContent = !input.value.trim() ? '' : found.length ? `${now + 1} / ${found.length}` : '없음';
    mark();
    if (!found.length) return;
    const el = found[now].startContainer.parentElement!;
    for (let d = el.closest('details'); d; d = d.parentElement?.closest('details') ?? null) d.open = true; // 접힌 카드 속이면 편다
    el.scrollIntoView({ block: 'center' });
    scrollBy(0, found[now].getBoundingClientRect().top - innerHeight / 4); // 찾은 곳이 「지금 장」에 들게 위쪽에 둔다
  }
  const go = (step: number) => { if (found.length) { now = (now + step + found.length) % found.length; show(); } };
  function search() {
    found = findAll(input.value);
    now = Math.max(0, found.findIndex(r => r.getBoundingClientRect().bottom > 0)); // 보던 곳에서 가까운 것부터
    show();
  }
  function open() {
    form.hidden = false;
    opener.setAttribute('aria-expanded', 'true');
    input.focus();
    input.select();
    if (!found.length) search(); // 닫을 때 거둔 결과를 다시 찾는다
  }
  function close() {
    form.hidden = true;
    opener.setAttribute('aria-expanded', 'false');
    found = [];
    mark();
    opener.focus({ preventScroll: true });
  }
  let wait = 0;
  input.addEventListener('input', () => { clearTimeout(wait); wait = window.setTimeout(search, 200); });
  input.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' || e.isComposing) return;
    e.preventDefault();
    go(e.shiftKey ? -1 : 1);
  });
  form.addEventListener('submit', e => e.preventDefault());
  form.addEventListener('click', (e) => {
    const button = (e.target as Element).closest('button');
    if (button?.dataset.go) go(Number(button.dataset.go));
    else if (button) close();
  });
  bar.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape' || form.hidden || e.isComposing) return;
    e.preventDefault(); // 브라우저가 찾던 말을 지우지 않게
    close();
  });
  opener.addEventListener('click', () => { if (form.hidden) open(); else close(); });
  // 환평준비 화면의 「자료 찾기」와 같은 글쇠
  opener.setAttribute('aria-keyshortcuts', 'Alt+/');
  document.addEventListener('keydown', (e) => {
    if (e.code !== 'Slash' || !e.altKey || e.ctrlKey || e.metaKey || e.isComposing) return;
    e.preventDefault();
    open();
  });
}
