<script setup lang="ts">
// 환평준비 — 본인 계정 전용 학습 관리 화면(오늘 · 계획 · 자료).
// 화면은 노트 사본을 보여 주기만 한다. 기록은 한 줄 문안으로 만들어 기존 경로(봇)로 보낸다.
import { computed, nextTick, onErrorCaptured, onMounted, onUnmounted, ref, useTemplateRef, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { CircleHelp } from 'lucide-vue-next';
import PageHeader from '@/components/PageHeader.vue';
import { NOTICE, SMALL_BTN, TEXT_BTN } from '@/components/eia/ui';
import Badge from '@/components/ui/Badge.vue';
import { ring, useAwake } from '@/components/eia/alarm';
import DataState from '@/components/ui/DataState.vue';
import EiaDateBar from '@/components/eia/EiaDateBar.vue';
import EiaHelp from '@/components/eia/EiaHelp.vue';
import EiaToday from '@/components/eia/EiaToday.vue';
import EiaPlan from '@/components/eia/EiaPlan.vue';
import EiaMaterials from '@/components/eia/EiaMaterials.vue';
import { blankNames, daysLeft, draftKey, pruneDrafts, readDraft, saveDraft, saveLast, timingDay, unsentDays, unsentState } from '@/lib/eiaDraft';
import { addDays, APP_CHANNEL, loadEiaStudy, shortDay, type EiaStudy } from '@/lib/eiaStudy';
import { formatWibShort, wibDate } from '@/lib/datetime';
import { cn, errMsg } from '@/lib/utils';

const TABS = [
  { key: 'today', label: '오늘' },
  { key: 'plan', label: '계획' },
  { key: 'materials', label: '자료' },
] as const;
type TabKey = typeof TABS[number]['key'];

const route = useRoute();
const router = useRouter();

const data = ref<EiaStudy | null>(null);
const loading = ref(true);
const error = ref<string | null>(null);
const today = ref(wibDate());

/** 자료 탭에서 찾던 말. 주소에도 담아 새로고침과 뒤로 가기에 남는다 */
const wordInUrl = () => (typeof route.query.q === 'string' ? route.query.q : '');
const word = ref(wordInUrl());

const tab = computed<TabKey>(() => TABS.find(t => t.key === route.query.tab)?.key ?? 'today');
/** 옮겨 다닐 수 있는 날 — 계획 첫날부터 시험일까지(오늘은 언제나 든다) */
const range = computed(() => {
  const plan = data.value?.plan;
  if (!plan) return null;
  return { min: plan.span.from < today.value ? plan.span.from : today.value, max: plan.exam.date > today.value ? plan.exam.date : today.value };
});
const asked = computed(() => (typeof route.query.d === 'string' ? route.query.d : ''));
const real = computed(() => /^\d{4}-\d\d-\d\d$/.test(asked.value) && addDays(asked.value, 0) === asked.value);
const inPlan = computed(() => !range.value || (asked.value >= range.value.min && asked.value <= range.value.max));
const date = computed(() => (real.value && inPlan.value ? asked.value : today.value));
/** 주소의 날짜를 열 수 없을 때 까닭을 알린다 */
const badDate = computed(() => {
  if (!asked.value || date.value === asked.value || !range.value) return '';
  return real.value ? `${asked.value}은 계획 기간(${shortDay(range.value.min)} ~ ${shortDay(range.value.max)}) 밖이라 오늘을 보입니다.` : '주소에 적힌 날짜가 달력에 없어 오늘을 보입니다.';
});

/** 탭과 날짜를 옮기면 방문 기록에 남아 뒤로 가기로 돌아온다. quiet 면 남기지 않는다 */
function go(next: { tab?: TabKey; d?: string }, quiet = false) {
  if (!quiet) stepping = false;
  const t = next.tab ?? tab.value;
  const d = next.d ?? date.value;
  const query = { ...(t !== 'today' && { tab: t }), ...(d !== today.value && { d }), ...(t === 'materials' && word.value.trim() && { q: word.value.trim() }) };
  if (quiet) return router.replace({ query });
  leave();
  return router.push({ query });
}

// ── 뒤로 가기로 돌아오면 떠날 때 보던 높이와 누른 단추로. 계획 탭은 <KeepAlive> 라 펼친 카드도 그대로다 ──
let popped = false;
const pressed = new Map<number, Element | null>();
const scroller = () => panel.value?.closest('main');
function leave() {
  pressed.set(history.state?.position, document.activeElement);
  history.replaceState({ ...history.state, eiaY: scroller()?.scrollTop }, '');
}
watch(() => route.fullPath, async () => {
  if (!popped) return;
  popped = false;
  const { eiaY, position } = history.state ?? {};
  if (typeof eiaY !== 'number') return;
  await nextTick();
  requestAnimationFrame(() => { // Layout 이 맨 위로 올린 다음
    const el = pressed.get(position);
    if (el instanceof HTMLElement && el.isConnected && tab.value !== 'today') el.focus({ preventScroll: true });
    scroller()?.scrollTo({ top: eiaY });
  });
}, { flush: 'post' });

/** 하루씩 넘길 때는 처음 한 번만 방문 기록을 남긴다 — 몇 날을 넘겼든 뒤로 한 번이면 떠난 날로 온다 */
let stepping = false;
async function step(by: 1 | -1) {
  const d = addDays(date.value, by);
  if (!range.value || d < range.value.min || d > range.value.max) return;
  await go({ d }, stepping);
  stepping = true;
}
const onPop = () => { stepping = false; popped = true; };

/** 도움말 창 — 열린 것은 주소에 둔다(EiaDialog) */
const help = () => router.push({ query: { ...route.query, show: 'help' } });
watch(() => route.fullPath, () => {
  if (route.name !== 'eia-study') return;
  const { show: _, ...query } = route.query;
  saveLast(router.resolve({ path: route.path, query }).fullPath);
}, { immediate: true });

/** 본문의 단추로 날짜를 옮기면 그 단추가 사라지므로 초점을 날짜 제목에 둔다 */
const dateBar = useTemplateRef('dateBar');
const todayTab = useTemplateRef('todayTab');
/** 알림의 「기록 열기」 — 단추 이름대로 그날의 기록 단계를 펼쳐 보인다 */
async function openRecord(d: string) {
  await go({ tab: 'today', d });
  await nextTick();
  await todayTab.value?.focusStep('record');
}
async function jump(d: string) {
  await go({ tab: 'today', d });
  await nextTick();
  dateBar.value?.focus();
}

/** 본문의 단추로 탭을 옮겨도 그 단추가 사라진다 — 고른 탭에 초점을 둔다 */
async function jumpTab(t: TabKey) {
  await go({ tab: t });
  await nextTick();
  document.getElementById(`eia-tab-${t}`)?.focus();
}

/** 시간을 재고 있는 날의 그 단계로 */
async function openTimed(d: string) {
  await go({ tab: 'today', d });
  await nextTick();
  await todayTab.value?.focusTimed();
}

// ── 재는 단계가 화면에 없을 때 무엇을 몇 분째 재는지 : 다른 탭에서는 「오늘」 단추에, 다른 날에서는 날짜 줄에 ──
const clock = ref(Date.now());
const timing = computed(() => {
  void clock.value;
  const at = timingDay();
  if (!at || (tab.value === 'today' && at.date === date.value)) return null;
  const { date: d, timing: t } = at;
  const min = Math.max(0, Math.floor((clock.value - t.at) / 60_000));
  const past = t.goal && min >= t.goal ? (min > t.goal ? `(${min - t.goal}분 넘김)` : '(목표 시간이 됨)') : '';
  return { date: d, text: `${t.name ? `${t.name} ` : ''}${min}분 지남${past}`, late: !!past };
});
watch(() => !!timing.value?.late, (late, was) => { if (late && !was && clock.value - opened > 1000) ring(); });
let opened = 0;
watch([tab, date], () => { clock.value = opened = Date.now(); }, { flush: 'post' }); // 「오늘」이 닫히며 적은 것을 읽는다
useAwake(() => !!timing.value);

// ── 탭: 화살표 · Home · End 로 옮긴다. 초점이 탭 묶음에 있으면(뒤로 가기 포함) 고른 탭을 따라간다 ──
function onTabKey(e: KeyboardEvent) {
  const i = TABS.findIndex(t => t.key === tab.value);
  const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: TABS.length - 1 }[e.key];
  if (to === undefined) return;
  e.preventDefault();
  void go({ tab: TABS[(to + TABS.length) % TABS.length].key });
}
watch(tab, (key) => {
  if (document.activeElement?.closest('[role=tablist]')) document.getElementById(`eia-tab-${key}`)?.focus();
}, { flush: 'post' });

