<script setup lang="ts">
// 환평준비 문서 한 편을 이 탭 전체에 띄운다. 주소(#/eia-doc?open=…&at=…)는 그대로라 새로고침해도 같은 곳이 열린다.
import { onMounted, onUnmounted, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import DataState from '@/components/ui/DataState.vue';
import { addDocBar, appColors } from '@/components/eia/docBar';
import { LINK } from '@/components/eia/ui';
import { APP_CHANNEL, docUrl, EiaFileError, loadDoc } from '@/lib/eiaStudy';
import { readLast } from '@/lib/eiaDraft';
import { errMsg } from '@/lib/utils';

// 문서 안 위치: c5 · ch6장의2 · t3의2
const ANCHOR = /^[\w가-힣]+$/;
const route = useRoute();
const error = ref<string | null>(null);
const missing = ref(false);
let cut = false; // 통신이 끊겨 못 열었다

const query = () => new URLSearchParams(location.hash.split('?')[1]);
/** 주소가 다른 문서나 다른 화면으로 바뀌었다 */
const left = (name: string) => !location.hash.startsWith('#/eia-doc') || query().get('open') !== name;

function show(html: string, name: string, at: unknown) {
  const colors = appColors();
  // document.open 은 앱의 이벤트까지 걷어 내므로 이 뒤로는 문서만 남는다
  document.open();
  document.write(html);
  document.close();
  // 화면과 키보드 초점을 함께 옮긴다. 그래야 다음 Tab 이 그 자리에서 이어진다
  // 긴 문서(.part)는 옮겨 간 뒤에야 둘레의 장이 그려져 높이가 바뀐다. 그린 뒤 두 번 더 맞춘다
  const settle = (move: () => void, again = document.querySelector('.part') ? 2 : 0) => {
    move();
    if (again) requestAnimationFrame(() => settle(move, again - 1));
  };
  const go = (el: HTMLElement) => {
    if (el instanceof HTMLDetailsElement) el.open = true;
    if (!el.matches('a, button, [tabindex]')) el.tabIndex = -1;
    el.focus({ preventScroll: true });
    settle(() => el.scrollIntoView());
  };
  const spot = (id: unknown) => (typeof id === 'string' && ANCHOR.test(id) ? document.getElementById(id) : null);
  const toc = document.getElementById('toc');
  const { tell } = addBar(colors, !!toc);
  for (const box of document.querySelectorAll<HTMLElement>('[data-region]')) watchBox(box);

  // 뒤로 가기가 누르기 전 자리로 돌아오게, 보던 높이를 기록마다 적어 둔다(새로고침도 그 높이에서 다시 연다)
  history.scrollRestoration = 'manual';
  // 긴 문서는 화면 밖 장의 높이를 어림으로 두므로(.part), 몇 번째 장에서 얼마나 내려갔는지를 함께 적는다
  const parts = [...document.querySelectorAll<HTMLElement>('.part')];
  const partHere = () => parts.filter(p => p.getBoundingClientRect().top <= 0).length - 1;
  // 보이는 곳부터 그려 빨리 열고, 나머지 장은 한가할 때 하나씩 마저 그린다.
  // 위쪽 장의 높이가 바뀔 때 브라우저의 자리 보정이 가끔 빠지므로, 보던 줄이 움직인 만큼 직접 되돌린다
  const drawRest = (i = 0) => window.requestIdleCallback?.(() => {
    if (!parts[i]) return;
    const here = parts[partHere()];
    const top = here?.getBoundingClientRect().top ?? 0;
    parts[i].style.contentVisibility = 'visible';
    const moved = (here?.getBoundingClientRect().top ?? 0) - top;
    if (Math.abs(moved) >= 1) scrollBy(0, moved);
    drawRest(i + 1);
  });
  drawRest();
  const keep = (more = {}) => {
    const i = partHere();
    history.replaceState({ ...history.state, eiaY: scrollY, eiaPart: i < 0 ? undefined : [i, -parts[i].getBoundingClientRect().top], ...more }, '');
  };
  const back = ({ eiaY, eiaPart }: { eiaY: number; eiaPart?: [number, number] }) => {
    const part = eiaPart && parts[eiaPart[0]];
    if (part) settle(() => scrollBy(0, part.getBoundingClientRect().top + eiaPart[1]));
    else scrollTo(0, eiaY);
  };
  let timer = 0;
  window.addEventListener('scroll', () => { clearTimeout(timer); timer = window.setTimeout(keep, 250); }, { passive: true });
  const links = () => [...document.querySelectorAll<HTMLElement>('a')];

  if (typeof history.state?.eiaY === 'number') back(history.state);
  else { const el = spot(at); if (el) go(el); else if (at) tell('주소에 적힌 위치를 찾지 못해 문서 처음을 보입니다.'); }

  document.addEventListener('click', (e) => {
    const a = (e.target as Element).closest?.('a');
    const href = a?.getAttribute('href') ?? '';
    const el = href.startsWith('#') ? spot(href.slice(1)) : null;
    if (!a || !el) return;
    // 문서 안 목차(#c5)를 그대로 두면 앱 주소의 # 을 덮어써 새로고침할 때 문서를 잃는다
    e.preventDefault();
    tell('');
    clearTimeout(timer);
    keep({ eiaLink: links().indexOf(a) });
    history.pushState({ ...history.state, eiaLink: undefined, position: (history.state?.position ?? 0) + 1 }, '', docUrl(name, href.slice(1)));
    go(el);
    keep();
  });
  // 다른 문서나 다른 화면의 주소로 바뀌면 앱을 처음부터 다시 연다
  window.addEventListener('hashchange', () => { if (left(name)) location.reload(); });
  window.addEventListener('popstate', () => {
    clearTimeout(timer);
    if (left(name)) { location.reload(); return; }
    const q = query();
    const { eiaY, eiaLink } = history.state ?? {};
    if (typeof eiaY !== 'number') { const el = spot(q.get('at')); if (el) go(el); else scrollTo(0, 0); return; }
    const el = links()[eiaLink] ?? spot(q.get('at')); // 앞으로 가기면 그 제목에서 이어 읽는다
    if (el && !el.matches('a, button, [tabindex]')) el.tabIndex = -1;
    el?.focus({ preventScroll: true });
    back(history.state);
  });
}

/** 밀 것이 있을 때만 키보드가 멈추는 상자로 만든다 */
function watchBox(box: HTMLElement) {
  const check = () => {
    const over = box.scrollWidth > box.clientWidth + 1;
    if (over === box.hasAttribute('tabindex')) return;
    for (const [k, v] of [['tabindex', '0'], ['role', 'region'], ['aria-label', box.dataset.region!]]) {
      if (over) box.setAttribute(k, v); else box.removeAttribute(k);
    }
  };
  const watcher = new ResizeObserver(check);
  watcher.observe(box);
  if (box.firstElementChild) watcher.observe(box.firstElementChild);
}

/** 목차와 찾기, 탭으로 돌아가는 단추 */
function addBar(colors: string, toc: boolean) {
  const bar = addDocBar(colors, toc, `#${readLast()}`); // 보던 탭과 날짜로
  // 환평준비에서 새 탭으로 연 문서면 같은 화면을 또 열지 않고 이 탭을 닫는다. 닫히지 않으면 그대로 이 탭에서 연다
  bar.home.addEventListener('click', (e) => {
    const { ctrlKey, metaKey, shiftKey } = e;
    if (ctrlKey || metaKey || shiftKey || !document.referrer.startsWith(location.origin)) return;
    e.preventDefault();
    const channel = new BroadcastChannel(APP_CHANNEL);
    const timer = window.setTimeout(() => { channel.close(); location.hash = readLast(); }, 300);
    channel.onmessage = ({ data }) => { if (data === 'here') window.close(); };
    channel.postMessage('ask');
    window.addEventListener('pagehide', () => clearTimeout(timer));
  });
  return bar;
}

let turn = 0; // 겹쳐 부르거나 화면을 떠나면 앞의 것은 버린다
async function load() {
  const mine = ++turn;
  error.value = null;
  missing.value = false;
  try {
    const open = route.query.open as string;
    const html = await loadDoc(open);
    // 뒤로 가면 주소가 먼저 바뀌고 화면은 조금 뒤에 바뀐다. 그 사이에도 덮지 않게 주소까지 본다
    if (mine === turn && !left(open)) show(html, open, route.query.at);
  } catch (e) {
    if (mine !== turn) return;
    missing.value = e instanceof EiaFileError && e.kind === 'missing';
    cut = e instanceof EiaFileError && e.kind === 'network';
    error.value = errMsg(e);
  }
}
// 인터넷이 돌아오거나 이 탭을 다시 보면 저절로 다시 연다
function again() {
  if (error.value && cut && navigator.onLine && !document.hidden) void load();
}
// 불러오는 중에 뒤로 가서 다른 문서의 주소가 되면 그 문서를 연다
watch(() => route.query.open, () => { if (route.name === 'eia-doc') void load(); });
onMounted(() => {
  void load();
  window.addEventListener('online', again);
  document.addEventListener('visibilitychange', again);
});
onUnmounted(() => {
  turn++;
  window.removeEventListener('online', again);
  document.removeEventListener('visibilitychange', again);
});
const page = ref<HTMLElement>();
function retry() {
  page.value?.focus(); // 「다시 시도」가 사라진다
  void load();
}
</script>

<template>
  <main ref="page" tabindex="-1" class="mx-auto max-w-3xl space-y-4 p-4 sm:p-6">
    <h1 class="text-base font-bold">환평준비 문서</h1>
    <div v-if="missing" role="alert" class="space-y-3 rounded-xl border border-border bg-card px-4 py-8 text-center">
      <p class="text-sm font-semibold">없는 문서입니다</p>
      <p class="text-sm">주소가 바뀌었거나 잘못 적혔습니다.</p>
      <p><RouterLink to="/eia-study?tab=materials" :class="LINK">자료 탭에서 다시 고르기</RouterLink></p>
    </div>
    <DataState v-else :loading="!error" :error="error" skeleton-class="h-64" show-loading @retry="retry" />
    <p v-if="error"><RouterLink to="/eia-study" :class="LINK">환평준비 화면으로</RouterLink></p>
  </main>
</template>
