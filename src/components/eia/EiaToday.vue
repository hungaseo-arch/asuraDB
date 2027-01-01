<script setup lang="ts">
// ① 오늘 — '여기서 시작'(순서와 볼 자료) 다음은 '자료 없이 꺼내기'. 답·채점 기준은 누르기 전까지 가린다.
import { computed, reactive, ref, watch } from 'vue';
import { ChevronLeft, ChevronRight, Copy, Check as CheckIcon, Eye, EyeOff } from 'lucide-vue-next';
import Button from '@/components/ui/Button.vue';
import Badge from '@/components/ui/Badge.vue';
import EiaRefs from '@/components/eia/EiaRefs.vue';
import { cn } from '@/lib/utils';
import {
  addDays, daysBetween, obsidianUrl, openDoc, openSummary, shortDay, weekdayIndex, weekdayName, type EiaStudy, type Refs,
} from '@/lib/eiaStudy';

const props = defineProps<{ data: EiaStudy; date: string; today: string }>();
defineEmits<{ date: [string]; materials: [] }>();

const plan = computed(() => props.data.plan);
const dday = computed(() => daysBetween(props.date, plan.value.exam.date));
const isWeekend = computed(() => weekdayIndex(props.date) > 4);
const isFriday = computed(() => weekdayIndex(props.date) === 4);
const week = computed(() => props.data.weeks.find(w => w.from <= props.date && props.date <= w.to));
const phase = computed(() => plan.value.phases.find(p => p.no === week.value?.phase));
const sheet = computed(() => props.data.sheet.find(s => s.date === props.date));
const event = computed(() => plan.value.events.find(e => e.days.includes(props.date)));
const episode = computed(() => {
  const a = plan.value.audio.find(x => x.date === props.date);
  return a && props.data.episodes.find(e => e.ep === a.ep);
});

const short = (subject: string) => plan.value.weekdays.slice(0, 4).find(s => subject.includes(s)) ?? subject;
const mapOf = (s: string) => props.data.maps.find(m => m.subject.includes(s));

// ── 과목: 월~목은 고정, 금요일은 직접 고른다 ──
const picked = ref('');
const subject = computed(() => (isWeekend.value ? '' : isFriday.value ? picked.value : plan.value.weekdays[weekdayIndex(props.date)]));
const subjectMap = computed(() => (subject.value ? mapOf(subject.value) : undefined));

// ── 여기서 시작: 시작 기준 노트의 표를 그대로 쓴다 ──
const startDays = computed(() => props.data.start.days);
const beforeStart = computed(() => props.date < startDays.value[0].date);
const dayRow = computed(() => startDays.value.find(d => d.date === props.date));
/** 금요일은 그 주에 본 자료 가운데 고른 과목 것을 다시 본다 */
const refs = computed<Partial<Refs> | undefined>(() => {
  if (!isFriday.value) return dayRow.value;
  const week = startDays.value.find(d => d.date >= addDays(props.date, -4) && d.date < props.date && d.subject === picked.value);
  if (!week || !dayRow.value) return week ?? dayRow.value;
  return { ...week, items: [...dayRow.value.items, ...week.items] };
});
const flow = computed(() => {
  const first = isFriday.value ? ['다시 쓸 과목 고르기'] : [];
  return sheet.value
    ? [...first, '자료 없이 말하기', '실행지 문제 쓰기', '채점하기', '막힌 곳만 자료에서 찾기', '한 줄 기록 보내기']
    : [...first, '자료 없이 말하기', '볼 자료 정독', '백지 복기와 쓰기', '첨삭·누적 복기', '한 줄 기록 보내기'];
});

// ── 60분판 · 240분판 ──
const mode = ref<60 | 240>(props.data.sheet.some(s => s.date >= props.date) ? 60 : 240);
const steps = computed(() => (mode.value === 240
  ? plan.value.daily
  : (sheet.value ?? props.data.sheet[0]).steps));

// ── 꺼내기 ──
const reveal = ref(false);
const showQuote = ref(true);
const recallChecks = computed(() => sheet.value?.checks.filter(c => c.when === '어제') ?? []);
const explainChecks = computed(() => sheet.value?.checks.filter(c => c.when !== '어제') ?? []);

