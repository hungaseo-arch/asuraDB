<script setup lang="ts">
// 자료 — 찾기 · 볼 순서 · 과목 지도(시험범위 → 빈출 주제 → 볼 자료 → 보강할 것) · 핵심카드 · 요약서와 음원 · 법령 · 비교와 진단 · 기록.
// 노트에 있는 학습 자료는 모두 여기서 열린다. 노트 앱으로 나가는 링크를 두지 않는다.
import { computed, nextTick, ref, watch } from 'vue';
import { ChevronDown, Map as MapIcon, X } from 'lucide-vue-next';
import Badge from '@/components/ui/Badge.vue';
import EiaFold from '@/components/eia/EiaFold.vue';
import EiaLink from '@/components/eia/EiaLink.vue';
import EiaMapModal from '@/components/eia/EiaMapModal.vue';
import EiaPin from '@/components/eia/EiaPin.vue';
import EiaRefs from '@/components/eia/EiaRefs.vue';
import { useInText } from '@/components/eia/inText';
import { pins } from '@/components/eia/pins';
import { WORDS } from '@/components/eia/words';
import { CARD, H2, OWN, SMALL_BTN, TEXT_BTN, chip, tie } from '@/components/eia/ui';
import { refsText } from '@/components/eia/refs';
import { cn, escapeRegExp } from '@/lib/utils';
import { docHref, shortDay, shortSubject, summaryHref, type EiaStudy, type MapRow } from '@/lib/eiaStudy';

const props = defineProps<{ data: EiaStudy }>();
/** 찾는 말 — 다른 탭에 다녀와도 남도록 부모가 갖고 있다 */
const word = defineModel<string>('word', { required: true });
const epOf = (n: number) => `ep${String(n).padStart(2, '0')}`;

interface Doc { href: string; label: string; what: string }
const doc = (name: string, label: string, what: string): Doc => ({ href: docHref(name), label, what });

// 처음 보는 차례 그대로
const ORDER = [
  doc('start', '시작 기준', '무엇부터 볼지 정하기'),
  doc('answer', '답안작성기준', '답안 형식과 채점 항목 익히기'),
  doc('sheet', '첫 주 실행지', '첫 주 닷새 문제 쓰기, 인쇄용'),
  doc('cards', '핵심카드 20장', '쓰다가 막힌 답안 뼈대 찾기'),
  doc('items', '100선 목차', '주제별 요약서 찾기'),
  doc('extra', '보강 5개 분야', '100선에 없는 주제 메우기'),
  doc('exams', '기출 출제지도', '회차별 출제 확인하고 문제 고르기'),
];

const GROUPS = computed(() => [
  { title: '법령', hint: '환경영향평가법·시행령·시행규칙과 별표, 답안용 요약', list: [
    doc('act', '환경영향평가법', '법률 요약'), doc('decree', '시행령', '대통령령 요약'), doc('decreetable', '시행령 별표', '대상사업과 협의 시기'),
    doc('rule', '시행규칙', '부령 요약'), doc('ruletable', '시행규칙 별표', '별표 요약'),
    ...Object.entries(props.data.laws).map(([k, label]) => doc(`law${k}`, label, '')),
  ] },
  { title: '비교·진단·모의', hint: '3종 평가 비교, 진단 문제와 채점표, 보완모의', list: [
    doc('compare', '3종 평가 한눈 비교', '전략 · 환경영향 · 소규모'), doc('trend', '기출 출제 빈도분석', '제1~28회'),
    doc('diag', '4과목 진단 문제지', '답 없음'), doc('diagkey', '4과목 진단 채점표', '답 포함, 쓴 뒤에 열기'),
    doc('mock', '3과목 보완모의', '6문제, 답 포함'),
  ] },
  { title: '계획·기록', hint: `학습계획, 진도 기록${props.data.checks.length ? `, 주간점검 ${props.data.checks.length}건` : ''}`, list: [
    doc('plan', '학습계획', '6단계 전체'), doc('weeks', '주차별 진도기록', '주마다 진도율'), doc('ledger', '일일 진도원장', '날마다 한 일'),
    ...props.data.checks.map(d => doc(`check${d.replace(/-/g, '')}`, `주간점검 ${shortDay(d)}`, '지난주 평가와 다음 주 배정')),
  ] },
]);

