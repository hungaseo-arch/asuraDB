<script setup lang="ts">
// 자료 — 찾기 · 볼 순서 · 과목 지도(시험범위 → 빈출 주제 → 볼 자료 → 보강할 것) · 핵심카드 · 요약서와 음원 · 법령 · 비교와 진단 · 기록 · 수집함.
// 노트에 있는 학습 자료는 모두 여기서 열린다. 노트 앱으로 나가는 링크를 두지 않는다.
import { computed, nextTick, ref } from 'vue';
import { ChevronDown, Map as MapIcon } from 'lucide-vue-next';
import Badge from '@/components/ui/Badge.vue';
import EiaFold from '@/components/eia/EiaFold.vue';
import EiaLink from '@/components/eia/EiaLink.vue';
import EiaListen from '@/components/eia/EiaListen.vue';
import EiaMapModal from '@/components/eia/EiaMapModal.vue';
import EiaRefs from '@/components/eia/EiaRefs.vue';
import { CARD, H2, TEXT_BTN, chip } from '@/components/eia/ui';
import { cn } from '@/lib/utils';
import { docHref, docUrl, shortDay, summaryHref, type EiaStudy, type MapRow } from '@/lib/eiaStudy';

const props = defineProps<{ data: EiaStudy }>();
const epOf = (n: number) => `ep${String(n).padStart(2, '0')}`;
// PC 에서는 목록을 펼쳐 두고, 폰에서는 접어 길이를 줄인다
const wide = window.matchMedia('(min-width: 1024px)').matches;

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
    { href: docUrl('pdf/mock'), label: '3과목 보완모의', what: 'PDF, 6문제' },
  ] },
  { title: '계획·기록', hint: `학습계획, 진도 기록${props.data.checks.length ? `, 주간점검 ${props.data.checks.length}건` : ''}`, list: [
    doc('plan', '학습계획', '6단계 전체'), doc('weeks', '주차별 진도기록', '주마다 진도율'), doc('ledger', '일일 진도원장', '날마다 한 일'),
    ...props.data.checks.map(d => doc(`check${d.replace(/-/g, '')}`, `주간점검 ${shortDay(d)}`, '지난주 평가와 다음 주 배정')),
  ] },
]);

const figure = ref<InstanceType<typeof EiaMapModal>>();

// ── 과목 지도 ──
const period = ref(1);
const gapOnly = ref(false);
const opened = ref('');
const map = computed(() => props.data.maps.find(m => m.period === period.value)!);
const keyOf = (r: MapRow) => `${r.scope}|${r.topic}`;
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
  word.value = '';
  period.value = p;
  gapOnly.value = false;
  opened.value = keyOf(r);
  await nextTick();
  document.getElementById('eia-map')?.focus();
}

// ── 찾기 ── 이름이나 번호로. 숫자만 적으면 그 번호의 100선과 카드가 나온다
interface Hit { key: string; kind: string; text: string; href?: string; ep?: string; open?: () => void }
const word = ref('');
const norm = (s: string) => s.toLowerCase().replace(/\s+/g, '');
const all = computed<(Hit & { no?: number })[]>(() => {
  const { items, cards, extra, episodes, maps } = props.data;
  return [
    ...ORDER.map(d => ({ key: d.href, kind: '문서', text: d.label, href: d.href })),
    ...GROUPS.value.flatMap(g => g.list.map(d => ({ key: d.href, kind: g.title.split('·')[0], text: d.label, href: d.href }))),
    ...cards.map(c => ({ key: `c${c.no}`, kind: '핵심카드', no: c.no, text: `카드 ${c.no}. ${c.title}`, href: docHref('cards', `c${c.no}`) })),
    ...items.map(i => ({ key: `i${i.no}`, kind: '100선', no: i.no, text: `${i.no}. ${i.title}`, href: summaryHref(epOf(i.ep), i.no) })),
    ...extra.map(e => ({ key: `s${e.no}`, kind: '보강 분야', text: e.title, href: docHref('extra', `s${e.no}`) })),
    ...episodes.filter(e => e.summary).map(e => ({ key: `e${e.ep}`, kind: '요약서', text: `${e.ep} ${e.name}`, href: summaryHref(e.ep) })),
    ...episodes.filter(e => e.script).map(e => ({ key: `t${e.ep}`, kind: '대본', text: `${e.ep} ${e.name}`, href: docHref(`script${e.ep.slice(2)}`) })),
    ...episodes.filter(e => e.chapters).map(e => ({ key: `a${e.ep}`, kind: '음원', text: `${e.ep} ${e.name}`, ep: e.ep })),
    ...maps.flatMap(m => m.rows.map(r => ({ key: `m${m.period}${keyOf(r)}`, kind: '과목 지도', text: `${m.subject} · ${r.topic}`, open: () => void showTopic(m.period, r) }))),
  ];
});
const hits = computed(() => {
  const w = norm(word.value);
  if (!w) return [];
  return /^\d+$/.test(w) ? all.value.filter(h => h.no === Number(w)) : all.value.filter(h => norm(h.text).includes(w));
});

