<script setup lang="ts">
// ② 계획 — 단계, 그 아래 접는 카드 5개(모의와 목표 점수 · 시험 일정 · 법령 확인 · 날짜별 볼 자료 · 주차표)
import { computed, nextTick, ref } from 'vue';
import { ChevronDown } from 'lucide-vue-next';
import Badge from '@/components/ui/Badge.vue';
import { cn } from '@/lib/utils';
import EiaFold from '@/components/eia/EiaFold.vue';
import EiaLink from '@/components/eia/EiaLink.vue';
import EiaScroll from '@/components/eia/EiaScroll.vue';
import EiaRefs from '@/components/eia/EiaRefs.vue';
import { CARD, H2, LINK, SMALL_BTN, TH } from '@/components/eia/ui';
import { refsText } from '@/components/eia/refs';
import { addDays, daysBetween, docHref, shortDay, weekdayIndex, type EiaStudy } from '@/lib/eiaStudy';

const props = defineProps<{ data: EiaStudy; today: string }>();
defineEmits<{ date: [string] }>();
const plan = computed(() => props.data.plan);

type When = 'past' | 'now' | 'next';
const when = (from: string, to: string): When => (to < props.today ? 'past' : from <= props.today ? 'now' : 'next');
const nextEvent = computed(() => plan.value.events.find(e => e.days[e.days.length - 1] >= props.today));

// 펼친 단계 — 막대와 카드가 같이 쓴다. 처음에는 0단계만 펼쳐 둔다(사용자 지정)
const phases = ref(new Set([0]));
/** 카드 머리를 눌러 여닫은 것도 막대에 비춘다 */
function syncPhase(no: number, e: Event) {
  if ((e.target as HTMLDetailsElement).open) phases.value.add(no); else phases.value.delete(no);
}
async function togglePhase(no: number) {
  if (phases.value.delete(no)) return;
  phases.value.add(no);
  await nextTick();
  document.getElementById(`eia-phase-${no}`)?.scrollIntoView({ block: 'nearest' });
}

// 오늘이나 다음 공부일을 펼쳐 둔다
const nextDay = props.data.start.days.find(d => d.date >= props.today);
const opened = ref(nextDay?.date ?? '');

// 접힌 카드에 보일 한 줄
// 주 단위로 정한 확인일은 그 주 월~금으로 보인다
const lawEnd = (l: EiaStudy['plan']['laws'][number]) => (l.week ? addDays(l.date, 4 - weekdayIndex(l.date)) : l.date);
const nextLaw = computed(() => plan.value.laws.find(l => lawEnd(l) >= props.today));
const thisWeek = computed(() => props.data.weeks.find(w => when(w.from, w.to) === 'now'));
const eventDays = (e: EiaStudy['plan']['events'][number]) => e.days.map(shortDay).join(', ');
const lawDay = (l: EiaStudy['plan']['laws'][number]) => (l.week ? `${shortDay(addDays(l.date, -weekdayIndex(l.date)))} ~ ` : '') + shortDay(lawEnd(l));
const dDay = (d: string) => { const n = daysBetween(props.today, d); return n > 0 ? `D-${n}` : n === 0 ? 'D-day' : ''; };
</script>