// ── 200주제 카드 ── 과목 지도와 같은 과목 차례로 묶는다
const topics = computed(() => (props.data.topics ?? []).map(t => ({ ...t, n: t.no.replace(/^0+/, ''), href: docHref(`topic${t.no}`) })));
const topicGroups = computed(() => props.data.maps.map(m => ({ subject: m.subject, list: topics.value.filter(t => shortSubject(t.subject) === shortSubject(m.subject)) })).filter(g => g.list.length));
const BOOK = doc('topics', '200주제 원장', '주제마다 상태, 기한, 카드');

const figure = ref<InstanceType<typeof EiaMapModal>>();

// ── 과목 지도 ──
const period = ref(1);
const gapOnly = ref(false);
const opened = ref('');
const map = computed(() => props.data.maps.find(m => m.period === period.value)!);
const keyOf = (r: MapRow) => `${r.scope}|${r.topic}`;
/** 주제 끝의 숫자는 기출 문항 수다 — '스코핑 22' → '스코핑 22문항' */
const topicOf = (t: string) => tie(t.includes('/') ? t : t.replace(/ (\d+)$/, ' $1문항'));
const scopes = computed(() => {
  const out: { scope: string; rows: MapRow[] }[] = [];
  for (const r of map.value.rows) {
    if (gapOnly.value && !r.gap) continue;
    const last = out[out.length - 1];
    if (last?.scope === r.scope) last.rows.push(r); else out.push({ scope: r.scope, rows: [r] });
  }
  return out;
});
const hasDetail = (r: MapRow) => r.items.length + r.cards.length + r.extra.length + r.laws.length > 0;

async function showTopic(p: number, r: MapRow) {
  period.value = p;
  gapOnly.value = false;
  opened.value = keyOf(r);
  await nextTick();
  // 찾던 말은 그대로 둔다. 연 주제의 줄로 옮긴다
  const at = document.querySelector<HTMLElement>('[data-map] [aria-expanded="true"]') ?? document.getElementById('eia-map');
  at?.focus({ preventScroll: true });
  at?.scrollIntoView({ block: 'center' });
}