// ── 화면을 켜 둔 채 자정을 넘기면 오늘을 바꾼다. 보내지 않은 기록이 있으면 그 날짜에 머문다 ──
const HELD = 'eia_held';
const held = ref('');
// 새로 고쳐도 그 날짜에 머문 까닭을 다시 보인다
try {
  const d = sessionStorage.getItem(HELD) ?? '';
  if (d && addDays(d, 1) === today.value && unsentState(d)) held.value = d;
} catch { /* 저장이 막혔으면 알리지 않는다 */ }
watch(held, (d) => { try { sessionStorage.setItem(HELD, d); } catch { /* 이 화면에서만 알린다 */ } });
async function checkDay() {
  const now = wibDate();
  if (now === today.value) return;
  const before = today.value;
  const stay = date.value === before && !!unsentState(before);
  held.value = stay ? before : '';
  // 주소에 날짜를 먼저 박아 둔다. 오늘부터 바꾸면 화면이 새 날로 갔다가 돌아오며 펼친 단계와 쓰던 칸을 잃는다
  if (stay) await router.replace({ query: { ...route.query, d: before } });
  today.value = now;
  if (!stay && route.query.d === now) void go({ d: now }, true);
}

// ── 지난날 적다가 보내지 않은 기록 ──
const unsent = ref<string[]>([]);
const unsentText = computed(() => {
  const changed = unsent.value.filter(d => unsentState(d) === 'changed').length;
  const open = unsent.value.length - changed;
  return [open && `보내지 않았거나 빈칸이 남은 기록이 ${open}일치`, changed && `복사한 뒤 바뀐 기록이 ${changed}일치`].filter(Boolean).join(', ');
});
/** 날마다 무엇이 남았는지 — 열어 보지 않고도 고를 수 있게 */
function leftOf(d: string): string {
  const names = blankNames(d);
  if (names.length) return `빈칸 : ${names.slice(0, 3).join(', ')}${names.length > 3 ? ` 외 ${names.length - 3}개` : ''}`;
  return unsentState(d) === 'changed' ? '복사한 뒤 바뀜' : '빈칸 없음. 복사만 남음';
}
/** 넘긴 날. 「닫기」를 누르기 전까지는 화면을 옮겨도 되돌릴 수 있다 */
const skipped = ref<string[]>([]);
const undoSkip = useTemplateRef<HTMLElement>('undoSkip');
/** 오래된 것부터 셋을 먼저 보이고 나머지는 펼친다 */
const FIRST = 3;
const allUnsent = ref(false);
const unsentList = useTemplateRef<HTMLElement>('unsentList');
async function showAllUnsent() {
  allUnsent.value = true;
  await nextTick();
  unsentList.value?.querySelectorAll('button')[FIRST]?.focus(); // 누른 버튼이 사라지므로 새로 보인 첫 날로
}
/** 14일이 지나 지워진 기록 가운데 보내지 않은 날 — 닫을 때까지 알린다 */
const lost = ref<string[]>([]);
watch(today, () => { lost.value = [...lost.value, ...pruneDrafts(today.value, date.value)]; }, { immediate: true });
/** 가장 오래된 것이 지워지기 사흘 전부터 알린다 */
const soon = computed(() => {
  const left = unsent.value.length ? daysLeft(unsent.value[0], today.value) : 99;
  return left > 3 ? '' : `${shortDay(unsent.value[0])} 기록은 ${left <= 1 ? '내일' : `${left}일 뒤`} 지워집니다.`;
});
const findUnsent = () => { unsent.value = unsentDays(today.value).filter(d => d !== date.value); };
watch([date, tab, today], findUnsent, { immediate: true });
/** 다른 탭에서 지난날 기록을 보냈으면 여기서도 거둔다 */
const onStorage = (e: StorageEvent) => { if (e.key?.startsWith(draftKey(''))) findUnsent(); };
function markSkipped(days: string[], on: boolean) {
  for (const d of days) saveDraft(d, { ...readDraft(d), skipped: on });
  skipped.value = on ? [...new Set([...skipped.value, ...days])].sort() : [];
  findUnsent();
}
function closeLost() {
  lost.value = [];
  dateBar.value?.focus(); // 누른 버튼이 사라진다
}
async function skipUnsent() {
  markSkipped(unsent.value, true);
  await nextTick();
  undoSkip.value?.querySelector('button')?.focus();
}
function restoreUnsent() {
  markSkipped(skipped.value, false);
  dateBar.value?.focus();
}
function closeSkipped() {
  skipped.value = [];
  dateBar.value?.focus();
}