<template>
  <div class="space-y-4">
    <!-- 단계 그래프는 단계 카드를 보는 동안 위에 붙어 있고, 막대를 누르면 그 단계가 열리고 닫힌다 -->
    <section class="space-y-2">
      <div class="z-10 bg-background [@media(min-height:30rem)]:sticky [@media(min-height:30rem)]:top-0">
        <div :class="CARD">
          <div class="flex flex-wrap items-baseline justify-between gap-x-2">
            <h2 :class="H2">6단계 · {{ plan.span.hours }}시간</h2>
            <EiaLink :href="docHref('plan')">계획 원문</EiaLink>
          </div>
          <!-- 막대 길이 = 배정 시간 -->
          <div class="mt-3 flex flex-wrap gap-0.5 max-[22rem]:-mx-2 max-[22rem]:gap-px sm:gap-1" role="group" aria-label="단계별 배정 시간">
            <button
              v-for="p in plan.phases" :key="p.no" :style="{ flex: `${p.hours} 1 0` }" type="button" :aria-label="`${p.no}단계 ${p.hours}시간, ${p.name}`" :title="`${p.no}단계 ${p.name}`"
              :aria-expanded="phases.has(p.no)" :aria-controls="`eia-phase-${p.no}`" @click="togglePhase(p.no)"
              :class="cn('flex min-h-11 min-w-11 flex-col items-center rounded-md border py-1.5 text-center text-xs transition-colors hover:border-primary sm:min-w-20',
                         when(p.from, p.to) === 'now' ? 'border-primary bg-primary font-semibold text-primary-foreground'
                         : when(p.from, p.to) === 'past' ? 'border-transparent bg-secondary text-muted-foreground' : 'border-transparent bg-primary-soft text-primary-soft-foreground',
                         phases.has(p.no) && 'border-primary')"
            >
              <span>{{ p.no }}단계</span>
              <span class="tabular-nums">{{ p.hours }}<span class="sm:hidden">h</span><span class="max-sm:hidden">시간</span></span>
              <ChevronDown :class="cn('size-3.5 transition-transform', phases.has(p.no) && 'rotate-180')" aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>
      <!-- 거꾸로 Tab 할 때 초점이 위에 붙은 막대 뒤로 숨지 않게 안쪽에도 여백을 준다 -->
      <EiaFold
        v-for="p in plan.phases" :id="`eia-phase-${p.no}`" :key="p.no" :title="`${p.no}단계 ${p.name}`" :hint="`${shortDay(p.from)} ~ ${shortDay(p.to)} · ${p.hours}시간`"
        :open="phases.has(p.no)" class="scroll-mt-44 text-sm [&_:is(a,button,summary)]:scroll-mt-44" @toggle="syncPhase(p.no, $event)"
      >
        <template v-if="when(p.from, p.to) !== 'next'" #badge>
          <Badge v-if="when(p.from, p.to) === 'now'" variant="info">진행 중</Badge><template v-else>· 지남</template>
        </template>
        <ul class="max-w-[75ch] list-disc space-y-1 pl-5">
          <li v-for="b in p.body" :key="b">{{ b }}</li>
        </ul>
        <p v-if="p.body.some(b => b.includes('핵심카드 20장'))" class="mt-3 pl-5"><EiaLink :href="docHref('cards')">핵심카드 20장</EiaLink></p>
      </EiaFold>
    </section>

    <EiaFold title="모의·점검과 목표 점수" :hint="nextEvent ? `다음 ${eventDays(nextEvent)} ${nextEvent.label}` : '모두 마침'">
      <template v-if="nextEvent" #badge><Badge variant="info">{{ dDay(nextEvent.days[0]) || '진행 중' }}</Badge></template>
      <EiaScroll label="모의·점검 일정">
        <table class="w-full text-sm">
          <thead><tr class="border-b border-border"><th :class="TH">날짜</th><th :class="TH">내용</th><th :class="TH">목표</th></tr></thead>
          <tbody>
            <tr v-for="e in plan.events" :key="e.days[0]" :class="cn('border-b border-border align-top', e.days[e.days.length - 1] < today && 'text-muted-foreground')">
              <td class="whitespace-nowrap py-2 pr-3 tabular-nums"><template v-for="(d, i) in e.days" :key="d">{{ i ? ', ' : '' }}<button type="button" :class="LINK" @click="$emit('date', d)">{{ shortDay(d) }}<span class="sr-only"> 화면 열기</span></button></template></td>
              <td class="py-2 pr-3">{{ e.label }} <Badge v-if="e === nextEvent" variant="info">{{ dDay(e.days[0]) || '진행 중' }}</Badge></td>
              <td class="py-2">{{ e.goal ?? '–' }}</td>
            </tr>
          </tbody>
        </table>
      </EiaScroll>
    </EiaFold>

    <EiaFold title="접수·시험·면접(KST)" :hint="`${plan.exam.round} 필기 ${shortDay(plan.exam.date)}`">
      <template v-if="dDay(plan.exam.date)" #badge><Badge variant="info">{{ dDay(plan.exam.date) }}</Badge></template>
      <dl class="divide-y divide-border text-sm">
        <div v-for="r in plan.exam.rows" :key="r.item" class="grid gap-x-3 break-keep py-2 sm:grid-cols-[14rem_minmax(0,1fr)]">
          <dt class="text-muted-foreground">{{ r.item }}</dt><dd>{{ r.when }}</dd>
        </div>
      </dl>
      <ul class="mt-2 list-disc space-y-1 pl-4 text-xs text-muted-foreground"><li v-for="n in plan.exam.notes" :key="n">{{ n }}</li></ul>
      <p v-if="plan.exam.url" class="mt-3"><EiaLink :href="plan.exam.url">공고 원문</EiaLink></p>
    </EiaFold>

    <EiaFold title="법령 확인일" :hint="nextLaw ? `다음 ${lawDay(nextLaw)}` : '모두 마침'">
      <dl class="divide-y divide-border text-sm">
        <div v-for="l in plan.laws" :key="l.date" :class="cn('grid gap-x-3 break-keep py-2 sm:grid-cols-[14rem_minmax(0,1fr)]', lawEnd(l) < today && 'text-muted-foreground')">
          <dt class="tabular-nums">{{ lawDay(l) }}</dt><dd>{{ l.what }}</dd>
        </div>
      </dl>
    </EiaFold>

    <EiaFold title="날짜별 볼 자료 제안" :hint="nextDay ? `${nextDay.date === today ? '오늘' : '다음'} ${shortDay(nextDay.date)} ${nextDay.subject} · ${refsText(data, nextDay)}` : '모두 지남'">
      <ul class="divide-y divide-border text-sm">
        <li v-for="d in data.start.days" :key="d.date" :class="cn('py-1', d.date < today && 'text-muted-foreground')">
          <div :class="cn('rounded-lg', opened === d.date && 'bg-secondary')">
            <button type="button" class="flex w-full items-center gap-3 rounded-lg px-4 py-2.5 text-left transition-colors hover:bg-secondary pointer-coarse:min-h-11" :aria-expanded="opened === d.date" @click="opened = opened === d.date ? '' : d.date">
              <span class="flex min-w-0 flex-1 flex-wrap items-baseline gap-x-3">
                <span class="w-20 tabular-nums">{{ shortDay(d.date) }}</span><b class="min-w-12 font-semibold">{{ d.subject }}</b><span v-if="opened !== d.date" class="min-w-0 wrap-anywhere">{{ refsText(data, d) }}</span>
              </span>
              <ChevronDown :class="cn('size-4 shrink-0 text-muted-foreground transition-transform', opened === d.date && 'rotate-180')" aria-hidden="true" />
            </button>
            <!-- 종류 이름은 날짜와, 자료 이름은 과목과 왼쪽 끝을 맞춘다 -->
            <div v-if="opened === d.date" class="px-4 pb-4 text-foreground">
              <EiaRefs :data="data" :refs="d" class="border-y border-border" />
              <button type="button" :class="SMALL_BTN" class="mt-4 sm:ml-23" @click="$emit('date', d.date)">{{ shortDay(d.date) }} 화면 열기</button>
            </div>
          </div>
        </li>
      </ul>
      <p class="mt-3"><EiaLink :href="docHref('start')">시작 기준</EiaLink></p>
    </EiaFold>

    <EiaFold :title="`${data.weeks.length}주 주차표`" :hint="thisWeek && `이번 주 ${thisWeek.no}주차 · ${shortDay(thisWeek.from)} ~ ${shortDay(thisWeek.to)}`">
      <EiaScroll label="주차표">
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
      </EiaScroll>
      <p class="mt-3 flex flex-wrap gap-x-5"><EiaLink :href="docHref('weeks')">주차별 진도기록</EiaLink><EiaLink :href="docHref('ledger')">일일 진도원장</EiaLink></p>
    </EiaFold>
  </div>
</template>
