<script setup lang="ts">
// 오늘 — 할 일을 순서 하나로만 보인다. 단계를 펼치면 그 단계에 필요한 문제·자료·채점표가 그 안에 있다.
// 답과 채점 기준은 그 단계에 이르거나 눌러서 열기 전까지 보이지 않는다.
import { computed, nextTick, ref } from 'vue';
import { Check, Map as MapIcon, Undo2 } from 'lucide-vue-next';
import Button from '@/components/ui/Button.vue';
import Badge from '@/components/ui/Badge.vue';
import EiaAnswers, { type Answer } from '@/components/eia/EiaAnswers.vue';
import EiaLink from '@/components/eia/EiaLink.vue';
import EiaListen from '@/components/eia/EiaListen.vue';
import EiaMapModal from '@/components/eia/EiaMapModal.vue';
import EiaRecord from '@/components/eia/EiaRecord.vue';
import EiaRefs from '@/components/eia/EiaRefs.vue';
import EiaRubric from '@/components/eia/EiaRubric.vue';
import EiaStep from '@/components/eia/EiaStep.vue';
import { CARD, H2, TEXT_BTN, chip } from '@/components/eia/ui';
import { useEiaDay } from '@/components/eia/useEiaDay';
import { readPrep, savePrep } from '@/lib/eiaDraft';
import { docHref, nextWeekday, shortDay, summaryHref, type EiaStudy } from '@/lib/eiaStudy';

const props = defineProps<{ data: EiaStudy; date: string; today: string }>();
const emit = defineEmits<{ date: [string]; materials: []; plan: [] }>();

const day = useEiaDay(props.data, props.date);
const {
  plan, kind, event, sheet, week, phase, episode, isFriday, subjects, short, codeName, readable, textOf, draft, subject, subjectMap, mockFixed, mockSubjects,
  pick, mode, steps, totalMin, restMin, refs, refItems, questions, weekScores, recalls, explains, nextReview, isDone, doneCount, current,
} = day;

// ── 펼친 단계 — 처음에는 아직 끝내지 않은 첫 단계 ──
const open = ref(current.value);
const said = ref('');
const allDone = computed(() => doneCount.value === steps.value.length);
const needPick = computed(() => (kind === 'mock' ? mockSubjects.value.length < 2 : !subject.value));
const nextAfter = (key: string) => {
  const list = steps.value;
  const i = list.findIndex(s => s.key === key);
  return [...list.slice(i + 1), ...list.slice(0, i)].find(s => !isDone(s.key));
};
async function focusStep(key: string) {
  open.value = key;
  await nextTick();
  document.getElementById(`eia-step-${key}`)?.focus();
}
function finish(key: string) {
  const step = steps.value.find(s => s.key === key)!;
  const next = nextAfter(key);
  draft.done.push(key);
  said.value = `${step.name} 끝냄.${next ? ` 다음은 ${next.name}.` : ''}`;
  if (next) void focusStep(next.key); else open.value = '';
}
function undo(key: string) {
  draft.done = draft.done.filter(k => k !== key);
  said.value = `${steps.value.find(s => s.key === key)?.name} 끝냄 표시를 지움.`;
}
function setMode(m: 60 | 240) {
  mode.value = m;
  open.value = current.value;
}
/** 과목을 고르는 칸은 첫 단계에 있다 */
async function goPick() {
  await focusStep(steps.value[0].key);
  document.querySelector<HTMLElement>('#eia-pick button')?.focus();
}

// ── 단계 안에 넣을 것 ──
const recallList = computed<Answer[]>(() => recalls.filter(r => r.check).map(r => ({
  key: r.code, title: r.name, text: r.text, note: `${shortDay(r.from)} 작성 · ${r.step}일 뒤 복습`, from: r.from, ...pickCheck(r.check!),
})));
const topicList = computed<Answer[]>(() => (subjectMap.value
  ? [{ key: 'topic', title: subjectMap.value.center, text: '첫 문장, 대제목 3개, 핵심 근거 순서로 말하기', first: `${subjectMap.value.first} (제안)` }] : []));
const explainList = explains.map<Answer>(c => ({ key: c.code, title: codeName(c.code), text: textOf(c.code), ...pickCheck(c) }));
function pickCheck(c: { first: string; heads: string; basis: string }) { return { first: c.first, heads: c.heads, basis: c.basis }; }
const showQuote = ref(true);
const picks = subjects.map(s => ({ name: s, score: weekScores.find(w => w.subject === s)?.sum }));