let typing = 0;
watch(word, () => {
  clearTimeout(typing);
  const id = typing = window.setTimeout(async () => {
    if (tab.value === 'materials' && word.value.trim() !== wordInUrl()) await go({}, true);
    if (typing === id) typing = 0;
  }, 300);
});
// 뒤로 가기로 돌아왔을 때. 치는 중(typing)에는 건드리지 않는다
watch(() => route.fullPath, () => { if (!typing && tab.value === 'materials' && word.value.trim() !== wordInUrl()) word.value = wordInUrl(); });

// ── 단축키: Alt(⌥)+/ = 자료 찾기, Alt(⌥)+[ · ] = 전날 · 다음 날. 글자를 적는 칸에서는 날짜를 옮기지 않는다 ──
async function onKey(e: KeyboardEvent) {
  if (!e.altKey || e.ctrlKey || e.metaKey || e.isComposing || !data.value || document.querySelector('dialog[open]')) return;
  if (e.code === 'Slash') {
    e.preventDefault();
    if (tab.value !== 'materials') await go({ tab: 'materials' });
    await nextTick();
    const input = document.querySelector<HTMLInputElement>('#eia-find');
    input?.focus();
    input?.select();
  } else if ((e.code === 'BracketLeft' || e.code === 'BracketRight') && tab.value === 'today' && !(e.target as Element).closest?.('input, textarea')) {
    e.preventDefault();
    await step(e.code === 'BracketLeft' ? -1 : 1);
    await nextTick();
    dateBar.value?.focus();
  }
}