// ── 문제와 채점 ──
const questions = computed(() => {
  const all = sheet.value?.questions ?? [];
  // 문제 번호 첫 글자가 과목 약칭의 첫 글자와 같다(정-단, 국-논 …)
  return sheet.value?.pick.length ? all.filter(q => subject.value && q.code[0] === subject.value[0]) : all;
});
const showRubric = ref(false);
const rubricOf = (code: string) => sheet.value?.rubrics.find(r => r.code === code);
const showRefs = computed(() => sheet.value?.refs && questions.value.some(q => q.code[0] === '제'));

// ── 1분 기록: 이 브라우저 탭에만 임시로 남는다(원장 기록은 봇이 맡는다) ──
interface Draft {
  did: string; total: string; audio: string; min1: string; min2: string; s1: string; s2: string; stuck: string; recall: string;
  marks: Record<string, string>;
}
const DRAFT_KEY = `eia_draft:${props.date}`;
const EMPTY: Draft = { did: '', total: '', audio: '', min1: '', min2: '', s1: '', s2: '', stuck: '', recall: '', marks: {} };
function readDraft(): Draft & { picked?: string } {
  try { return { ...EMPTY, marks: {}, ...JSON.parse(sessionStorage.getItem(DRAFT_KEY) ?? '{}') }; } catch { return { ...EMPTY, marks: {} }; }
}
const saved = readDraft();
picked.value = saved.picked ?? '';
const draft = reactive<Draft>(saved);
watch([draft, picked], () => {
  try { sessionStorage.setItem(DRAFT_KEY, JSON.stringify({ ...draft, picked: picked.value })); } catch { /* 저장 실패 무시 */ }
}, { deep: true });

const clamp = (v: string | number, max: number) => {
  const n = Number(v);
  return v === '' || !Number.isFinite(n) ? '' : String(Math.min(max, Math.max(0, n)));
};
function setMark(code: string, i: number, max: number, el: HTMLInputElement) {
  el.value = clamp(el.value, max);
  draft.marks[`${code}:${i}`] = el.value;
  const marks = rubricOf(code)!.rows.map((_, k) => draft.marks[`${code}:${k}`] ?? '');
  // 모든 칸을 채운 뒤에만 합계를 기록으로 옮긴다 — 덜 채점한 점수가 기록되지 않게
  const total = marks.every(m => m !== '') ? String(marks.reduce((a, m) => a + Number(m), 0)) : '';
  if (code.endsWith('단')) draft.s1 = total; else draft.s2 = total;
}
// 금요일에 과목을 바꾸면 앞서 고른 과목의 점수가 남지 않게 한다
watch(picked, () => { draft.marks = {}; draft.s1 = ''; draft.s2 = ''; showRubric.value = false; });

const defaultDid = computed(() => {
  if (!sheet.value) return '';
  const did = sheet.value.line.split(' | ')[1].replace(/^60분판 /, '');
  return subject.value ? did.replace(/__(?=-)/g, subject.value[0]) : did;
});
const line = computed(() => {
  const s = subject.value || '__';
  const head = sheet.value?.pick.length ? `재작성(과목 ${s})` : s;
  const oneLine = (v: string) => v.replace(/[\s|]+/g, ' ').trim();
  return [
    `${props.date}(${weekdayName(props.date)}) ${head}`,
    `${mode.value}분판 ${oneLine(draft.did) || defaultDid.value || '____'}`,
    episode.value ? `음원 ${episode.value.ep} ${draft.audio || '들음/안 들음'}` : '음원 계획 없음',
    `단답 ${draft.min1 || '__'}분·논술 ${draft.min2 || '__'}분`,
    `단답 ${draft.s1 || '_'}/9·논술 ${draft.s2 || '_'}/25`,
    `막힌 곳 ${oneLine(draft.stuck) || '____'}`,
    `인출 ${draft.recall || '○/×'}`,
    `총 ${draft.total || '__'}분`,
  ].join(' | ');
});

const copyState = ref<'idle' | 'done' | 'fail'>('idle');
async function copyLine() {
  try { await navigator.clipboard.writeText(line.value); copyState.value = 'done'; } catch { copyState.value = 'fail'; }
  setTimeout(() => { copyState.value = 'idle'; }, 2500);
}

// ── 복습 ──
const due = computed(() => props.data.reviews.filter(r => r.due === props.date));
const upcoming = computed(() => props.data.reviews.filter(r => r.due > props.date).slice(0, 3));

const CARD = 'rounded-xl border border-border bg-card p-4 sm:p-5';
const H2 = 'text-base font-bold text-foreground';
const chip = (on: boolean) => cn('rounded-md border px-3 py-1.5 text-sm transition-colors',
  on ? 'border-primary bg-primary-soft font-semibold text-primary' : 'border-border bg-card text-foreground/80 hover:bg-secondary');