// ── 수집함 ──
const gaps = computed(() => props.data.maps
  .map(m => ({ subject: m.subject, list: m.rows.filter(r => r.gap).map(r => ({ topic: r.topic, gap: r.gap })) }))
  .filter(g => g.list.length));
const gapCount = computed(() => gaps.value.reduce((n, g) => n + g.list.length, 0));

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
      <div class="form-field max-w-xl">
        <label id="eia-find-l" for="eia-find">자료 찾기</label>
        <input id="eia-find" v-model="word" type="search" autocomplete="off" placeholder="주제나 번호, 예) 스코핑 · 21">
      </div>
      <p class="sr-only" role="status">{{ word.trim() ? `${hits.length}건` : '' }}</p>

      <div v-if="word.trim()" class="mt-3">
        <p v-if="!hits.length" class="text-sm">「{{ word.trim() }}」에 맞는 자료가 없습니다. 짧은 낱말이나 문항 번호로 다시 찾아보세요.</p>
        <template v-else>
          <p class="text-sm tabular-nums text-muted-foreground">{{ hits.length }}건</p>
          <ul class="divide-y divide-border">
            <li v-for="h in hits" :key="h.key" class="flex flex-wrap items-baseline gap-x-3 py-2 pointer-coarse:py-0.5">
              <span class="w-16 shrink-0 text-xs text-muted-foreground">{{ h.kind }}</span>
              <EiaLink v-if="h.href" :href="h.href" class="min-w-0 flex-1 basis-40">{{ h.text }}</EiaLink>
              <EiaListen v-else-if="h.ep" :ep="h.ep" :label="h.text" class="min-w-0 flex-1 basis-40" />
              <button v-else type="button" :class="[TEXT_BTN, '-ml-2 min-w-0 flex-1 basis-40 text-left']" @click="h.open!()">{{ h.text }}</button>
            </li>
          </ul>
        </template>
      </div>

      <div v-else class="mt-5">
        <h2 :class="H2">볼 순서</h2>
        <ol class="mt-1 divide-y divide-border">
          <li v-for="(d, i) in ORDER" :key="d.href" class="grid grid-cols-[1.25rem_minmax(0,1fr)] items-baseline gap-x-3 py-2 text-sm pointer-coarse:py-0.5 sm:grid-cols-[1.25rem_11rem_minmax(0,1fr)]">
            <span class="text-right font-semibold tabular-nums text-muted-foreground">{{ i + 1 }}</span>
            <EiaLink :href="d.href" class="justify-self-start">{{ d.label }}</EiaLink>
            <span class="text-muted-foreground max-sm:col-start-2 pointer-coarse:max-sm:pb-2">{{ d.what }}</span>
          </li>
        </ol>
      </div>
    </section>

    <section :class="CARD" aria-labelledby="eia-map">
      <div class="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="eia-map" tabindex="-1" :class="H2">과목 지도</h2>
        <button type="button" :class="[TEXT_BTN, '-mr-2']" @click="figure?.open(period)"><MapIcon class="size-4" aria-hidden="true" />지도 그림 보기</button>
      </div>
      <div class="mt-3 flex flex-wrap items-center justify-between gap-3">
        <div class="flex flex-wrap gap-2" role="group" aria-label="과목">
          <button v-for="m in data.maps" :key="m.period" type="button" :aria-pressed="period === m.period" :class="chip(period === m.period)" @click="period = m.period; opened = ''">{{ m.subject }}</button>
        </div>
        <label class="flex items-center gap-2 text-sm pointer-coarse:min-h-11"><input v-model="gapOnly" type="checkbox" class="size-4 accent-primary"> 보강할 것만</label>
      </div>
      <p class="mt-4 text-sm"><b class="font-semibold">{{ map.center }}</b> <span class="text-muted-foreground">{{ map.period }}교시 {{ map.time }}</span></p>
      <p class="mt-1 max-w-[65ch] text-sm">{{ map.first }} <span class="text-muted-foreground">(중심 주제와 첫 문장은 제안)</span></p>

      <div class="mt-4 hidden gap-x-4 border-b border-border py-1.5 text-xs font-medium text-muted-foreground md:grid md:grid-cols-3" aria-hidden="true"><span>빈출 주제 · 문항 수</span><span>볼 자료</span><span>보강할 것</span></div>
      <p v-if="!scopes.length" class="mt-4 text-sm">이 과목에는 보강할 것이 없습니다.</p>
      <div v-for="g in scopes" :key="g.scope" class="mt-4">
        <h3 class="text-sm font-semibold">{{ g.scope }}</h3>
        <ul class="divide-y divide-border text-sm">
          <li v-for="r in g.rows" :key="r.topic" class="py-2">
            <div class="grid items-baseline gap-x-4 md:grid-cols-3">
              <p>{{ r.topic }}</p>
              <div>
                <button v-if="hasDetail(r)" type="button" :class="[TEXT_BTN, '-ml-2 text-left']" :aria-expanded="opened === keyOf(r)" :aria-label="`${r.topic} 볼 자료 ${r.see}`" @click="opened = opened === keyOf(r) ? '' : keyOf(r)">
                  {{ r.see }}<ChevronDown :size="16" :class="cn('shrink-0 transition-transform', opened === keyOf(r) && 'rotate-180')" aria-hidden="true" />
                </button>
                <Badge v-else-if="r.blank" variant="warning">자료 없음</Badge>
                <span v-else>{{ r.see }}</span>
              </div>
              <p v-if="r.gap"><span class="text-muted-foreground md:sr-only">보강할 것 : </span>{{ r.gap }}</p>
            </div>
            <EiaRefs v-if="opened === keyOf(r)" :data="data" :refs="r" class="mt-2 rounded-lg bg-secondary px-3" />
          </li>
        </ul>
      </div>
    </section>

    <EiaFold :title="`핵심카드 ${data.cards.length}장`" hint="답안 뼈대, 제목을 누르면 그 카드로 이동" :open="wide">
      <ol class="gap-x-8 text-sm lg:columns-2">
        <li v-for="c in data.cards" :key="c.no" class="flex break-inside-avoid items-baseline gap-2 border-b border-border py-2 pointer-coarse:py-0.5">
          <span class="w-6 shrink-0 text-right tabular-nums text-muted-foreground">{{ c.no }}</span>
          <EiaLink :href="docHref('cards', `c${c.no}`)" class="min-w-0 flex-1">{{ c.title }}</EiaLink>
        </li>
      </ol>
    </EiaFold>

    <EiaFold :title="`요약서·음원 ${data.episodes.length}편`" hint="100선을 편별로 정리한 글과 소리" :open="wide">
      <ul class="divide-y divide-border text-sm">
        <li v-for="e in data.episodes" :key="e.ep" class="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 py-2">
          <div class="min-w-0 flex-1 basis-56">
            <p><b class="font-semibold">{{ e.ep }}</b> {{ e.name }}</p>
            <p class="text-xs tabular-nums text-muted-foreground">{{ numbers(e.items) }}번<template v-if="e.date"> · 청취일 {{ shortDay(e.date) }}</template></p>
          </div>
          <p class="flex flex-wrap items-center gap-x-5">
            <EiaLink v-if="e.summary" :href="summaryHref(e.ep)"><span class="sr-only">{{ e.ep }} </span>요약서</EiaLink>
            <EiaLink v-if="e.script" :href="docHref(`script${e.ep.slice(2)}`)"><span class="sr-only">{{ e.ep }} </span>대본</EiaLink>
            <EiaListen v-if="e.chapters" :ep="e.ep" />
          </p>
        </li>
      </ul>
    </EiaFold>

    <EiaFold v-for="g in GROUPS" :key="g.title" :title="g.title" :hint="g.hint">
      <ul class="divide-y divide-border text-sm">
        <li v-for="d in g.list" :key="d.href" class="flex flex-wrap items-baseline gap-x-3 py-2 pointer-coarse:py-0.5">
          <EiaLink :href="d.href">{{ d.label }}</EiaLink><span class="text-muted-foreground">{{ d.what }}</span>
        </li>
      </ul>
    </EiaFold>

    <EiaFold title="수집함" :hint="`과목 지도의 「보강할 것」 ${gapCount}건`">
      <div class="grid gap-x-8 gap-y-4 text-sm lg:grid-cols-2">
        <div v-for="g in gaps" :key="g.subject">
          <h3 class="font-semibold">{{ g.subject }} <span class="font-normal tabular-nums text-muted-foreground">{{ g.list.length }}</span></h3>
          <ul class="mt-1 divide-y divide-border">
            <li v-for="x in g.list" :key="x.topic + x.gap" class="py-1.5"><p>{{ x.gap }}</p><p class="text-xs text-muted-foreground">{{ x.topic }}</p></li>
          </ul>
        </div>
      </div>
    </EiaFold>

    <EiaMapModal ref="figure" :maps="data.maps" />
  </div>
</template>