const panel = useTemplateRef<HTMLElement>('panel');
function retry() {
  panel.value?.focus(); // 「다시 시도」가 사라지므로 결과가 나올 자리로
  void load();
}

let turn = 0; // 겹쳐 부르면 마지막 것만 화면을 바꾼다
async function load() {
  const mine = ++turn;
  loading.value = true;
  error.value = null;
  void checkDay();
  try {
    const next = await loadEiaStudy();
    if (mine === turn) data.value = next;
  } catch (e) {
    if (mine === turn) error.value = errMsg(e); // 이미 보던 자료가 있으면 그대로 두고 알리기만 한다
  } finally {
    if (mine === turn) loading.value = false;
  }
}

/** 인터넷이 돌아오면 못 받은 자료를 저절로 다시 받는다 */
function again() {
  if (error.value && !loading.value) void load();
}

/** 그리다가 난 오류는 빈 화면 대신 까닭과 「다시 시도」로 보인다. 단추를 누르다 난 오류는 화면을 그대로 둔다 */
onErrorCaptured((e, _, info) => {
  console.error(e);
  if (!/setup function|render function|component update|runtime-(0|1|15)$/.test(info)) return false;
  data.value = null;
  error.value = '자료를 화면에 그리지 못했습니다. 다시 시도해도 같으면 자료를 새로 올려야 합니다. 적어 둔 기록은 그대로 있습니다.';
  return false;
});

