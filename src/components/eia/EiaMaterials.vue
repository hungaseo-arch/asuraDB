<script setup lang="ts">
// ④ 자료 — 바로 열기 · 과목 지도(시험범위 → 빈출 주제 → 볼 자료 → 보강할 것) · 핵심카드 · 요약서와 음원 · 수집함
import { computed, ref } from 'vue';
import { ChevronDown } from 'lucide-vue-next';
import Button from '@/components/ui/Button.vue';
import Badge from '@/components/ui/Badge.vue';
import { cn } from '@/lib/utils';
import EiaRefs from '@/components/eia/EiaRefs.vue';
import { obsidianUrl, openDoc, openSummary, shortDay, type EiaStudy, type MapRow } from '@/lib/eiaStudy';

const props = defineProps<{ data: EiaStudy }>();

const period = ref(1);
const gapOnly = ref(false);
const opened = ref<string | null>(null);

const map = computed(() => props.data.maps.find(m => m.period === period.value)!);
const rows = computed(() => (gapOnly.value ? map.value.rows.filter(r => r.gap) : map.value.rows));
const hasDetail = (r: MapRow) => r.items.length + r.cards.length + r.extra.length + r.laws.length > 0;
const DOCS = [
  ['start', '시작 기준'], ['cards', '핵심카드 20장'], ['answer', '답안작성기준'], ['extra', '보강 5개 분야'],
  ['items', '100선 목차'], ['exams', '기출 출제지도'], ['sheet', '첫 주 실행지'],
] as const;
const link = (path: string) => obsidianUrl(props.data.vault, path);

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

const CARD = 'rounded-xl border border-border bg-card p-4 sm:p-5';
const H2 = 'text-base font-bold text-foreground';
const TH = 'py-1.5 pr-3 text-left text-xs font-medium text-muted-foreground';
</script>