</script>

<template>
  <div class="space-y-4">
    <!-- 날짜 띠 -->
    <section :class="cn(CARD, 'flex flex-wrap items-center gap-x-6 gap-y-3 py-3 sm:py-3')">
      <div class="flex items-center gap-1">
        <Button variant="ghost" size="icon" aria-label="전날" @click="$emit('date', addDays(date, -1))"><ChevronLeft /></Button>
        <span class="min-w-24 text-center text-lg font-bold">{{ shortDay(date) }}</span>
        <Button variant="ghost" size="icon" aria-label="다음 날" @click="$emit('date', addDays(date, 1))"><ChevronRight /></Button>
        <Button v-if="date !== today" variant="outline" size="sm" @click="$emit('date', today)">오늘로</Button>
      </div>
      <p class="text-2xl font-bold tabular-nums text-primary">{{ dday > 0 ? `D-${dday}` : dday === 0 ? 'D-DAY' : `D+${-dday}` }}</p>
      <dl class="flex flex-wrap gap-x-6 gap-y-1 text-sm">
        <div v-if="week && phase"><dt class="text-xs text-muted-foreground">{{ week.no }}주차 · {{ phase.no }}단계 {{ phase.name }}</dt><dd>{{ week.plan }}</dd></div>
        <div v-if="subjectMap"><dt class="text-xs text-muted-foreground">과목 · {{ subjectMap.period }}교시 {{ subjectMap.time }}</dt><dd class="font-semibold">{{ subjectMap.subject }}</dd></div>
        <div v-if="episode">
          <dt class="text-xs text-muted-foreground">음원 {{ episode.ep }}</dt>
          <dd class="flex gap-3">
            <a v-if="episode.audio" :href="obsidianUrl(data.vault, episode.audio)" class="text-primary hover:underline">듣기</a>
            <button v-if="episode.summary" type="button" class="text-primary hover:underline" @click="openSummary(episode.ep)">요약서</button>
          </dd>
        </div>
      </dl>
      <Badge v-if="event" variant="warning">{{ event.label }}<template v-if="event.goal"> · {{ event.goal }}</template></Badge>
    </section>

    <p v-if="isWeekend" :class="cn(CARD, 'text-center text-sm text-muted-foreground')">
      토·일은 쉬는 날입니다. 주말에 도래한 복습은 다음 월요일로 넘어갑니다.
    </p>

    <div v-else class="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
      <div class="min-w-0 space-y-4">
        <!-- 시작 전: 준비 세 가지와 첫 공부일만 보여 준다 -->
        <section v-if="beforeStart" :class="cn(CARD, 'border-primary')">
          <div class="flex flex-wrap items-baseline justify-between gap-2">
            <h2 :class="H2">여기서 시작 · 첫 공부는 {{ shortDay(startDays[0].date) }}</h2>
            <button type="button" class="text-sm text-primary hover:underline" @click="openDoc('start')">시작 기준</button>
          </div>
          <p class="mt-1 text-sm">그 전에는 아래 세 가지만 한 번 훑으면 됩니다. 외우지 않아도 됩니다.</p>
          <ol class="mt-3 divide-y divide-border">
            <li v-for="(p, i) in data.start.prep" :key="p.what" class="flex items-center gap-3 py-3 text-sm">
              <span class="grid size-7 shrink-0 place-items-center rounded-full bg-primary-soft font-bold text-primary">{{ i + 1 }}</span>
              <span class="min-w-0 flex-1"><b>{{ p.what }}</b> <span class="text-xs text-muted-foreground">{{ p.min }}</span><span class="block">{{ p.todo }}</span></span>
              <Button v-if="p.cards.length" variant="outline" size="sm" @click="openDoc('cards', `c${p.cards[0]}`)">열기</Button>
              <Button v-else-if="p.what.includes('지도')" variant="outline" size="sm" @click="$emit('materials')">열기</Button>
              <Button v-else variant="outline" size="sm" @click="openDoc('answer')">열기</Button>
            </li>
          </ol>
          <Button class="mt-3" @click="$emit('date', startDays[0].date)">{{ shortDay(startDays[0].date) }} 화면 미리 보기</Button>
        </section>

        <template v-else>
        <!-- 여기서 시작: 순서와 볼 자료 -->
        <section :class="CARD">
          <div class="flex flex-wrap items-baseline justify-between gap-2">
            <h2 :class="H2">여기서 시작</h2>
            <button type="button" class="text-sm text-primary hover:underline" @click="openDoc('start')">시작 기준</button>
          </div>
          <ol class="mt-3 flex flex-wrap gap-x-5 gap-y-2 text-sm">
            <li v-for="(f, i) in flow" :key="f" class="flex items-center gap-2"><span class="grid size-6 shrink-0 place-items-center rounded-full bg-primary-soft text-xs font-bold text-primary">{{ i + 1 }}</span>{{ f }}</li>
          </ol>
          <template v-if="refs">
            <h3 class="mt-4 text-sm font-semibold">볼 자료 <span class="font-normal text-muted-foreground">{{ sheet ? '채점한 뒤, 막힌 곳만' : '정독 60분 · 모자라면 카드 먼저' }}</span></h3>
            <EiaRefs :data="data" :refs="refs" />
          </template>
          <p v-else class="mt-3 text-sm text-muted-foreground">{{ isFriday ? '아래에서 과목을 고르면 이번 주에 본 자료가 나옵니다.' : event ? '모의를 보는 날이라 새 자료가 없습니다.' : '이 날짜의 볼 자료는 아직 정하지 않았습니다. 자료 탭의 과목 지도에서 고르세요.' }}</p>
        </section>

        <!-- 금요일: 과목 고르기 -->
        <section v-if="isFriday" :class="CARD">
          <h2 :class="H2">다시 쓸 과목 고르기</h2>
          <ol v-if="sheet?.pick.length" class="mt-2 list-decimal space-y-0.5 pl-5 text-sm">
            <li v-for="p in sheet.pick" :key="p">{{ p }}</li>
          </ol>
          <p v-else class="mt-1 text-sm text-muted-foreground">{{ plan.weekdays[4] }}</p>
          <div class="mt-3 flex flex-wrap gap-2">
            <button v-for="s in plan.weekdays.slice(0, 4)" :key="s" type="button" :aria-pressed="picked === s" :class="chip(picked === s)" @click="picked = s">{{ s }}</button>
          </div>
        </section>

        <!-- 1. 꺼내기 -->
        <section :class="cn(CARD, 'border-primary')">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h2 :class="H2">자료 없이 꺼내기</h2>
            <Button v-if="recallChecks.length || subjectMap" variant="outline" size="sm" :aria-expanded="reveal" @click="reveal = !reveal">
              <component :is="reveal ? EyeOff : Eye" />{{ reveal ? '가리기' : '말한 뒤 확인' }}
            </Button>
          </div>
          <template v-if="sheet">
            <p class="mt-2 text-sm">{{ sheet.talk }}</p>
            <div v-if="sheet.quote" class="mt-3 flex items-start justify-between gap-3 rounded-lg bg-secondary px-3 py-2 text-sm">
              <p>{{ showQuote ? sheet.quote : '가려 둠. 말한 뒤 다시 열어 확인' }}</p>
              <button type="button" class="shrink-0 text-primary hover:underline" :aria-expanded="showQuote" @click="showQuote = !showQuote">{{ showQuote ? '가리기' : '보기' }}</button>
            </div>
          </template>
          <p v-else-if="subjectMap" class="mt-2 text-sm">
            <b>{{ subjectMap.center }}</b> — 첫 문장, 대제목 3개, 핵심 근거 순서로 말하기
          </p>
          <p v-else class="mt-2 text-sm text-muted-foreground">과목을 고르면 말할 주제가 나옵니다.</p>
          <template v-if="reveal">
            <dl v-for="c in recallChecks" :key="c.code" class="mt-3 border-t border-border pt-3 text-sm">
              <dt class="font-semibold">{{ c.code }} · {{ c.first }}</dt>
              <dd class="mt-1">{{ c.heads }}</dd>
              <dd class="text-muted-foreground">{{ c.basis }}</dd>
            </dl>
            <p v-if="!recallChecks.length && subjectMap" class="mt-3 border-t border-border pt-3 text-sm">
              <span class="text-muted-foreground">첫 문장(제안)</span> {{ subjectMap.first }}
            </p>
          </template>
        </section>

        <!-- 2. 시간 배분 -->
        <section :class="CARD">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h2 :class="H2">시간 배분</h2>
            <div class="flex gap-2">
              <button v-for="m in ([60, 240] as const)" :key="m" type="button" :aria-pressed="mode === m" :class="chip(mode === m)" @click="mode = m">{{ m }}분판</button>
            </div>
          </div>
          <ol class="mt-3 flex flex-wrap gap-1.5 sm:flex-nowrap">
            <li v-for="s in steps" :key="s.name" class="min-w-14 rounded-md bg-primary-soft px-2 py-2 text-center" :style="{ flex: `${s.min} 1 0` }">
              <span class="block break-keep text-xs text-muted-foreground">{{ s.name }}</span>
              <b class="text-sm tabular-nums">{{ s.min }}분</b>
            </li>
          </ol>
          <p v-if="mode === 240" class="mt-2 text-xs text-muted-foreground">현행 학습계획의 배분</p>
        </section>

        <!-- 3. 실행지 -->
        <section v-if="sheet" :class="CARD">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h2 :class="H2">실행지 {{ sheet.no }}일차</h2>
            <button type="button" class="text-sm text-primary hover:underline" @click="openDoc('sheet')">인쇄용(채점표 포함)</button>
          </div>
          <p class="mt-1 text-sm text-muted-foreground">{{ sheet.warm }}</p>
          <p v-if="!questions.length" class="mt-3 text-sm">위에서 과목을 고르면 문제가 나옵니다.</p>
          <article v-for="q in questions" :key="q.code" class="mt-4">
            <h3 class="flex flex-wrap items-center gap-2 text-sm font-semibold">
              {{ q.code }} · {{ q.min }}분 · {{ q.points }}점 <Badge variant="outline">{{ q.tag }}</Badge>
            </h3>
            <p class="mt-1 text-sm leading-relaxed">{{ q.text }}</p>
          </article>

          <Button v-if="questions.length" class="mt-4" :aria-expanded="showRubric" @click="showRubric = !showRubric">
            {{ showRubric ? '채점 기준 가리기' : '다 쓴 뒤 채점하기' }}
          </Button>
          <template v-if="showRubric">
            <div v-for="q in questions" :key="q.code" class="mt-4">
              <h3 class="text-sm font-semibold">{{ q.code }} 채점 <span class="font-normal text-muted-foreground">훈련용 배점<template v-if="rubricOf(q.code)?.basis"> · {{ rubricOf(q.code)!.basis }}</template></span></h3>
              <ul class="mt-1 divide-y divide-border">
                <li v-for="(r, i) in rubricOf(q.code)?.rows" :key="i" class="flex items-center gap-3 py-2 text-sm">
                  <span class="min-w-0 flex-1">{{ r.what }}</span>
                  <label class="flex shrink-0 items-center gap-1 tabular-nums">
                    <input
                      type="number" inputmode="numeric" min="0" :max="r.points" :value="draft.marks[`${q.code}:${i}`] ?? ''"
                      :aria-label="`${q.code} ${i + 1}번 기준 점수`"
                      class="h-8 w-14 rounded-md border border-input bg-background px-2 text-right focus:outline-none focus:ring-1 focus:ring-ring"
                      @change="setMark(q.code, i, r.points, $event.target as HTMLInputElement)"
                    >/ {{ r.points }}
                  </label>
                </li>
              </ul>
            </div>
            <div v-if="showRefs" class="mt-4 overflow-x-auto">
              <table class="w-full text-sm">
                <thead><tr class="border-b border-border text-left text-xs text-muted-foreground"><th class="py-1.5 pr-3">절차</th><th class="py-1.5 pr-3">기한·요건</th><th class="py-1.5">근거</th></tr></thead>
                <tbody><tr v-for="r in sheet.refs" :key="r[0]" class="border-b border-border align-top"><td v-for="(c, i) in r" :key="i" class="py-1.5 pr-3">{{ c }}</td></tr></tbody>
              </table>
            </div>
            <dl v-for="c in explainChecks" :key="c.code" class="mt-3 border-t border-border pt-3 text-sm">
              <dt class="font-semibold">{{ c.code }} 설명 5분 · {{ c.first }}</dt>
              <dd class="mt-1">{{ c.heads }} <span class="text-muted-foreground">({{ c.basis }})</span></dd>
            </dl>
          </template>
        </section>
        </template>
      </div>

      <aside class="min-w-0 space-y-4">
        <!-- 4. 복습 -->
        <section :class="CARD">
          <h2 :class="H2">복습 도래 <span class="tabular-nums text-primary">{{ due.length }}</span></h2>
          <ul v-if="due.length" class="mt-2 space-y-1.5 text-sm">
            <li v-for="r in due" :key="r.from" class="flex items-baseline justify-between gap-2">
              <span><b>{{ short(r.subject) }}</b> {{ r.codes.join('·') }}</span>
              <span class="shrink-0 text-xs text-muted-foreground">{{ shortDay(r.from) }} 작성 · {{ r.step }}일</span>
            </li>
          </ul>
          <p v-else class="mt-2 text-sm text-muted-foreground">
            없음<template v-if="upcoming.length">. 다음은 {{ shortDay(upcoming[0].due) }} {{ short(upcoming[0].subject) }}</template>
          </p>
          <p class="mt-3 text-xs text-muted-foreground">{{ data.reviewSteps.join('→') }}일 간격(제안), 실행지를 예정일에 쓴 것으로 계산</p>
        </section>

        <!-- 5. 1분 기록 -->
        <section :class="CARD">
          <h2 :class="H2">1분 기록</h2>
          <div class="form-grid mt-3">
            <div class="form-field">
              <label for="eia-did">한 일</label>
              <input id="eia-did" v-model="draft.did" type="text" :placeholder="defaultDid || '예: 기출 3문항 목차 쓰기'">
            </div>
            <div class="form-field"><label for="eia-total">오늘 총 학습(분)</label><input id="eia-total" :value="draft.total" type="number" inputmode="numeric" min="0" @change="draft.total = clamp(($event.target as HTMLInputElement).value, 960)"></div>
            <div class="grid grid-cols-2 gap-3">
              <div class="form-field"><label for="eia-m1">단답(분)</label><input id="eia-m1" :value="draft.min1" type="number" inputmode="numeric" min="0" @change="draft.min1 = clamp(($event.target as HTMLInputElement).value, 240)"></div>
              <div class="form-field"><label for="eia-m2">논술(분)</label><input id="eia-m2" :value="draft.min2" type="number" inputmode="numeric" min="0" @change="draft.min2 = clamp(($event.target as HTMLInputElement).value, 240)"></div>
              <div class="form-field"><label for="eia-s1">단답 점수 /9</label><input id="eia-s1" :value="draft.s1" type="number" inputmode="numeric" min="0" max="9" @change="draft.s1 = clamp(($event.target as HTMLInputElement).value, 9)"></div>
              <div class="form-field"><label for="eia-s2">논술 점수 /25</label><input id="eia-s2" :value="draft.s2" type="number" inputmode="numeric" min="0" max="25" @change="draft.s2 = clamp(($event.target as HTMLInputElement).value, 25)"></div>
            </div>
            <div class="form-field">
              <label for="eia-stuck">막힌 곳</label>
              <input id="eia-stuck" v-model="draft.stuck" type="text">
            </div>
            <div v-if="episode" class="flex items-center gap-2">
              <span class="w-20 pl-3 text-xs text-muted-foreground">음원 {{ episode.ep }}</span>
              <button v-for="a in ['들음', '안 들음']" :key="a" type="button" :aria-pressed="draft.audio === a" :class="chip(draft.audio === a)" @click="draft.audio = a">{{ a }}</button>
            </div>
            <div class="flex items-center gap-2">
              <span class="w-20 pl-3 text-xs text-muted-foreground">인출 성공</span>
              <button v-for="a in ['○', '×']" :key="a" type="button" :aria-label="a === '○' ? '성공' : '실패'" :aria-pressed="draft.recall === a" :class="chip(draft.recall === a)" @click="draft.recall = a">{{ a }}</button>
            </div>
          </div>
          <p class="mt-4 select-all break-words rounded-lg bg-secondary px-3 py-2 text-xs leading-relaxed" data-testid="eia-line">{{ line }}</p>
          <Button variant="solid" class="mt-3 w-full" @click="copyLine">
            <component :is="copyState === 'done' ? CheckIcon : Copy" />{{ copyState === 'done' ? '복사됨' : '문안 복사' }}
          </Button>
          <p class="mt-2 text-xs text-muted-foreground" role="status">
            {{ copyState === 'fail' ? '복사하지 못했습니다. 위 문안을 눌러 직접 복사해 주세요.' : '21:30(WIB) 전에 환평 봇에 붙여넣기. 입력한 값은 이 창에만 남고 닫으면 지워집니다.' }}
          </p>
        </section>
      </aside>
    </div>
  </div>
</template>