let timer = 0;
let ticking = 0;
// 새 탭으로 연 문서가 「환평준비로」를 누르면 묻는다. 답이 있으면 문서 탭이 닫히고 이 탭이 남는다
let channel: BroadcastChannel | undefined;
onMounted(() => {
  channel = new BroadcastChannel(APP_CHANNEL);
  channel.onmessage = (e) => { if (e.data === 'ask') channel?.postMessage('here'); };
  void load();
  timer = window.setInterval(checkDay, 60_000);
  ticking = window.setInterval(() => { clock.value = Date.now(); }, 5000);
  window.addEventListener('focus', checkDay);
  document.addEventListener('visibilitychange', checkDay);
  window.addEventListener('asura:refresh', load);
  window.addEventListener('online', again);
  window.addEventListener('storage', onStorage);
  window.addEventListener('popstate', onPop, true); // 라우터보다 먼저
  document.addEventListener('keydown', onKey);
});
onUnmounted(() => {
  channel?.close();
  window.clearInterval(timer);
  window.clearInterval(ticking);
  clearTimeout(typing);
  window.removeEventListener('storage', onStorage);
  window.removeEventListener('popstate', onPop, true);
  document.removeEventListener('keydown', onKey);
  window.removeEventListener('focus', checkDay);
  document.removeEventListener('visibilitychange', checkDay);
  window.removeEventListener('asura:refresh', load);
  window.removeEventListener('online', again);
});
</script>