const figure = ref<InstanceType<typeof EiaMapModal>>();

// ── 시작 전 준비 ──
const prepDone = ref(readPrep());
const firstDay = props.data.start.days[0].date;
function markPrep(what: string) {
  if (prepDone.value.includes(what)) return;
  prepDone.value = [...prepDone.value, what];
  savePrep(prepDone.value);
}
const prepNext = computed(() => props.data.start.prep.find(p => !prepDone.value.includes(p.what))?.what);
const nextDay = nextWeekday(props.date);
</script>

<template>
  <!-- 시험이 끝난 뒤 -->
  <section v-if="kind === 'after'" :class="CARD">
    <h2 :class="H2">{{ plan.exam.round }} 필기시험이 끝났습니다</h2>
    <p class="mt-1 text-sm">합격 발표와 면접 일정은 계획 탭의 「접수·시험·면접」에 있습니다.</p>
    <Button class="mt-3" @click="$emit('plan')">계획 탭에서 일정 보기</Button>
  </section>

  <!-- 시험 당일 -->
  <section v-else-if="kind === 'exam'" :class="CARD">
    <h2 :class="H2">{{ plan.exam.round }} 필기시험일</h2>
    <p class="mt-1 text-sm">{{ plan.exam.rows.find(r => r.item === '필기')?.when }}</p>
    <dl class="mt-3 max-w-md divide-y divide-border text-sm">
      <div v-for="m in data.maps" :key="m.period" class="flex flex-wrap justify-between gap-x-4 py-2">
        <dt>{{ m.period }}교시 {{ m.subject }}</dt><dd class="tabular-nums">{{ m.time }}</dd>
      </div>
    </dl>
    <p class="mt-3 text-sm text-muted-foreground">시각은 한국 시간입니다. 새 자료는 보지 않고 답안작성기준만 훑습니다.</p>
    <EiaLink :href="docHref('answer')" class="mt-2">답안작성기준</EiaLink>
  </section>

  <!-- 주말 -->
  <section v-else-if="kind === 'weekend'" :class="CARD">
    <h2 :class="H2">토·일은 쉬는 날입니다</h2>
    <p class="mt-1 text-sm">주말에 복습일이 된 문제는 다음 월요일로 넘어갑니다.</p>
    <Button class="mt-3" @click="$emit('date', nextDay)">{{ shortDay(nextDay) }} 화면 미리 보기</Button>
  </section>

  <!-- 첫 공부일 전: 준비 세 가지 -->
  <section v-else-if="kind === 'before'" :class="CARD">
    <div class="flex flex-wrap items-baseline justify-between gap-2">
      <h2 :class="H2">첫 공부는 {{ shortDay(firstDay) }}</h2>
      <EiaLink :href="docHref('start')">시작 기준</EiaLink>
    </div>
    <p class="mt-1 text-sm">그 전에는 아래 세 가지만 한 번 훑으면 됩니다. 외우지 않아도 됩니다.</p>
    <ol class="mt-3 divide-y divide-border">
      <li v-for="(p, i) in data.start.prep" :key="p.what" class="grid grid-cols-[1.75rem_minmax(0,1fr)] items-center gap-x-3 gap-y-1 py-3 text-sm sm:grid-cols-[1.75rem_minmax(0,1fr)_auto]">
        <span :class="['grid size-7 shrink-0 place-items-center rounded-full font-bold', prepDone.includes(p.what) ? 'bg-primary-soft text-primary' : prepNext === p.what ? 'bg-primary text-primary-foreground' : 'bg-secondary text-secondary-foreground']">
          <Check v-if="prepDone.includes(p.what)" :size="16" aria-hidden="true" /><template v-else>{{ i + 1 }}</template>
        </span>
        <span>
          <b class="font-semibold">{{ p.what }}</b> <span class="text-muted-foreground">{{ p.min }}</span>
          <span class="block">{{ p.todo }}</span>
        </span>
        <span class="col-start-2 flex items-center gap-3 sm:col-start-3">
          <span v-if="prepDone.includes(p.what)" class="text-muted-foreground">열어 봄</span>
          <button v-if="!p.cards.length && p.what.includes('지도')" type="button" :class="[TEXT_BTN, '-mx-2']" @click="markPrep(p.what); figure?.open()">{{ p.what }} 그림 보기</button>
          <EiaLink v-else :href="p.cards.length ? docHref('cards', `c${p.cards[0]}`) : docHref('answer')" @click="markPrep(p.what)">{{ p.what }} 열기</EiaLink>
        </span>
      </li>
    </ol>
    <Button class="mt-3" @click="$emit('date', firstDay)">{{ shortDay(firstDay) }} 화면 미리 보기</Button>
  </section>

  <!-- 공부하는 날 · 모의 보는 날 -->
  <div v-else class="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_18rem]">
    <section class="min-w-0 rounded-xl border border-border bg-card" aria-labelledby="eia-order">
      <div class="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-border px-4 py-3 sm:px-5">
        <div>
          <h2 id="eia-order" :class="H2">{{ kind === 'mock' ? '모의' : date === today ? '오늘' : shortDay(date) }} 순서</h2>
          <p class="text-sm tabular-nums text-muted-foreground">
            {{ doneCount }}/{{ steps.length }} 끝냄 · 모두 {{ totalMin }}분<template v-if="restMin">(휴식 {{ restMin }}분 포함)</template>
          </p>
        </div>
        <div v-if="kind === 'study'" class="flex gap-2" role="group" aria-label="하루 분량">
          <button v-for="m in ([60, 240] as const)" :key="m" type="button" :aria-pressed="mode === m" :class="chip(mode === m)" @click="setMode(m)">{{ m }}분판</button>
        </div>
      </div>

      <div v-if="allDone" class="flex flex-wrap items-center justify-between gap-3 border-b border-border bg-primary-soft px-4 py-3 text-sm text-primary-soft-foreground sm:px-5">
        <p><b class="font-semibold">순서를 모두 마쳤습니다.</b> 문안을 환평 봇에 붙여넣었으면 끝입니다.</p>
        <Button variant="outline" size="sm" @click="$emit('date', nextDay)">다음 공부일 {{ shortDay(nextDay) }}</Button>
      </div>

      <ol class="divide-y divide-border">
        <EiaStep
          v-for="(s, i) in steps" :key="s.key" :step="s" :no="i + 1" :open="open === s.key" :done="isDone(s.key)"
          :now="date === today && current === s.key" @toggle="open = open === s.key ? '' : s.key"
        >
          <!-- 과목 고르기: 금요일과 과목이 정해지지 않은 모의의 첫 단계 -->
          <div v-if="i === 0 && (isFriday || kind === 'mock') && !mockFixed" id="eia-pick" role="group" aria-labelledby="eia-pick-l">
            <h4 id="eia-pick-l" class="font-semibold">{{ kind === 'mock' ? '볼 과목 두 개 고르기' : '다시 쓸 과목 고르기' }}</h4>
            <ol v-if="kind === 'study' && sheet?.pick.length" class="mt-1 list-decimal space-y-0.5 pl-5"><li v-for="p in sheet.pick" :key="p">{{ p }}</li></ol>
            <p v-else-if="kind === 'study'" class="mt-1">{{ plan.weekdays[4] }}</p>
            <div class="mt-2 flex flex-wrap gap-2">
              <button v-for="p in picks" :key="p.name" type="button" :aria-pressed="draft.picked.includes(p.name)" :class="[chip(draft.picked.includes(p.name)), 'gap-2']" @click="pick(p.name)">
                {{ p.name }}<span v-if="kind === 'study'" class="text-xs font-normal tabular-nums text-muted-foreground">{{ p.score == null ? '점수 없음' : `${p.score}/34` }}</span>
              </button>
            </div>
            <p v-if="kind === 'study'" class="mt-1 text-xs text-muted-foreground">점수는 이번 주에 이 기기에 적은 단답·논술 합계입니다.</p>
          </div>

          <!-- 예열 -->
          <template v-if="s.key === 'warm'">
            <p v-if="!isFriday && subjectMap">{{ sheet ? readable(sheet.warm) : `${subjectMap.period}교시 ${subjectMap.time} · 중심 주제(제안) : ${subjectMap.center}` }}</p>
            <div v-for="q in questions" :key="q.code"><h4 class="font-semibold">{{ codeName(q.code) }}</h4><p class="mt-0.5 max-w-[65ch] leading-relaxed">{{ q.text }}</p></div>
          </template>

          <!-- 말하기 · 백지 복기 -->
          <template v-else-if="s.key === 'talk' || s.key === 'blank'">
            <template v-if="sheet && s.key === 'talk'">
              <p class="max-w-[65ch]">{{ readable(sheet.talk) }}</p>
              <div v-if="sheet.quote">
                <p class="max-w-[65ch] rounded-lg bg-secondary px-3 py-2 leading-relaxed text-secondary-foreground">{{ showQuote ? sheet.quote : '가려 둠. 말한 뒤 다시 열어 확인하기' }}</p>
                <Button variant="outline" size="sm" class="mt-2" :aria-expanded="showQuote" @click="showQuote = !showQuote">{{ showQuote ? '가리고 말하기' : '흐름 다시 보기' }}</Button>
              </div>
            </template>
            <EiaAnswers v-if="s.key === 'talk' && recallList.length" :list="recallList" @date="d => $emit('date', d)" />
            <EiaAnswers v-else-if="!(sheet && s.key === 'talk') && topicList.length" :list="topicList" />
            <p v-if="needPick">첫 단계에서 과목을 고르면 말할 주제가 나옵니다.</p>
          </template>

          <!-- 정독 -->
          <template v-else-if="s.key === 'read'">
            <EiaRefs v-if="refs" :data="data" :refs="refs" />
            <p v-else-if="!needPick">이 날짜의 볼 자료는 아직 정하지 않았습니다. 과목 지도에서 {{ subject }} 주제 하나를 고르세요.</p>
            <button v-if="!refs && !needPick" type="button" :class="[TEXT_BTN, '-ml-2']" @click="$emit('materials')">자료 탭에서 과목 지도 보기</button>
          </template>

          <!-- 쓰기 -->
          <template v-else-if="s.key === 'write'">
            <p v-if="needPick">첫 단계에서 과목을 고르면 문제가 나옵니다.</p>
            <article v-for="q in questions" :key="q.code">
              <h4 class="flex flex-wrap items-center gap-x-3 font-semibold">{{ codeName(q.code) }} <span class="font-normal tabular-nums text-muted-foreground">{{ q.min }}분 · {{ q.points }}점</span> <Badge variant="outline">{{ q.tag }}</Badge></h4>
              <p class="mt-1 max-w-[65ch] text-base leading-relaxed">{{ q.text }}</p>
            </article>
            <template v-if="!sheet && !needPick">
              <div v-if="refItems.length">
                <p>이 날 볼 자료의 100선 문항에서 단답 1개, 논술 1개를 골라 씁니다.</p>
                <ul class="mt-2 space-y-1"><li v-for="x in refItems" :key="x!.no" class="flex gap-2"><span class="w-7 shrink-0 text-right tabular-nums text-muted-foreground">{{ x!.no }}</span>{{ x!.title }}</li></ul>
              </div>
              <p v-else>{{ subject }} 기출에서 단답 1개, 논술 1개를 골라 씁니다.</p>
              <div class="flex flex-wrap gap-x-5 gap-y-1"><EiaLink :href="docHref('exams')">기출 출제지도</EiaLink><EiaLink :href="docHref('items')">100선 목차</EiaLink></div>
            </template>
            <EiaLink v-if="sheet" :href="docHref('sheet')">인쇄용 실행지(채점표 포함)</EiaLink>
          </template>

          <!-- 채점 · 첨삭·오답 -->
          <template v-else-if="s.key === 'score' || s.key === 'fix'">
            <EiaRubric v-if="questions.length" :day="day" />
            <p v-else-if="needPick">첫 단계에서 과목을 고르면 채점표가 나옵니다.</p>
            <p v-else>답안작성기준의 채점 항목으로 점수를 매기고, 점수는 기록 단계에 적습니다.</p>
            <EiaLink :href="docHref('answer')">답안작성기준</EiaLink>
            <div v-if="s.key === 'fix' && refs"><h4 class="font-semibold">막힌 곳 찾을 자료</h4><EiaRefs :data="data" :refs="refs" /></div>
          </template>

          <!-- 설명 -->
          <template v-else-if="s.key === 'explain'">
            <EiaAnswers v-if="explainList.length" :list="explainList" />
            <EiaAnswers v-else-if="topicList.length" :list="topicList" />
            <div v-if="refs"><h4 class="font-semibold">막힌 곳 찾을 자료</h4><EiaRefs :data="data" :refs="refs" /></div>
          </template>

          <!-- 누적 복기 -->
          <template v-else-if="s.key === 'review'">
            <EiaAnswers v-if="recallList.length" :list="recallList" @date="d => $emit('date', d)" />
            <p v-else>이 날 복습일이 된 문제가 없습니다.<template v-if="nextReview"> 다음은 {{ shortDay(nextReview.due) }} {{ short(nextReview.subject) }}입니다.</template> 이 시간에는 막힌 곳으로 적은 문제를 다시 말합니다.</p>
          </template>

          <!-- 모의 -->
          <template v-else-if="s.key === 'prep'">
            <p v-if="mockFixed">{{ mockSubjects.join('·') }} 두 과목을 실제 교시 순서로 봅니다.</p>
            <p v-if="event?.goal">목표 : {{ event.goal }}</p>
            <p>답안작성기준은 시작하기 전에만 훑고 덮습니다. 첫 과목 뒤에 {{ restMin }}분 쉽니다.</p>
            <EiaLink :href="docHref('answer')">답안작성기준</EiaLink>
          </template>
          <template v-else-if="s.key.startsWith('exam-')">
            <p>{{ s.min }}분을 재고 자료 없이 씁니다. 시간이 끝나면 쓰던 곳에서 멈춥니다.</p>
            <EiaLink :href="docHref('exams')">기출 출제지도에서 문제 고르기</EiaLink>
          </template>
          <template v-else-if="s.key === 'mock-review'">
            <p>과목마다 100점으로 채점하고, 틀린 근거와 시간이 모자란 문제를 막힌 곳에 적습니다.</p>
            <EiaLink :href="docHref('answer')">답안작성기준</EiaLink>
          </template>

          <!-- 기록 -->
          <EiaRecord v-else-if="s.key === 'record'" :day="day" @copied="said = '문안을 복사함'" @pick="goPick" />

          <div v-if="s.key !== 'record'" class="pt-1">
            <Button v-if="isDone(s.key)" variant="outline" size="sm" @click="undo(s.key)"><Undo2 aria-hidden="true" />끝냄 취소</Button>
            <template v-else>
              <Button :variant="current === s.key ? 'solid' : 'default'" :disabled="needPick" class="h-auto min-h-9 max-w-full whitespace-normal" @click="finish(s.key)">
                <Check aria-hidden="true" />{{ s.name }} 끝냄<template v-if="nextAfter(s.key)"> · 다음 {{ nextAfter(s.key)!.name }}</template>
              </Button>
              <p v-if="needPick" class="mt-1 text-muted-foreground">과목을 고르면 넘어갈 수 있습니다.</p>
            </template>
          </div>
        </EiaStep>
      </ol>
      <p class="sr-only" role="status">{{ said }}</p>
    </section>

    <!-- 오늘 정보 -->
    <aside :class="[CARD, 'min-w-0']" aria-labelledby="eia-info">
      <h2 id="eia-info" :class="H2">{{ date === today ? '오늘' : shortDay(date) }} 정보</h2>
      <dl class="mt-2 divide-y divide-border text-sm [&>div]:py-2 [&_dt]:text-xs [&_dt]:text-muted-foreground">
        <div v-if="kind === 'mock'"><dt>모의</dt><dd>{{ event!.label }}</dd></div>
        <div v-if="subjectMap"><dt>과목</dt><dd><b class="font-semibold">{{ subjectMap.subject }}</b><br>{{ subjectMap.period }}교시 <span class="tabular-nums">{{ subjectMap.time }}</span><br><button type="button" :class="[TEXT_BTN, '-mx-2']" @click="figure?.open(subjectMap.period)"><MapIcon class="size-4" aria-hidden="true" />지도 그림 보기</button></dd></div>
        <div v-if="week"><dt>{{ week.no }}주차 계획</dt><dd>{{ week.plan }}</dd></div>
        <div v-if="phase"><dt>단계</dt><dd>{{ phase.no }}단계 {{ phase.name }}</dd></div>
        <div v-if="episode">
          <dt>음원 {{ episode.ep }}</dt>
          <dd class="flex flex-wrap items-center gap-x-5">
            <EiaListen v-if="episode.chapters" :ep="episode.ep" />
            <EiaLink v-if="episode.summary" :href="summaryHref(episode.ep)">요약서</EiaLink>
          </dd>
        </div>
        <div v-if="nextReview"><dt>다음 복습</dt><dd>{{ shortDay(nextReview.due) }} {{ short(nextReview.subject) }} {{ nextReview.codes.length }}문제</dd></div>
        <div><dt>처음이면</dt><dd><EiaLink :href="docHref('start')">시작 기준</EiaLink></dd></div>
      </dl>
    </aside>
  </div>

  <EiaMapModal ref="figure" :maps="data.maps" />
</template>
