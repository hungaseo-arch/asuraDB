<script setup lang="ts">
// ② 계획 — 단계, 그 아래 접는 카드 5개(모의와 목표 점수 · 시험 일정 · 법령 확인 · 날짜별 볼 자료 · 주차표)
import { computed, ref } from 'vue';
import { ChevronDown } from 'lucide-vue-next';
import Badge from '@/components/ui/Badge.vue';
import { cn } from '@/lib/utils';
import EiaFold from '@/components/eia/EiaFold.vue';
import EiaRefs from '@/components/eia/EiaRefs.vue';
import { daysBetween, obsidianUrl, openDoc, shortDay, type EiaStudy } from '@/lib/eiaStudy';

const props = defineProps<{ data: EiaStudy; today: string }>();
const plan = computed(() => props.data.plan);

type When = 'past' | 'now' | 'next';
const when = (from: string, to: string): When => (to < props.today ? 'past' : from <= props.today ? 'now' : 'next');
const nextEvent = computed(() => plan.value.events.find(e => e.days[e.days.length - 1] >= props.today));

// 오늘이나 다음 공부일을 펼쳐 둔다
const nextDay = props.data.start.days.find(d => d.date >= props.today);
const opened = ref(nextDay?.date ?? '');
const count = (d: EiaStudy['start']['days'][number]) => [
  d.cards.length && `카드 ${d.cards.join('·')}`, d.items.length && `100선 ${d.items.join('·')}`, d.extra.length && `보강 ${d.extra.join('·')}`,
].filter(Boolean).join(' / ');

// 접힌 카드에 보일 한 줄
const nextLaw = computed(() => plan.value.laws.find(l => l.date >= props.today));
const thisWeek = computed(() => props.data.weeks.find(w => when(w.from, w.to) === 'now'));
const eventDays = (e: EiaStudy['plan']['events'][number]) => e.days.map(shortDay).join(', ');
const lawDay = (l: EiaStudy['plan']['laws'][number]) => shortDay(l.date) + (l.week ? ' 주' : '');
const dDay = (d: string) => { const n = daysBetween(props.today, d); return n > 0 ? `D-${n}` : n === 0 ? 'D-day' : ''; };

const CARD = 'rounded-xl border border-border bg-card p-4 sm:p-5';
const H2 = 'text-base font-bold text-foreground';
const TH = 'py-1.5 pr-3 text-left text-xs font-medium text-muted-foreground';
</script>