<template>
  <div class="relative mx-auto max-w-6xl space-y-4 p-4 break-keep wrap-break-word max-sm:space-y-2 max-sm:pt-2 sm:p-6">
    <PageHeader title="환평준비">
      <template #subtitle>
        <!-- 자료를 읽기 전에도 같은 길이로 자리를 잡아 둔다. 폰에서는 도움말 창에 있다 -->
        <p :class="['text-xs text-muted-foreground max-sm:hidden', !data && 'invisible']">자료 갱신 {{ data ? formatWibShort(data.builtAt) : '00. 00. 오전 00:00' }}</p>
      </template>
      <template #controls>
        <div class="flex flex-wrap gap-1 rounded-lg border border-border bg-card p-1 max-sm:p-0.5" role="tablist" aria-label="환평준비 화면" @keydown="onTabKey">
          <button
            v-for="t in TABS" :id="`eia-tab-${t.key}`" :key="t.key" type="button" role="tab" aria-controls="eia-panel"
            :aria-selected="tab === t.key" :tabindex="tab === t.key ? 0 : -1"
            :class="cn('min-h-9 rounded-md border px-3 py-1.5 text-sm font-medium transition-colors pointer-coarse:min-h-11',
                       tab === t.key ? 'border-primary bg-primary-soft font-semibold text-primary forced-colors:outline-2 forced-colors:outline-[Highlight]' : 'border-transparent text-foreground hover:bg-secondary')"
            @click="go({ tab: t.key })"
          >{{ t.label }}<Badge v-if="t.key === 'today' && tab !== 'today' && timing" :variant="timing.late ? 'warning' : 'info'" class="ml-2 tabular-nums">{{ timing.date === today ? '' : `${shortDay(timing.date)} ` }}{{ timing.text }}</Badge></button>
        </div>
        <button type="button" :class="[SMALL_BTN, 'max-sm:justify-center']" title="도움말" aria-haspopup="dialog" @click="help"><CircleHelp aria-hidden="true" /><span class="max-sm:sr-only">도움말</span></button>
      </template>
    </PageHeader>

    <div id="eia-panel" ref="panel" tabindex="-1" role="tabpanel" :aria-labelledby="`eia-tab-${tab}`">
      <DataState :loading="loading && !data" :error="data ? null : error" show-loading skeleton-class="h-64" @retry="retry">
        <template v-if="data">
          <div v-if="error" role="alert" :class="[NOTICE, 'mb-4']">
            <p>새 자료를 불러오지 못해 앞서 연 자료를 보입니다. {{ error }}</p>
            <button type="button" :class="SMALL_BTN" @click="retry">다시 시도</button>
          </div>
          <div v-if="tab === 'today'" class="space-y-4 max-sm:space-y-3">
            <p v-if="badDate" role="status" :class="NOTICE">{{ badDate }}</p>
            <div v-if="held && held === date" :class="NOTICE">
              <p role="status">자정이 지나 오늘은 {{ shortDay(today) }}입니다. {{ shortDay(held) }} 기록{{ unsentState(held) === 'changed' ? '이 복사한 뒤 바뀌어' : '을 아직 다 보내지 않아' }} 이 화면을 그대로 두었습니다.</p>
              <button type="button" :class="SMALL_BTN" @click="jump(today)">{{ shortDay(today) }} 화면으로</button>
            </div>
            <div v-else-if="unsent.length" :class="NOTICE">
              <p role="status">{{ unsentText }} 있습니다.<b v-if="soon" class="font-semibold">{{ ' ' + soon }}</b></p>
              <div ref="unsentList" class="flex flex-wrap gap-2">
                <p v-for="d in allUnsent ? unsent : unsent.slice(0, FIRST)" :key="d" class="flex w-full flex-wrap items-center gap-x-3 gap-y-1">
                  <button type="button" :class="SMALL_BTN" :aria-describedby="`eia-left-${d}`" @click="openRecord(d)">{{ shortDay(d) }} 기록 열기</button>
                  <span :id="`eia-left-${d}`" class="text-sm">{{ leftOf(d) }}</span>
                </p>
                <button v-if="!allUnsent && unsent.length > FIRST" type="button" :class="SMALL_BTN" @click="showAllUnsent">나머지 {{ unsent.length - FIRST }}일 보기</button>
                <button type="button" :class="TEXT_BTN" @click="skipUnsent">{{ unsent.length > 1 ? `${unsent.length}일치 모두 보내지 않고 넘기기` : '보내지 않고 넘기기' }}</button>
              </div>
            </div>
            <div v-if="lost.length" :class="NOTICE">
              <p role="status" class="min-w-0 flex-1 basis-60">보내지 않은 {{ lost.map(shortDay).join(', ') }} 기록은 14일이 지나 이 기기에서 지워졌습니다. 학습 기록에 남기려면 환평 봇에 직접 적어 보내세요.</p>
              <button type="button" :class="SMALL_BTN" aria-label="지워진 기록 알림 닫기" @click="closeLost">닫기</button>
            </div>
            <div v-if="skipped.length" ref="undoSkip" class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-card px-4 py-3 text-sm sm:px-5">
              <p role="status">{{ skipped.length > 1 ? `${skipped.length}일치` : shortDay(skipped[0]) }} 기록을 보내지 않고 넘겼습니다. 적은 값은 남아 있습니다.</p>
              <div class="flex flex-wrap gap-2">
                <button type="button" :class="SMALL_BTN" @click="restoreUnsent">넘기기 취소</button>
                <button type="button" :class="TEXT_BTN" aria-label="넘김 알림 닫기" @click="closeSkipped">닫기</button>
              </div>
            </div>
            <EiaDateBar ref="dateBar" :data="data" :date="date" :today="today" :held="!!held && held === date" :min="range!.min" :max="range!.max" :timing="tab === 'today' ? timing : null" @step="step" @timed="openTimed" @date="d => go({ d })" />
            <EiaToday
              ref="todayTab"
              :key="date + data.builtAt" :data="data" :date="date" :today="today" :held="!!held && held === date"
              @date="jump" @record="openRecord" @materials="jumpTab('materials')" @plan="jumpTab('plan')"
            />
          </div>
          <KeepAlive><EiaPlan v-if="tab === 'plan'" :data="data" :today="today" @date="jump" /></KeepAlive>
          <EiaMaterials v-if="tab === 'materials'" v-model:word="word" :data="data" />
        </template>
      </DataState>
    </div>
    <EiaHelp :updated="data ? formatWibShort(data.builtAt) : undefined" />
  </div>
</template>