<template>
  <div class="space-y-4">
    <section :class="cn(CARD, 'flex flex-wrap items-center gap-2 py-3 sm:py-3')" aria-label="바로 열기">
      <Button v-for="[name, label] in DOCS" :key="name" variant="outline" size="sm" @click="openDoc(name)">{{ label }}</Button>
    </section>

    <section :class="CARD">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex flex-wrap gap-2">
          <button
            v-for="m in data.maps" :key="m.period" type="button" :aria-pressed="period === m.period"
            :class="cn('rounded-md border px-3 py-1.5 text-sm transition-colors',
                       period === m.period ? 'border-primary bg-primary-soft font-semibold text-primary' : 'border-border bg-card text-foreground/80 hover:bg-secondary')"
            @click="period = m.period; opened = null"
          >{{ m.subject }}</button>
        </div>
        <label class="flex items-center gap-2 text-sm"><input v-model="gapOnly" type="checkbox" class="size-4 accent-primary"> 보강할 것만</label>
      </div>
      <div class="mt-4 flex flex-wrap items-baseline justify-between gap-2">
        <h2 :class="H2">{{ map.center }}</h2>
        <a :href="link(map.path)" class="text-sm text-primary hover:underline">지도 그림(옵시디언)</a>
      </div>
      <p class="mt-1 text-sm">{{ map.first }}</p>
      <p class="text-xs text-muted-foreground">{{ map.period }}교시 {{ map.time }} · 중심 주제와 첫 문장은 제안</p>

      <div class="mt-3 overflow-x-auto">
        <table class="w-full min-w-[560px] text-sm">
          <thead><tr class="border-b border-border"><th :class="TH">시험범위</th><th :class="TH">빈출 주제 · 문항 수</th><th :class="TH">볼 자료</th><th :class="TH">보강할 것</th></tr></thead>
          <tbody>
            <template v-for="(r, i) in rows" :key="r.scope + r.topic">
              <tr :class="cn('align-top', opened !== r.topic && 'border-b border-border')">
                <td class="py-2 pr-3 font-semibold">{{ rows[i - 1]?.scope === r.scope ? '' : r.scope }}</td>
                <td class="py-2 pr-3">{{ r.topic }}</td>
                <td class="py-2 pr-3">
                  <button v-if="hasDetail(r)" type="button" class="inline-flex items-center gap-1 text-left text-primary hover:underline" :aria-expanded="opened === r.topic" @click="opened = opened === r.topic ? null : r.topic">
                    {{ r.see }}<ChevronDown :size="14" :class="cn('shrink-0 transition-transform', opened === r.topic && 'rotate-180')" />
                  </button>
                  <Badge v-else-if="r.blank" variant="warning">자료 없음</Badge>
                  <span v-else>{{ r.see }}</span>
                </td>
                <td class="py-2">{{ r.gap || '–' }}</td>
              </tr>
              <tr v-if="opened === r.topic" class="border-b border-border">
                <td />
                <td colspan="3" class="pb-3">
                  <EiaRefs :data="data" :refs="r" class="rounded-lg bg-secondary px-3" />
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
    </section>

    <section :class="CARD">
      <h2 :class="H2">핵심카드 {{ data.cards.length }}장</h2>
      <p class="mt-1 text-xs text-muted-foreground">제목을 누르면 그 카드가 새 탭에 열립니다.</p>
      <ol class="mt-2 gap-x-8 text-sm lg:columns-2">
        <li v-for="c in data.cards" :key="c.no" class="break-inside-avoid border-b border-border">
          <button type="button" class="flex w-full gap-2 py-2 text-left text-primary hover:underline" @click="openDoc('cards', `c${c.no}`)">
            <span class="w-6 shrink-0 text-right tabular-nums">{{ c.no }}</span><span>{{ c.title }}</span>
          </button>
        </li>
      </ol>
    </section>

    <div class="grid items-start gap-4 lg:grid-cols-2">
      <section :class="CARD">
        <h2 :class="H2">요약서·음원 {{ data.episodes.length }}편</h2>
        <ul class="mt-2 divide-y divide-border text-sm">
          <li v-for="e in data.episodes" :key="e.ep" class="flex items-start justify-between gap-3 py-2">
            <div class="min-w-0">
              <p><b>{{ e.ep }}</b> {{ e.name }}</p>
              <p class="text-xs text-muted-foreground">{{ numbers(e.items) }}번<template v-if="e.date"> · 청취일 {{ shortDay(e.date) }}</template></p>
            </div>
            <p class="flex shrink-0 gap-3">
              <button v-if="e.summary" type="button" class="text-primary hover:underline" @click="openSummary(e.ep)">요약서</button>
              <a v-if="e.audio" :href="link(e.audio)" class="text-primary hover:underline">듣기</a>
            </p>
          </li>
        </ul>
      </section>

      <section :class="CARD">
        <h2 :class="H2">수집함 <span class="tabular-nums text-primary">{{ gapCount }}</span></h2>
        <ol class="mt-3 flex gap-1.5 text-center text-xs">
          <li class="flex-1 rounded-md bg-primary-soft px-2 py-2 font-semibold text-primary">1 수집</li>
          <li class="flex-1 rounded-md bg-secondary px-2 py-2 text-muted-foreground">2 원문 대조</li>
          <li class="flex-1 rounded-md bg-secondary px-2 py-2 text-muted-foreground">3 정본 반영</li>
        </ol>
        <p class="mt-2 text-xs text-muted-foreground">과목 지도의 「보강할 것」을 모은 목록. 2·3단계 기록은 노트에 아직 없어 모두 1단계로 표시</p>
        <div v-for="g in gaps" :key="g.subject" class="mt-3 text-sm">
          <h3 class="font-semibold">{{ g.subject }} <span class="font-normal tabular-nums text-muted-foreground">{{ g.list.length }}</span></h3>
          <ul class="mt-1 space-y-1">
            <li v-for="x in g.list" :key="x.topic" class="flex justify-between gap-3"><span>{{ x.gap }}</span><span class="shrink-0 text-xs text-muted-foreground">{{ x.topic }}</span></li>
          </ul>
        </div>
      </section>
    </div>
  </div>
</template>