// ── 찾기 ── 이름이나 번호로. 숫자만 적으면 그 번호의 100선과 카드가 나온다
const LAW = { act: '환경영향평가법', decree: '시행령', rule: '시행규칙' } as Record<string, string>;
/** 종류마다 먼저 보이는 건수 */
const FIRST = 5;
interface Hit { key: string; kind: string; text: string; /** 찾을 때 볼 글자. 없으면 text */ find?: string; href?: string; open?: () => void }
const norm = (s: string) => s.toLowerCase().replace(/\s+/g, '');
const all = computed<(Hit & { no?: number | string })[]>(() => {
  const { items, cards, extra, episodes, maps, articles } = props.data;
  return [
    ...ORDER.map(d => ({ key: d.href, kind: '문서', text: d.label, href: d.href })),
    ...GROUPS.value.flatMap(g => g.list.map(d => ({ key: d.href, kind: g.title.split('·')[0], text: d.label, href: d.href }))),
    ...maps.flatMap(m => m.rows.map(r => ({ key: `m${m.period}${keyOf(r)}`, kind: '과목 지도', text: `${shortSubject(m.subject)}\u00a0· ${topicOf(r.topic)}`, find: `${r.scope} ${r.topic} ${r.gap}`, open: () => void showTopic(m.period, r) }))),
    ...cards.map(c => ({ key: `c${c.no}`, kind: '핵심카드', no: c.no, text: `카드 ${c.no}. ${c.title}`, href: docHref('cards', `c${c.no}`) })),
    ...(props.data.topicBook ? [{ key: BOOK.href, kind: '문서', text: BOOK.label, href: BOOK.href }] : []),
    ...topics.value.map(t => ({ key: `w${t.no}`, kind: '주제 카드', no: t.no.startsWith('N') ? t.no.toLowerCase() : Number(t.no), text: `주제 ${t.n}. ${t.title}`, href: t.href })),
    ...items.map(i => ({ key: `i${i.no}`, kind: '100선', no: i.no, text: `${i.no}. ${i.title}`, href: summaryHref(epOf(i.ep), i.no) })),
    ...extra.map(e => ({ key: `s${e.no}`, kind: '보강 분야', text: e.title, href: docHref('extra', `s${e.no}`) })),
    ...episodes.filter(e => e.summary).map(e => ({ key: `e${e.ep}`, kind: '요약서', text: `${e.ep} ${e.name}`, href: summaryHref(e.ep) })),
    ...episodes.filter(e => e.script).map(e => ({ key: `t${e.ep}`, kind: '대본', text: `${e.ep} ${e.name}`, href: docHref(`script${e.ep.slice(2)}`) })),
    ...episodes.filter(e => e.audio).map(e => ({ key: `a${e.ep}`, kind: '음원', text: `${e.ep} ${e.name}`, href: e.audio! })),
    ...articles.map(a => ({ key: `l${a.doc}${a.no}`, kind: '조문', text: `${LAW[a.doc] ?? ''} ${a.no} ${a.title}`.trim(), href: docHref(a.doc, a.at) })),
  ];
});
/** 자주 쓰는 영문 용어 — 자료에는 한글로만 적혀 있다 */
const ENGLISH: Record<string, string> = {
  eia: '환경영향평가', sea: '전략환경영향평가', scoping: '스코핑', alternative: '대안', alternatives: '대안', mitigation: '저감', cumulative: '누적',
  cumulativeimpact: '누적', publichearing: '공청회', monitoring: '사후환경영향조사', noise: '소음', odor: '악취', landscape: '경관', carbonneutral: '탄소중립', netzero: '탄소중립', ghg: '온실가스',
};
const korean = computed(() => ENGLISH[norm(word.value)] ?? '');
/** 초성만 적은 말 — 'ㅅㅋㅍ' → 스코핑. 이름에서만 찾는다 */
const INITIALS = 'ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ';
const initials = (s: string) => s.replace(/[가-힣]/g, c => INITIALS[Math.floor((c.charCodeAt(0) - 0xac00) / 588)]);
const byInitials = computed(() => /^[ㄱ-ㅎ]{2,}$/.test(norm(word.value)));
const numberQuery = computed(() => norm(word.value).match(/^(주제(?:카드)?|카드|핵심카드|100선)?제?(n?\d+)(번|문|문항|장)?$/));
const numberKind: Record<string, string> = { 주제: '주제 카드', 주제카드: '주제 카드', 카드: '핵심카드', 핵심카드: '핵심카드', '100선': '100선' };
/** 띄어 쓴 낱말은 순서와 상관없이 모두 들어 있으면 된다 — '수질 기준' → 수질환경기준 */
const exact = computed(() => {
  const words = word.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  if (byInitials.value) return all.value.filter(h => initials(norm(h.text)).includes(norm(word.value)));
  // 번호로 찾기 — 079, 주제 79, N01, 카드 3, 100선 21
  if (numberQuery.value) {
    const [, prefix, id] = numberQuery.value;
    const no = id.startsWith('n') ? `n${String(Number(id.slice(1))).padStart(2, '0')}` : Number(id);
    return all.value.filter(h => h.no === no && (!prefix || h.kind === numberKind[prefix]));
  }
  const having = (list: string[]) => all.value.filter(h => { const text = norm(h.find ?? h.text); return list.every(w => text.includes(w)); });
  const found = having(words);
  return found.length || !korean.value ? found : having([korean.value]);
});
/** 맞는 것이 없으면 글자 차례가 같고 사이에 네 글자까지 낀 제목 — '수질기준' → 수질환경기준 */
const near = computed(() => {
  const chars = [...norm(word.value)];
  if (exact.value.length || numberQuery.value || byInitials.value || chars.length < 3) return [];
  const like = new RegExp(chars.map(escapeRegExp).join('.{0,4}'), 'u');
  return all.value.filter(h => like.test(norm(h.text)));
});
/** 오타 — 맞는 것도 비슷한 것도 없으면 제목 속 낱말 가운데 한 글자(긴 말은 두 글자) 다른 것을 권한다. '스코빙' → 스코핑 */
const words = computed(() => [...new Set(all.value.flatMap(h => (h.find ?? h.text).match(/[가-힣A-Za-z]{2,}/g) ?? []))]);
function distance(a: string, b: string): number {
  let row = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const next = [i];
    for (let j = 1; j <= b.length; j++) next[j] = Math.min(row[j] + 1, next[j - 1] + 1, row[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    row = next;
  }
  return row[b.length];
}
const guess = computed(() => {
  const w = norm(word.value);
  if (w.length < 2 || byInitials.value || hits.value.length || places.value.length) return [];
  const most = w.length < 5 ? 1 : 2;
  return words.value.map(x => ({ x, d: distance(w, x.toLowerCase()) })).filter(g => g.d <= most && g.d < w.length - 1)
    .sort((a, b) => a.d - b.d || Math.abs(a.x.length - w.length) - Math.abs(b.x.length - w.length)).slice(0, 4).map(g => g.x);
});
/** 영문 그대로는 없어 한글 용어로 찾았는지 */
const byKorean = computed(() => !!korean.value && !!hits.value.length && !hits.value.some(h => norm(h.find ?? h.text).includes(norm(word.value))));
const hits = computed(() => (exact.value.length ? exact.value : near.value));
/** 자료 이름이 아니라 화면에 나오는 말을 찾은 것 — 그 뜻을 보인다 */
const meanings = computed(() => { const w = norm(word.value); return w.length < 2 || byInitials.value ? [] : WORDS.filter(x => norm(x.term).includes(w)); });
/** 종류별로 묶는다. 많이 나온 종류는 앞부분만 보이고 나머지는 버튼으로 편다 */
const groups = computed(() => {
  const by = new Map<string, Hit[]>();
  for (const h of hits.value) by.set(h.kind, [...(by.get(h.kind) ?? []), h]);
  return [...by].map(([kind, list]) => ({ kind, list, rest: unfolded.value.includes(kind) ? 0 : Math.max(0, list.length - FIRST) }));
});
// ── 본문에서 찾기 ── 번호로 찾을 때는 제목이면 충분하다
const inText = computed(() => {
  const w = korean.value ? [korean.value] : word.value.trim().split(/\s+/).filter(Boolean);
  return byInitials.value || numberQuery.value || norm(w.join('')).length < 2 ? [] : w;
});
const { places: inBody, state: textState, load: loadText } = useInText(inText);
/** 위의 이름 결과에 이미 나온 자리는 뺀다 */
const places = computed(() => { const shown = new Set(hits.value.map(h => h.href)); return inBody.value.filter(p => !shown.has(p.href)); });
const shownPlaces = ref(FIRST);
/** 문서 이름은 이 화면의 이름을 그대로 쓴다 */
const nameOf = computed(() => new Map([...ORDER, BOOK, ...GROUPS.value.flatMap(g => g.list), ...topics.value.map(t => ({ href: t.href, label: `주제 ${t.n}. ${t.title}` }))].map(d => [d.href, d.label])));
const placeName = (href: string) => {
  const open = href.replace(/&at=.*$/, '');
  return nameOf.value.get(open) ?? `${open.split('/').pop()} 요약서`;
};
async function showPlaces() {
  const from = shownPlaces.value;
  shownPlaces.value += 10;
  await nextTick();
  document.querySelector<HTMLElement>(`[data-places] li:nth-child(${from + 1}) a`)?.focus();
}
/** 읽어 줄 결과 — 제목과 본문을 나눠 센다 */
const said = computed(() => {
  if (!word.value.trim()) return '';
  const inBody = textState.value === 'loading' ? ', 본문 찾는 중' : inText.value.length && textState.value === 'ready' ? `, 본문 ${places.value.length}곳` : '';
  return `${meanings.value.length ? `낱말 뜻 ${meanings.value.length}개, ` : ''}${byKorean.value ? `${korean.value}, ` : ''}${near.value.length ? '비슷한 자료 ' : ''}${hits.value.length}건${inBody}`;
});

// ── 최근에 찾은 말 ── 결과를 열었을 때만 남긴다(치다 만 말은 남기지 않는다)
const RECENT = 'eia_find';
const recent = ref<string[]>((() => { try { return JSON.parse(localStorage.getItem(RECENT) ?? '[]') as string[]; } catch { return []; } })());
function remember() {
  const w = word.value.trim();
  if (!w) return;
  recent.value = [w, ...recent.value.filter(x => x !== w)].slice(0, 5);
  try { localStorage.setItem(RECENT, JSON.stringify(recent.value)); } catch { /* 이번 화면에서만 남는다 */ }
}
function find(w: string) {
  word.value = w;
  document.getElementById('eia-find')?.focus();
}

const unfolded = ref<string[]>([]);
watch(word, () => { unfolded.value = []; shownPlaces.value = FIRST; });
/** ↓ 로 찾기 칸에서 첫 결과로, 결과 사이는 ↑↓ 로 옮긴다. 첫 결과에서 ↑ 면 찾기 칸으로 돌아간다 */
const results = ref<HTMLElement>();
function moveHit(e: KeyboardEvent, step: 1 | -1) {
  const list = [...(results.value?.querySelectorAll<HTMLElement>('li > a, li > button, li > span > a, [data-more]') ?? [])];
  const at = list.indexOf(document.activeElement as HTMLElement);
  const to = at < 0 && step < 0 ? undefined : at + step < 0 ? document.getElementById('eia-find') : list[at + step];
  if (!to) return;
  e.preventDefault();
  to.focus();
}
/** Enter 는 첫 결과로 — 한 번 더 누르면 열린다 */
function toFirst(e: KeyboardEvent) {
  if (e.isComposing || !(hits.value.length || places.value.length)) return;
  remember();
  moveHit(e, 1);
}
async function unfold(kind: string) {
  unfolded.value.push(kind);
  await nextTick();
  // 누른 버튼이 사라지므로 새로 보인 첫 줄로
  document.querySelector<HTMLElement>(`[data-hits="${kind}"] li:nth-child(${FIRST + 1}) :is(a, button)`)?.focus();
}

/** 과목마다 보강할 것이 몇 건인지 */
const gapsIn = (m: EiaStudy['maps'][number]) => m.rows.filter(r => r.gap).length;
const gapCount = computed(() => props.data.maps.reduce((n, m) => n + gapsIn(m), 0));

function numbers(list: number[]): string {
  const s = [...list].sort((a, b) => a - b);
  const out: string[] = [];
  for (let i = 0; i < s.length; i++) {
    const a = s[i];
    while (s[i + 1] === s[i] + 1) i++;
    out.push(a === s[i] ? `${a}` : `${a}~${s[i]}`);
  }
  return out.join('·');
}
</script>

<template>
  <div class="space-y-4">
    <section :class="CARD" aria-labelledby="eia-find-l">
      <div class="form-field relative">
        <label id="eia-find-l" for="eia-find">자료 찾기</label>
        <input id="eia-find" v-model="word" type="search" autocomplete="off" placeholder="예: 스코핑" aria-describedby="eia-find-how" aria-keyshortcuts="Alt+/" :class="['[&::-webkit-search-cancel-button]:hidden', word && 'pr-11!']" @keydown.enter="toFirst" @keydown.down="moveHit($event, 1)">
        <button v-if="word" type="button" class="absolute bottom-0 right-0 grid h-full max-h-11 w-11 place-items-center rounded-md text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground pointer-coarse:min-h-11" aria-label="찾는 말 지우기" @click="find('')"><X class="size-4" aria-hidden="true" /></button>
      </div>
      <p id="eia-find-how" :class="word.trim() ? 'sr-only' : 'mt-1 pl-3 text-xs text-muted-foreground'">초성(ㅅㅋㅍ)이나 번호(21번, 제24조)로도 찾습니다.</p>
      <div v-if="!word.trim() && recent.length" class="mt-2 flex flex-wrap items-center gap-2 pl-3" role="group" aria-labelledby="eia-recent">
        <span id="eia-recent" class="text-xs text-muted-foreground">최근에 찾은 말</span>
        <button v-for="w in recent" :key="w" type="button" :class="[SMALL_BTN, 'max-w-full wrap-anywhere']" @click="find(w)">{{ w }}</button>
      </div>
      <p class="sr-only" role="status">{{ said }}</p>

      <div v-if="word.trim()" ref="results" class="mt-3" @keydown.down.exact="moveHit($event, 1)" @keydown.up.exact="moveHit($event, -1)">
        <dl v-if="meanings.length" class="mb-3 divide-y divide-border rounded-lg bg-secondary px-3 text-sm text-secondary-foreground" aria-label="화면에 나오는 말">
          <div v-for="m in meanings" :key="m.term" class="py-2"><dt class="font-medium">{{ m.term }}</dt><dd>{{ m.what }}</dd></div>
        </dl>
        <p v-if="!hits.length && meanings.length && !(inText.length && textState === 'loading')" class="text-sm">화면에 나오는 말입니다. 이 이름의 자료는 없습니다.</p>
        <p v-else-if="!hits.length && places.length" class="text-sm">「{{ word.trim() }}」에 맞는 자료 이름은 없습니다. 본문에는 있습니다.</p>
        <p v-else-if="!hits.length && inText.length && textState === 'loading'" class="text-sm">맞는 자료 이름이 없어 본문에서 찾는 중입니다.</p>
        <div v-else-if="!hits.length" class="text-sm">
          <p>「{{ word.trim() }}」에 맞는 자료가 없습니다.{{ inText.length && textState === 'ready' ? ' 이름과 번호, 본문(대본 제외)을 모두 찾았습니다.' : '' }}{{ guess.length ? '' : ' 짧은 낱말로 다시 찾거나 목차에서 고르세요.' }}</p>
          <p v-if="!guess.length" class="mt-1 flex flex-wrap gap-x-5"><EiaLink :href="docHref('items')">100선 목차</EiaLink><EiaLink :href="docHref('exams')">기출 출제지도</EiaLink></p>
          <div v-if="guess.length" class="mt-2 flex flex-wrap items-center gap-2" role="group" aria-label="비슷한 말">
            <span>혹시 이 말인가요?</span>
            <button v-for="g in guess" :key="g" type="button" :class="SMALL_BTN" @click="find(g)">{{ g }}</button>
          </div>
        </div>
        <template v-else>
          <p class="text-sm tabular-nums text-muted-foreground">{{ byKorean ? `「${word.trim()}」 대신 한글 용어 「${korean}」 자료를 보입니다. ` : near.length ? `「${word.trim()}」과 똑같은 이름은 없어 비슷한 자료를 보입니다. ` : '' }}{{ hits.length }}건</p>
          <div v-for="g in groups" :key="g.kind" class="mt-3">
            <h2 class="text-sm font-semibold">{{ g.kind }} <span class="font-normal tabular-nums text-muted-foreground">{{ g.list.length }}</span></h2>
            <ul class="divide-y divide-border" :data-hits="g.kind" @click.capture="remember">
              <li v-for="h in g.list.slice(0, g.list.length - g.rest)" :key="h.key" class="py-2 pointer-coarse:py-0.5">
                <span v-if="h.href" class="flex items-center justify-between gap-2"><EiaLink :href="h.href" class="min-w-0">{{ h.text }}</EiaLink><EiaPin :href="h.href" :text="h.text" /></span>
                <button v-else type="button" :class="SMALL_BTN" @click="h.open!()">{{ h.text }}</button>
              </li>
            </ul>
            <button v-if="g.rest" data-more type="button" :class="[SMALL_BTN, 'mt-1']" @click="unfold(g.kind)">{{ g.kind }} {{ g.rest }}건 더 보기</button>
          </div>
        </template>
        <div v-if="places.length" class="mt-4">
          <h2 class="text-sm font-semibold">본문에 나오는 곳 <span class="font-normal tabular-nums text-muted-foreground">{{ places.length }}</span></h2>
          <ul class="divide-y divide-border" data-places @click.capture="remember">
            <li v-for="p in places.slice(0, shownPlaces)" :key="p.key" class="py-2">
              <EiaLink :href="p.href" class="max-w-full wrap-anywhere">{{ placeName(p.href) }}{{ p.head && `, ${p.head}` }}</EiaLink>
              <p v-if="p.piece" class="text-sm wrap-anywhere text-muted-foreground">{{ p.piece[0] }}<mark class="bg-primary-soft font-semibold text-foreground">{{ p.piece[1] }}</mark>{{ p.piece[2] }}<span v-if="p.count > 1" class="whitespace-nowrap tabular-nums"> ({{ p.count }}번 나옴)</span></p>
            </li>
          </ul>
          <button v-if="places.length > shownPlaces" data-more type="button" :class="[SMALL_BTN, 'mt-1']" @click="showPlaces">본문 {{ Math.min(10, places.length - shownPlaces) }}곳 더 보기({{ shownPlaces }}/{{ places.length }})</button>
        </div>
        <div v-if="inText.length && textState === 'fail'" class="mt-3 flex flex-wrap items-center gap-2 text-sm">
          <p role="status">본문은 읽지 못해 이름과 번호로만 찾았습니다.</p>
          <button type="button" :class="SMALL_BTN" @click="loadText">본문 다시 읽기</button>
        </div>
      </div>

      <div v-else class="mt-5">
        <template v-if="pins.length">
          <h2 :class="H2">고정한 자료</h2>
          <ul class="mb-5 mt-1 divide-y divide-border">
            <li v-for="p in pins" :key="p.href" class="flex items-center justify-between gap-2 py-1"><EiaLink :href="p.href" class="min-w-0">{{ p.text }}</EiaLink><EiaPin :href="p.href" :text="p.text" /></li>
          </ul>
        </template>
        <h2 :class="H2">볼 순서</h2>
        <ol class="mt-1 divide-y divide-border">
          <li v-for="(d, i) in ORDER" :key="d.href" class="grid grid-cols-[1.25rem_minmax(0,1fr)_auto] items-center gap-x-3 py-1 text-sm pointer-coarse:py-0.5 sm:grid-cols-[1.25rem_11rem_minmax(0,1fr)_auto]">
            <span class="text-right font-semibold tabular-nums text-muted-foreground">{{ i + 1 }}</span>
            <EiaLink :href="d.href" class="justify-self-start max-[16rem]:col-start-2 max-[16rem]:-col-end-1">{{ d.label }}</EiaLink>
            <span class="text-muted-foreground max-sm:col-start-2 max-sm:-col-end-1 max-sm:row-start-2 pointer-coarse:max-sm:pb-2">{{ d.what }}</span>
            <EiaPin :href="d.href" :text="d.label" class="max-sm:col-start-3 max-sm:row-start-1 max-[16rem]:col-start-2 max-[16rem]:row-start-3 max-[16rem]:-ml-3" />
          </li>
        </ol>
      </div>
    </section>

    <section :class="CARD" aria-labelledby="eia-map" data-map>
      <div class="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="eia-map" tabindex="-1" :class="H2">과목 지도</h2>
        <button type="button" :class="SMALL_BTN" @click="figure?.open(period)"><MapIcon class="size-4" aria-hidden="true" />지도 그림 보기</button>
      </div>
      <div class="mt-3 flex flex-wrap items-center justify-between gap-3">
        <div class="flex flex-wrap gap-2" role="group" aria-label="과목">
          <button v-for="m in data.maps" :key="m.period" type="button" :aria-pressed="period === m.period" :class="chip(period === m.period)" @click="period = m.period; opened = ''">{{ shortSubject(m.subject) }}<span v-if="gapOnly" class="ml-1.5 text-xs font-normal tabular-nums">{{ gapsIn(m) }}건</span></button>
        </div>
        <label class="flex min-h-6 items-center gap-2 text-sm pointer-coarse:min-h-11"><input v-model="gapOnly" type="checkbox" class="size-4 accent-primary"> 보강할 것만(4과목 {{ gapCount }}건)</label>
      </div>
      <p class="mt-4 px-3 text-sm"><b class="font-semibold">{{ map.center }}</b> <span class="text-muted-foreground">{{ map.period }}교시 {{ map.time }}</span></p>
      <p class="mt-1 px-3 text-sm">{{ map.first }} <span class="text-muted-foreground">(중심 주제와 첫 문장은 {{ OWN }})</span></p>
      <p class="mt-1 px-3 text-sm text-muted-foreground">「보강할 것」은 시험에 나왔는데 자료가 아직 없거나 모자란 부분입니다.</p>

      <div class="mt-4 hidden gap-x-4 border-b border-border px-3 py-1.5 text-xs font-medium text-muted-foreground md:grid md:grid-cols-3" aria-hidden="true"><span>빈출 주제 · 문항 수</span><span>볼 자료</span><span>보강할 것</span></div>
      <p v-if="!scopes.length" class="mt-4 px-3 text-sm">이 과목에는 보강할 것이 없습니다.</p>
      <div v-for="g in scopes" :key="g.scope" class="mt-4">
        <h3 class="px-3 text-sm font-semibold">{{ g.scope }}</h3>
        <ul class="divide-y divide-border text-sm">
          <li v-for="r in g.rows" :key="r.topic" class="py-2.5">
            <div class="grid items-baseline gap-x-4 px-3 md:grid-cols-3">
              <p class="wrap-anywhere">{{ topicOf(r.topic) }}</p>
              <div class="min-w-0">
                <button v-if="hasDetail(r)" type="button" :class="[TEXT_BTN, '-ml-2 max-w-full text-left wrap-anywhere']" :aria-expanded="opened === keyOf(r)" :aria-label="`${topicOf(r.topic)} 볼 자료 ${refsText(data, r)}`" @click="opened = opened === keyOf(r) ? '' : keyOf(r)">
                  {{ refsText(data, r) }}<ChevronDown :class="cn('size-4 shrink-0 transition-transform', opened === keyOf(r) && 'rotate-180')" aria-hidden="true" />
                </button>
                <Badge v-else-if="r.blank" variant="warning">자료 없음</Badge>
                <span v-else>{{ r.see }}</span>
              </div>
              <!-- 폰에서는 있다는 것만 알리고 내용은 펼쳤을 때. 모두 모아 보려면 「보강할 것만」 -->
              <p v-if="r.gap && hasDetail(r) && !gapOnly && opened !== keyOf(r)" class="text-xs text-muted-foreground md:hidden">보강할 것 있음</p>
              <p v-if="r.gap" :class="hasDetail(r) && !gapOnly && opened !== keyOf(r) && 'max-md:hidden'"><span class="text-muted-foreground md:sr-only">보강할 것 : </span>{{ r.gap }}</p>
            </div>
            <EiaRefs v-if="opened === keyOf(r)" :data="data" :refs="r" class="mt-2 rounded-lg bg-secondary px-3" />
          </li>
        </ul>
      </div>
    </section>

    <EiaFold :title="`핵심카드 ${data.cards.length}장`" hint="답안 뼈대, 제목을 누르면 그 카드로 이동">
      <ol class="gap-x-8 text-sm lg:columns-2">
        <li v-for="c in data.cards" :key="c.no" class="flex break-inside-avoid items-baseline gap-2 border-b border-border py-2 pointer-coarse:py-0.5">
          <span class="w-6 shrink-0 text-right tabular-nums text-muted-foreground">{{ c.no }}</span>
          <EiaLink :href="docHref('cards', `c${c.no}`)" class="min-w-0 flex-1">{{ c.title }}</EiaLink>
          <EiaPin class="self-center" :href="docHref('cards', `c${c.no}`)" :text="`카드 ${c.no}. ${c.title}`" />
        </li>
      </ol>
    </EiaFold>

    <EiaFold v-if="topics.length || data.topicBook" :title="`200주제 카드 ${topics.length}장`" hint="기출 주제마다 한 장, 만드는 대로 추가">
      <p v-if="data.topicBook" class="flex flex-wrap items-baseline gap-x-3 px-3 text-sm"><EiaLink :href="BOOK.href">{{ BOOK.label }}</EiaLink><span class="text-muted-foreground">{{ BOOK.what }}</span></p>
      <div v-for="g in topicGroups" :key="g.subject" class="mt-4">
        <h3 class="px-3 text-sm font-semibold">{{ shortSubject(g.subject) }} <span class="font-normal tabular-nums text-muted-foreground">{{ g.list.length }}장</span></h3>
        <ol class="gap-x-8 text-sm lg:columns-2">
          <li v-for="t in g.list" :key="t.no" class="flex break-inside-avoid items-baseline gap-2 border-b border-border px-3 py-2 pointer-coarse:py-0.5">
            <span class="w-7 shrink-0 text-right tabular-nums text-muted-foreground">{{ t.n }}</span>
            <EiaLink :href="t.href" class="min-w-0 flex-1">{{ t.title }}</EiaLink>
            <EiaPin class="self-center" :href="t.href" :text="`주제 ${t.n}. ${t.title}`" />
          </li>
        </ol>
      </div>
    </EiaFold>

    <EiaFold :title="`요약서·음원 ${data.episodes.length}편`" hint="음원은 구글 드라이브에서 열림, 문항별 시작 시각은 대본에 있음">
      <ul class="divide-y divide-border text-sm">
        <li v-for="e in data.episodes" :key="e.ep" class="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 px-3 py-2.5">
          <div class="min-w-0 flex-1 basis-56">
            <p><b class="font-semibold">{{ e.ep }}</b> {{ e.name }}</p>
            <p class="text-xs tabular-nums text-muted-foreground">{{ numbers(e.items) }}번<template v-if="e.date"> · 청취일 {{ shortDay(e.date) }}</template></p>
          </div>
          <p class="flex flex-wrap items-center gap-x-5">
            <EiaLink v-if="e.summary" :href="summaryHref(e.ep)"><span class="sr-only">{{ e.ep }} </span>요약서</EiaLink>
            <EiaLink v-if="e.script" :href="docHref(`script${e.ep.slice(2)}`)"><span class="sr-only">{{ e.ep }} </span>대본</EiaLink>
            <EiaLink v-if="e.audio" :href="e.audio"><span class="sr-only">{{ e.ep }} </span>듣기</EiaLink>
          </p>
        </li>
      </ul>
    </EiaFold>

    <EiaFold v-for="g in GROUPS" :key="g.title" :title="g.title" :hint="g.hint">
      <ul class="divide-y divide-border text-sm">
        <li v-for="d in g.list" :key="d.href" class="flex flex-wrap items-baseline gap-x-3 px-3 py-2.5 pointer-coarse:py-0.5">
          <EiaLink :href="d.href">{{ d.label }}</EiaLink><span class="text-muted-foreground">{{ d.what }}</span>
        </li>
      </ul>
    </EiaFold>

    <EiaMapModal ref="figure" :maps="data.maps" />
  </div>
</template>