<template>
  <div class="space-y-4">
    <section :class="CARD">
      <div class="flex flex-wrap items-baseline justify-between gap-2">
        <h2 :class="H2">6단계 · {{ plan.span.hours }}시간</h2>
        <button type="button" class="text-sm text-primary hover:underline" @click="openDoc('plan')">계획 원문</button>
      </div>
      <!-- 막대 길이 = 배정 시간 -->
      <div class="mt-3 hidden gap-1 sm:flex" aria-hidden="true">
        <div
          v-for="p in plan.phases" :key="p.no" :style="{ flex: `${p.hours} 1 0` }"
          :class="cn('min-w-12 rounded-md px-2 py-2 text-center text-xs',
                     when(p.from, p.to) === 'now' ? 'bg-primary font-semibold text-primary-foreground'
                     : when(p.from, p.to) === 'past' ? 'bg-secondary text-muted-foreground' : 'bg-primary-soft text-primary-soft-foreground')"
        >{{ p.no }}<span class="block tabular-nums">{{ p.hours }}h</span></div>
      </div>
      <ol class="mt-3 divide-y divide-border">
        <li v-for="p in plan.phases" :key="p.no" class="grid gap-x-4 gap-y-1 py-3 text-sm sm:grid-cols-[200px_minmax(0,1fr)]">
          <div>
            <p class="font-semibold">{{ p.no }} {{ p.name }} <Badge v-if="when(p.from, p.to) === 'now'" variant="info">진행 중</Badge></p>
            <p class="text-xs tabular-nums text-muted-foreground">{{ shortDay(p.from) }} ~ {{ shortDay(p.to) }} · {{ p.hours }}시간</p>
          </div>
          <ul class="list-disc space-y-0.5 pl-4"><li v-for="b in p.body" :key="b">{{ b }} <button v-if="b.includes('핵심카드 20장')" type="button" class="text-primary hover:underline" @click="openDoc('cards')">카드 20장 보기</button></li></ul>
        </li>
      </ol>
    </section>

    <EiaFold title="모의·점검과 목표 점수" :hint="nextEvent ? `다음 ${eventDays(nextEvent)} ${nextEvent.label}` : '모두 마침'">
      <template v-if="nextEvent" #badge><Badge variant="info">{{ dDay(nextEvent.days[0]) || '진행 중' }}</Badge></template>
      <table class="w-full text-sm">
        <thead><tr class="border-b border-border"><th :class="TH">날짜</th><th :class="TH">내용</th><th :class="TH">목표</th></tr></thead>
        <tbody>
          <tr v-for="e in plan.events" :key="e.days[0]" :class="cn('border-b border-border align-top', e.days[e.days.length - 1] < today && 'text-muted-foreground')">
            <td class="whitespace-nowrap py-2 pr-3 tabular-nums">{{ eventDays(e) }}</td>
            <td class="py-2 pr-3">{{ e.label }} <Badge v-if="e === nextEvent" variant="info">{{ dDay(e.days[0]) || '진행 중' }}</Badge></td>
            <td class="py-2">{{ e.goal ?? '–' }}</td>
          </tr>
        </tbody>
      </table>
    </EiaFold>

    <EiaFold title="접수·시험·면접(KST)" :hint="`${plan.exam.round} 필기 ${shortDay(plan.exam.date)}`">
      <template v-if="dDay(plan.exam.date)" #badge><Badge variant="info">{{ dDay(plan.exam.date) }}</Badge></template>
      <dl class="divide-y divide-border text-sm">
        <div v-for="r in plan.exam.rows" :key="r.item" class="grid gap-x-3 break-keep py-2 sm:grid-cols-[220px_minmax(0,1fr)]">
          <dt class="text-muted-foreground">{{ r.item }}</dt><dd>{{ r.when }}</dd>
        </div>
      </dl>
      <ul class="mt-2 list-disc space-y-1 pl-4 text-xs text-muted-foreground"><li v-for="n in plan.exam.notes" :key="n">{{ n }}</li></ul>
      <p v-if="plan.exam.url" class="mt-3"><a :href="plan.exam.url" target="_blank" rel="noopener" class="text-sm text-primary hover:underline">공고 원문</a></p>
    </EiaFold>

    <EiaFold title="법령 확인일" :hint="nextLaw ? `다음 ${lawDay(nextLaw)}` : '모두 마침'">
      <dl class="divide-y divide-border text-sm">
        <div v-for="l in plan.laws" :key="l.date" :class="cn('grid gap-x-3 break-keep py-2 sm:grid-cols-[220px_minmax(0,1fr)]', l.date < today && 'text-muted-foreground')">
          <dt class="tabular-nums">{{ lawDay(l) }}</dt><dd>{{ l.what }}</dd>
        </div>
      </dl>
    </EiaFold>

    <EiaFold title="날짜별 볼 자료 제안" :hint="nextDay ? `${nextDay.date === today ? '오늘' : '다음'} ${shortDay(nextDay.date)} ${nextDay.subject} · ${count(nextDay)}` : '모두 지남'">
      <ul class="divide-y divide-border text-sm">
        <li v-for="d in data.start.days" :key="d.date" :class="d.date < today && 'text-muted-foreground'">
          <button type="button" class="grid w-full grid-cols-[72px_56px_minmax(0,1fr)_16px] items-baseline gap-x-2 py-2 text-left" :aria-expanded="opened === d.date" @click="opened = opened === d.date ? '' : d.date">
            <span class="tabular-nums">{{ shortDay(d.date) }}</span><b>{{ d.subject.replace(' 과목', '') }}</b><span>{{ count(d) }}</span>
            <ChevronDown :size="14" :class="cn('self-center transition-transform', opened === d.date && 'rotate-180')" />
          </button>
          <EiaRefs v-if="opened === d.date" :data="data" :refs="d" class="mb-2 rounded-lg bg-secondary px-3" />
        </li>
      </ul>
      <p class="mt-3"><button type="button" class="text-sm text-primary hover:underline" @click="openDoc('start')">시작 기준</button></p>
    </EiaFold>

    <EiaFold :title="`${data.weeks.length}주 주차표`" :hint="thisWeek && `이번 주 ${thisWeek.no}주차 · ${shortDay(thisWeek.from)} ~ ${shortDay(thisWeek.to)}`">
      <div class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead><tr class="border-b border-border"><th :class="TH">주차</th><th :class="TH">기간</th><th :class="TH">단계</th><th :class="cn(TH, 'min-w-52')">계획</th><th :class="cn(TH, 'min-w-32')">진도율</th></tr></thead>
          <tbody>
            <tr
              v-for="w in data.weeks" :key="w.no" :aria-current="when(w.from, w.to) === 'now' ? 'date' : undefined"
              :class="cn('border-b border-border align-top', when(w.from, w.to) === 'now' && 'bg-primary-soft font-semibold', when(w.from, w.to) === 'past' && 'text-muted-foreground')"
            >
              <td class="py-2 pl-2 pr-3 tabular-nums">{{ w.no }}</td>
              <td class="whitespace-nowrap py-2 pr-3 tabular-nums">{{ shortDay(w.from) }} ~ {{ shortDay(w.to) }}</td>
              <td class="py-2 pr-3 tabular-nums">{{ w.phase }}</td>
              <td class="py-2 pr-3">{{ w.plan }}</td>
              <td class="py-2">{{ w.rate || (w.done ? '완료' : when(w.from, w.to) === 'past' ? '기록 없음' : '–') }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="mt-3"><a :href="obsidianUrl(data.vault, data.paths.weeks)" class="text-sm text-primary hover:underline">진도기록 원문</a></p>
    </EiaFold>
  </div>
</template>
