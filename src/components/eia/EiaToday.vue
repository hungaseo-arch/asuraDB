<script setup lang="ts">
// 오늘 — 할 일을 순서 하나로만 보인다. 단계를 펼치면 그 단계에 필요한 문제·자료·채점표가 그 안에 있다.
// 답과 채점 기준은 그 단계에 이르거나 눌러서 열기 전까지 보이지 않는다.
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue';
import { Check, CornerDownLeft, Map as MapIcon, Undo2 } from 'lucide-vue-next';
import Button from '@/components/ui/Button.vue';
import Badge from '@/components/ui/Badge.vue';
import { ring, useAwake } from '@/components/eia/alarm';
import EiaAnswers, { type Answer } from '@/components/eia/EiaAnswers.vue';
import EiaChosen from '@/components/eia/EiaChosen.vue';
import EiaKey from '@/components/eia/EiaKey.vue';
import EiaLink from '@/components/eia/EiaLink.vue';
import EiaMapModal from '@/components/eia/EiaMapModal.vue';
import EiaPast from '@/components/eia/EiaPast.vue';
import EiaRecall from '@/components/eia/EiaRecall.vue';
import EiaRecord from '@/components/eia/EiaRecord.vue';
import EiaRefs from '@/components/eia/EiaRefs.vue';
import EiaRubric from '@/components/eia/EiaRubric.vue';
import EiaScores from '@/components/eia/EiaScores.vue';
import EiaStep from '@/components/eia/EiaStep.vue';
import EiaStuck from '@/components/eia/EiaStuck.vue';
import EiaTimes from '@/components/eia/EiaTimes.vue';
import EiaWords from '@/components/eia/EiaWords.vue';
import { CARD, H2, LINK, OWN, SMALL_BTN, SOLID, chip, flow } from '@/components/eia/ui';
import { pins } from '@/components/eia/pins';
import { TIME_MAX, useEiaDay } from '@/components/eia/useEiaDay';
import { isEmptyDraft, readDraft, readPrep, savePrep } from '@/lib/eiaDraft';
import { docHref, nextWeekday, shortDay, summaryHref, type EiaStudy } from '@/lib/eiaStudy';

const props = defineProps<{ data: EiaStudy; date: string; today: string; /** 자정을 넘겨 머무는 까닭이 이미 위에 있다 */ held?: boolean }>();
const emit = defineEmits<{ date: [string]; /** 그날의 기록 단계 열기 */ record: [string]; materials: []; plan: [] }>();

const day = useEiaDay(props.data, props.date);
const {
  plan, kind, event, sheet, week, phase, episode, isFriday, short, codeName, readable, textOf, draft, subject, subjectMap, mockFixed, mockSubjects,
  pick, mode, plannedMode, steps, totalMin, refs, refItems, itemText, choices, choose, gapsOf, resultOf, wrongOf, doneElsewhere, questions, weekScores, firstPicks, recentScore, recalls, explains, stuckList, timingStep, passed, aim, over, forgot, swapped, nextReview, saved, isDone, doneCount, current,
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
/** 머리를 눌러 펴고 접기 — 위의 긴 단계가 접히며 누른 머리가 화면 밖으로 밀리면 다시 보이게 한다 */
async function toggle(key: string) {
  open.value = open.value === key ? '' : key;
  await nextTick();
  const head = document.getElementById(`eia-step-${key}`);
  const view = head?.closest('main')?.getBoundingClientRect();
  if (!head || !view) return;
  const { top, bottom } = head.getBoundingClientRect();
  if (top < view.top || bottom > Math.min(view.bottom, innerHeight)) head.scrollIntoView({ block: 'start' });
}
/** 지금 시간을 재는 단계로 */
const focusTimed = () => focusStep(timingStep.value || current.value);
defineExpose({ focusStep, focusTimed });
/** 다른 단계에서 빈칸을 채우러 온 단계 — 다 채우면 그 단계로 돌아가는 단추를 둔다 */
const filling = ref('');
const cameFrom = ref('record');
watch(open, (key) => { if (key !== filling.value) filling.value = ''; });
function goFill(key: string, from = 'record') {
  filling.value = key;
  cameFrom.value = from;
  return focusStep(key);
}
const wrongText = (key: string) => `잘못 적은 칸${wrongOf(key).length ? ` : ${wrongOf(key).join(', ')}` : '이 있습니다'}. 고치거나 지우면 넘어갑니다.`;
/** 잘못 적은 칸 때문에 넘어가지 못한 단계 */
const stopped = ref('');
// 고치면 바로 지운다
watch(draft, () => { stopped.value = ''; asking.value = ''; }, { deep: true });
/** 끄는 것을 잊은 듯한 시간을 넣을지 묻고 있는 단계 */
const asking = ref('');
const timingName = computed(() => {
  if (timingStep.value === 'write') return draft.timing!.key.endsWith('단') ? '단답 ' : '논술 ';
  return timingStep.value.startsWith('exam-') ? '' : `${steps.value.find(s => s.key === timingStep.value)?.name ?? ''} `;
});
const timingGoal = computed(() => (draft.timing ? day.goalOf(draft.timing.key) : null));
/** time = 잊은 듯한 시간을 어떻게 할지 고른 값 */
async function finish(key: string, time?: 'goal' | 'timed' | 'none') {
  const wrong = document.querySelector<HTMLElement>(`#eia-body-${CSS.escape(key)} [aria-invalid="true"]`);
  stopped.value = wrong ? key : '';
  if (wrong) { wrong.focus(); return; }
  const step = steps.value.find(s => s.key === key)!;
  const next = nextAfter(key);
  if (timingStep.value === key) {
    if (forgot.value && !time) {
      asking.value = key;
      await nextTick();
      document.querySelector<HTMLElement>('#eia-ask button')?.focus();
      return;
    }
    if (time === 'goal') day.setGoalTime(draft.timing!.key); else if (time === 'none') day.cancelTimer(); else day.stopTimer();
  }
  draft.done.push(key);
  justDone.value = key;
  const gaps = gapsOf(key);
  said.value = `${step.name} 끝냄.${gaps.length ? ` 빈칸은 ${gaps.join(', ')}. 기록 단계에서 채울 수 있음.` : ''}${next ? ` 다음은 ${next.name}.` : ''}`;
  if (next) void focusStep(next.key); else open.value = '';
}
/** 방금 끝낸 단계 — 잘못 눌렀을 때 바로 물리는 단추를 그 단계 아래에 둔다 */
const justDone = ref('');
function undo(key: string) {
  draft.done = draft.done.filter(k => k !== key);
  justDone.value = '';
  said.value = `${steps.value.find(s => s.key === key)?.name} 끝냄 표시를 지움.`;
  void focusStep(key); // 누른 버튼이 사라지므로 단계 머리로
}
/** 앞날에 적은 값을 오늘로 옮기고 그 기록을 연다 */
function moveRecord() {
  day.moveToToday();
  emit('record', props.today);
}
/** 옮긴 것을 물리고 적었던 날짜로 돌아간다 */
function undoMove() { emit('date', day.undoMove()); }
function setMode(m: 60 | 240) {
  mode.value = m;
  open.value = current.value;
}
/** 과목을 고르는 칸은 첫 단계에 있다 */
async function goPick(from = 'record') {
  const first = steps.value[0].key;
  await (first === from ? focusStep(first) : goFill(first, from));
  document.querySelector<HTMLElement>('#eia-pick button')?.focus();
}

/** 쓸 문항을 고르는 칸은 쓰기 단계에 있다 */
async function goChosen() {
  if (needPick.value) { void goPick(); return; }
  await goFill('write');
  const spots = [...document.querySelectorAll<HTMLElement>('#eia-chosen :is(input, button)')];
  (spots.find(e => (e instanceof HTMLInputElement ? !e.value : choices.value.some(c => !c.text && c.key === e.textContent?.trim()))) ?? spots[0])?.focus();
}

/** 모의에서 볼 문제를 적는 칸은 준비 단계에 있다 */
async function goMockChosen(from: string) {
  await goFill('prep', from);
  document.getElementById(`eia-q-${from.slice('exam-'.length)}`)?.focus();
}

// ── 단계 안에 넣을 것 ──
const recallList = computed<Answer[]>(() => recalls.filter(r => r.check).map(r => ({
  key: r.code, title: r.name, text: r.text, note: `${shortDay(r.from)} 문제 · ${r.step}일 뒤 복습`, from: r.from, ...pickCheck(r.check!),
})));
/** 과목 지도 그림의 갈래 — 백지 복기에서 대제목으로 맞춰 본다 */
const branches = computed(() => {
  const f = subjectMap.value?.figure;
  return f ? [...f.before.nodes, f.center, ...f.after.nodes].map(n => n.join(' ').replace(/\s*([·/↔])\s*/g, '$1').replace(/[·/]$/, '')) : [];
});
const topicList = computed<Answer[]>(() => (subjectMap.value
  ? [{
    key: 'topic', title: subjectMap.value.center, first: subjectMap.value.first, own: true, heads: branches.value.join(' / '),
    text: open.value === 'blank' ? `자료를 덮고 첫 문장, 갈래 ${branches.value.length}개, 갈래마다 근거 하나씩 쓰기` : '첫 문장, 대제목 3개, 핵심 근거 순서로 말하기',
  }] : []));
const explainList = explains.map<Answer>(c => ({ key: c.code, title: codeName(c.code), text: textOf(c.code), ...pickCheck(c) }));
function pickCheck(c: { first: string; heads: string; basis: string }) { return { first: c.first, heads: c.heads, basis: c.basis }; }
const showQuote = ref(true);
const lastSheet = props.data.sheet[props.data.sheet.length - 1].date;
/** 과목은 어디서나 시험 교시 순서로 놓는다 */
const picks = props.data.maps.map((m) => {
  const s = short(m.subject);
  const { sum, late } = weekScores.find(w => w.subject === s) ?? {};
  return { name: s, score: kind === 'mock' ? recentScore(s) : sum && `${sum}/34${late && late > 0 ? `, ${late}분 넘김` : ''}`, first: firstPicks.includes(s) };
});
const pickFull = computed(() => kind === 'mock' && draft.picked.length === 2);
/** 분량 줄 — 계획이 바뀌는 첫날과 계획과 다르게 골랐을 때만 보인다 */
const modeNote = computed(() => (mode.value !== plannedMode ? `계획은 ${plannedMode}분판입니다. 고른 분량은 다음 공부일에도 이어집니다.`
  : props.date === nextWeekday(lastSheet) ? `이날부터 ${plannedMode}분판이 계획입니다.` : ''));
/** 단계 머리에 보일 흐르는 시간 */
const clock = computed(() => {
  const late = over.value !== null;
  const both = aim.value?.name !== '목표'; // 240분판은 단답·논술을 합쳐 쓰기 시간과 견준다
  const past = !late ? '' : over.value ? `(${both ? '합쳐 ' : ''}${over.value}분 넘김)` : `(${both ? '합친 ' : ''}목표 시간이 됨)`;
  return { late, text: `${timingStep.value === 'write' ? timingName.value : ''}${passed.value}분 지남${past}` };
});
useAwake(() => !!draft.timing);
watch(() => over.value !== null, (hit) => { if (hit) ring(); });
/** 이틀 모의에서 나머지 두 과목을 보는 날 */
const otherDay = mockFixed && event!.days.find(d => d !== props.date);
/** 머리의 제목 — 그날 과목. 금요일은 고르기 전까지 할 일을 적는다 */
const headline = computed(() => (kind === 'mock' ? '교시 모의' : subjectMap.value?.subject ?? (subject.value || '과목 고르기')));
const restMin = computed(() => steps.value.reduce((a, s) => a + (s.rest ?? 0), 0));
/** 시작 기준은 하루를 시작할 때만 머리에 둔다. 쓰는 도중에는 그대로 두어 화면이 밀리지 않게 한다 */
const starting = !!sheet && !doneCount.value;
/** 자체 제작 문제의 표시 「모의」는 모의 보는 날과 헷갈려 풀어 쓴다 */
const tagName = (t: string) => (t === '모의' ? '자체 제작 문제' : t);

/** 잴 수 있는 단계인지 — 과목을 고르기 전에는 첫 단계만 */
const canTimeIn = (key: string) => day.timeFields(key).length > 0 && (!needPick.value || key === steps.value[0].key);

/** 쓰기·모의 응시가 아닌 단계의 작은 재기 줄 — 끝낸 뒤에는 재는 중일 때만 */
const liteTime = (key: string) => key !== 'write' && !key.startsWith('exam-') && canTimeIn(key) && (!isDone(key) || timingStep.value === key);

// ── 단축키: Ctrl(⌘)+Enter = 펼친 단계의 짙은 버튼, Alt(⌥)+T = 시간 재기 시작·끝, Alt(⌥)+↑↓ = 앞뒤 단계 ──
function onKey(e: KeyboardEvent) {
  if (e.repeat || e.isComposing || document.querySelector('dialog[open]')) return;
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
    const main = document.querySelector<HTMLButtonElement>(`#eia-body-${CSS.escape(open.value)} [data-main]`);
    if (!main) return;
    e.preventDefault();
    if (main.disabled) { void goPick(open.value); return; } // 과목을 골라야 넘어간다
    main.click();
    // 누른 결과는 버튼 둘레에 나온다. 화면 밖이면 데려온다(다음 단계로 넘어갈 때는 그 단계 머리로 간다)
    if (open.value === 'record') { main.focus({ preventScroll: true }); main.scrollIntoView({ block: 'center' }); }
  } else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && e.altKey && !e.ctrlKey && !e.metaKey && !e.shiftKey) {
    // 펼친 단계의 앞뒤로. 다 접혀 있으면 지금 할 단계부터
    const keys = steps.value.map(s => s.key);
    const at = keys.indexOf(open.value);
    const to = at < 0 ? current.value || keys[0] : keys[at + (e.key === 'ArrowDown' ? 1 : -1)];
    if (!to) return;
    e.preventDefault();
    void focusStep(to);
  } else if (e.code === 'KeyT' && e.altKey && !e.ctrlKey && !e.metaKey) {
    const canTime = open.value && canTimeIn(open.value);
    const key = draft.timing?.key ?? (canTime ? day.timerTarget(open.value) : undefined);
    if (!key) return;
    e.preventDefault();
    said.value = draft.timing ? '시간 재기 끝.' : '시간 재기 시작.';
    if (draft.timing) day.stopTimer(); else day.startTimer(key);
  }
}
onMounted(() => document.addEventListener('keydown', onKey));
onUnmounted(() => document.removeEventListener('keydown', onKey));

const figure = ref<InstanceType<typeof EiaMapModal>>();

// ── 시작 전 준비 ──
const prepDone = ref(readPrep());
const firstDay = props.data.start.days[0].date;
function markPrep(what: string) {
  if (prepDone.value.includes(what)) return;
  prepDone.value = [...new Set([...readPrep(), ...prepDone.value, what])]; // 다른 탭에서 본 것도 남긴다
  savePrep(prepDone.value);
}
const prepNext = computed(() => props.data.start.prep.find(p => !prepDone.value.includes(p.what))?.what);
const nextDay = nextWeekday(props.date);

// ── 오늘이 아닌 날 ──
const thatDay = computed(() => `${day.ahead.value ? '' : '지난 '}${shortDay(props.date)}`);
/** 오늘 기록에 적어 둔 것이 있으면 옮길 때 어떻게 되는지 먼저 알린다 */
const todayUsed = computed(() => day.movable.value && !isEmptyDraft(readDraft(props.today)));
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
    <Button size="wrap" class="mt-3" @click="$emit('date', nextDay)">{{ shortDay(nextDay) }} 화면 미리 보기</Button>
  </section>

  <!-- 첫 공부일 전: 준비 세 가지 -->
  <section v-else-if="kind === 'before'" :class="CARD">
    <div class="flex flex-wrap items-baseline justify-between gap-2">
      <h2 :class="H2">첫 공부는 {{ shortDay(firstDay) }}</h2>
      <EiaLink :href="docHref('start')">시작 기준</EiaLink>
    </div>
    <p class="mt-1 text-sm">그 전에는 아래 세 가지만 한 번 훑으면 됩니다. 외우지 않아도 됩니다.</p>
    <p class="mt-1 text-sm text-muted-foreground">적은 값은 기기마다 따로 남습니다. 한 기기를 정해 이어 쓰세요.</p>
    <ol class="mt-3 divide-y divide-border">
      <li v-for="(p, i) in data.start.prep" :key="p.what" class="grid grid-cols-[1.75rem_minmax(0,1fr)] items-center gap-x-3 gap-y-1 py-3 text-sm sm:grid-cols-[1.75rem_minmax(0,1fr)_auto]">
        <span :class="['grid size-7 shrink-0 place-items-center rounded-full font-bold', prepDone.includes(p.what) ? 'bg-primary-soft text-primary' : prepNext === p.what ? 'bg-primary text-primary-foreground' : 'bg-secondary text-secondary-foreground']">
          <Check v-if="prepDone.includes(p.what)" class="size-4" aria-hidden="true" /><template v-else>{{ i + 1 }}</template>
        </span>
        <span>
          <b class="font-semibold">{{ p.what }}</b> <span class="text-muted-foreground">{{ p.min }}</span>
          <span class="block">{{ p.todo }}</span>
        </span>
        <span class="col-start-2 flex items-center gap-3 sm:col-start-3">
          <span v-if="prepDone.includes(p.what)" class="text-muted-foreground">열어 봄</span>
          <button v-if="!p.cards.length && p.what.includes('지도')" type="button" :class="LINK" @click="markPrep(p.what); figure?.open()">{{ p.what }} 열기<MapIcon class="size-3.5 shrink-0" aria-hidden="true" /></button>
          <EiaLink v-else :href="p.cards.length ? docHref('cards', `c${p.cards[0]}`) : docHref('answer')" @click="markPrep(p.what)">{{ p.what }} 열기</EiaLink>
        </span>
      </li>
    </ol>
    <Button size="wrap" class="mt-3" @click="$emit('date', firstDay)">{{ shortDay(firstDay) }} 화면 미리 보기</Button>
  </section>

  <!-- 공부하는 날 · 모의 보는 날 -->
  <div v-else class="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_18rem]">
    <section class="min-w-0 rounded-xl border border-border bg-card" aria-labelledby="eia-order">
      <!-- 저장이 막힌 것은 적기 전에 알린다 -->
      <div v-if="!saved" role="alert" class="rounded-t-xl border-b border-warning-border bg-warning-soft px-4 py-3 text-sm text-foreground sm:px-5">
        <p><b class="font-semibold">이 브라우저가 저장을 막고 있습니다.</b> 창을 닫거나 새로 고치면 적은 값이 사라집니다. 사생활 보호 창이면 일반 창에서 열고, 그대로 쓰려면 닫기 전에 기록 단계에서 문안을 복사하세요.</p>
      </div>
      <div class="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 border-b border-border px-4 py-3 max-sm:gap-y-0 max-sm:pb-1 max-sm:pt-2.5 sm:px-5">
        <!-- 날짜는 바로 위의 띠에 있으므로 여기서는 무엇을 얼마나 하는지를 제목으로 쓴다 -->
        <div>
          <h2 id="eia-order" class="text-base font-bold tabular-nums text-foreground sm:text-lg">{{ headline }} · {{ totalMin }}분</h2>
          <p class="text-sm tabular-nums text-muted-foreground">{{ doneCount }}/{{ steps.length }} 끝냄<template v-if="restMin"> · 휴식 {{ restMin }}분 포함</template></p>
        </div>
        <div v-if="kind === 'study'" class="flex flex-wrap gap-2" role="group" aria-label="하루 분량">
          <button v-for="m in ([60, 240] as const)" :key="m" type="button" :aria-pressed="mode === m" :class="chip(mode === m)" @click="setMode(m)">{{ m }}분판</button>
        </div>
        <p v-if="kind === 'study' && modeNote" class="w-full text-xs text-muted-foreground max-sm:order-last">{{ modeNote }}</p>
        <p v-if="doneElsewhere" class="w-full text-xs text-muted-foreground max-sm:order-last" role="status">끝낸 단계 {{ doneElsewhere }}개는 {{ mode === 60 ? 240 : 60 }}분판에만 있어 세지 않았습니다. 지워지지 않았고, {{ mode === 60 ? 240 : 60 }}분판을 고르면 다시 보입니다.</p>
        <!-- 하루 순서를 한 줄로. 넓은 화면에서는 칸 길이 = 배정 시간, 누르면 그 단계가 펼쳐진다 -->
        <div :class="['my-2 grid w-full gap-1 sm:flex', 'grid-cols-3', kind === 'study' && mode === 60 && 'min-[22.5rem]:grid-cols-6']" role="group" aria-label="단계 바로 가기">
          <button
            v-for="(s, i) in steps" :key="s.key" type="button" :style="{ flex: `${s.min ?? 0} 1 0` }" :aria-current="date === today && current === s.key ? 'step' : undefined"
            :class="['min-h-11 min-w-0 break-keep rounded-md border px-0.5 py-1 text-center text-xs transition-colors hover:border-primary sm:min-w-20 sm:px-1.5',
                     isDone(s.key) ? 'border-transparent bg-secondary text-muted-foreground'
                     : date === today && current === s.key ? 'border-primary bg-primary-soft font-bold text-primary' : 'border-transparent bg-primary-soft text-primary-soft-foreground']"
            @click="focusStep(s.key)"
          ><span class="block font-semibold">{{ s.name }}</span> <span class="block tabular-nums"><template v-if="isDone(s.key)"><Check class="inline size-3.5" aria-hidden="true" /><span class="sr-only">끝냄</span></template><template v-else>{{ s.min ? `${s.min}분` : i ? '마지막' : '먼저' }}</template></span></button>
        </div>
        <!-- 바로 가기는 어느 너비에서나 이 줄에 같은 모양으로 둔다. 음원은 넓은 화면에서 옆의 정보 상자에 있다 -->
        <div v-if="kind === 'study'" class="flex flex-wrap items-center gap-x-4 text-sm sm:w-full sm:gap-x-5">
          <EiaLink v-if="starting" :href="docHref('start')">시작 기준</EiaLink>
          <EiaLink v-if="episode?.audio" :href="episode.audio" class="lg:hidden"><span>음원<span class="max-sm:sr-only">{{ ' ' + episode.ep }}</span> 듣기</span></EiaLink>
          <button type="button" :class="LINK" @click="figure?.open(subjectMap?.period)">과목 지도<MapIcon class="size-3.5 shrink-0" aria-hidden="true" /></button>
        </div>
      </div>

      <!-- 오늘이 아닌 날은 적기 전부터 알린다 -->
      <div v-if="date !== today && (day.strayed.value || !held)" :class="['flex flex-wrap items-center gap-x-3 gap-y-1 border-b px-4 py-2 text-sm sm:px-5', day.strayed.value ? 'border-warning-border bg-warning-soft text-foreground' : 'border-border bg-secondary text-secondary-foreground']">
        <p role="status">{{ day.strayed.value ? `${day.ahead.value ? '아직 오지 않은 ' : ''}${thatDay} 기록에 적고 있습니다.` : day.ahead.value ? `미리 보기입니다. 적으면 ${thatDay} 기록에 남습니다.` : `${thatDay} 화면입니다. 적으면 그날 기록에 남습니다.` }}{{ day.stuckHere.value && ` ${day.stuckHere.value}` }}</p>
        <button v-if="day.movable.value" type="button" :class="SMALL_BTN" @click="moveRecord">적은 값을 오늘 기록으로 옮기기</button>
        <p v-if="todayUsed" class="text-xs">오늘 기록의 빈칸만 채우고, 이미 적은 값은 그대로 둡니다.</p>
      </div>

      <div v-if="draft.moved && date === today" class="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-border bg-secondary px-4 py-2 text-sm text-secondary-foreground sm:px-5">
        <p>{{ shortDay(draft.moved.from) }} 화면에 적은 값을 옮겨 온 기록입니다. 취소해도 옮긴 뒤 새로 적은 것은 남습니다.</p>
        <button type="button" :class="SMALL_BTN" @click="undoMove"><Undo2 aria-hidden="true" />옮기기 취소</button>
        <p v-if="draft.moved.kept?.length" class="w-full">오늘 값이 있거나 칸이 달라 {{ shortDay(draft.moved.from) }}에 남긴 것 : {{ draft.moved.kept.join(', ') }}</p>
      </div>

      <ol class="divide-y divide-border">
        <template v-for="(s, i) in steps" :key="s.key">
        <EiaStep
          :step="s" :no="i + 1" :open="open === s.key" :done="isDone(s.key)" :result="resultOf(s.key)" :clock="timingStep === s.key ? clock : undefined"
          :now="date === today && current === s.key" @toggle="toggle(s.key)"
        >
          <!-- 위의 띠가 안 보이는 아래 단계에서도 어느 날에 적는지 알린다 -->
          <p v-if="date !== today && i && s.key !== 'record'" class="text-xs text-muted-foreground">{{ shortDay(date) }} 기록에 남습니다.</p>
          <!-- 재고 시작하므로 어느 단계에서나 맨 위 -->
          <EiaTimes v-if="liteTime(s.key)" lite :day="day" :fields="day.timeFields(s.key)" :hot="day.timerTarget(s.key)" />

          <!-- 과목 고르기: 금요일과 과목이 정해지지 않은 모의의 첫 단계 -->
          <div v-if="i === 0 && (isFriday || kind === 'mock') && !mockFixed" id="eia-pick" role="group" aria-labelledby="eia-pick-l">
            <h4 id="eia-pick-l" class="font-semibold">{{ kind === 'mock' ? '볼 과목 두 개 고르기' : '다시 쓸 과목 고르기' }}</h4>
            <ol v-if="kind === 'study' && sheet?.pick.length" class="mt-1 list-decimal space-y-0.5 pl-5"><li v-for="p in sheet.pick" :key="p">{{ p }}</li></ol>
            <p v-else-if="kind === 'study'" class="mt-1">{{ plan.weekdays[4] }}</p>
            <div class="mt-2 flex flex-wrap gap-2">
              <button v-for="p in picks" :key="p.name" type="button" :aria-pressed="draft.picked.includes(p.name)" :disabled="pickFull && !draft.picked.includes(p.name)" :class="[chip(draft.picked.includes(p.name)), 'gap-2']" @click="pick(p.name)">
                {{ p.name }}<span class="text-xs font-normal tabular-nums text-muted-foreground">{{ p.score || '점수 없음' }}</span><Badge v-if="p.first" variant="info">먼저</Badge>
              </button>
            </div>
            <p v-if="kind === 'study'" class="mt-1 empty:hidden" role="status">{{ swapped }}</p>
            <p v-if="kind === 'study'" class="mt-1 text-xs text-muted-foreground">점수는 이번 주에 이 기기에 적은 단답·논술 합계입니다.<template v-if="firstPicks.length"> 「먼저」는 점수가 없거나 가장 낮은 과목{{ weekScores.some(w => w.late) ? '(같으면 시간을 더 넘긴 과목)' : '' }}입니다.{{ firstPicks.length > 1 ? ' 여럿이면 막힌 곳을 보고 고르세요.' : '' }}</template></p>
            <template v-else>
              <p class="mt-1" role="status">{{ pickFull ? '두 과목을 골랐습니다. 바꾸려면 고른 과목을 다시 눌러 빼세요.' : draft.picked.length ? '한 과목 더 고르세요.' : '' }}</p>
              <p class="mt-1 text-xs text-muted-foreground">점수는 지난 14일 안에 이 기기에 적은 가장 최근 것입니다. 그 전 점수는 기록에서 봅니다.</p>
              <p class="mt-1 flex flex-wrap gap-x-5"><EiaLink :href="docHref('weeks')">주차별 진도기록</EiaLink><EiaLink :href="docHref('ledger')">일일 진도원장</EiaLink></p>
            </template>
            <EiaPast v-if="kind === 'study'" :list="stuckList" class="mt-3" />
          </div>

          <!-- 예열 -->
          <template v-if="s.key === 'warm'">
            <div v-for="q in questions" :key="q.code"><h4 class="font-semibold text-info">{{ codeName(q.code) }}</h4><p class="mt-0.5 leading-relaxed">{{ q.text }}</p></div>
            <p v-if="!isFriday && subjectMap" class="text-muted-foreground">{{ subject }}의 중심 주제 : {{ subjectMap.center }} <span class="text-xs">({{ OWN }})</span></p>
          </template>

          <!-- 말하기 · 백지 복기 -->
          <template v-else-if="s.key === 'talk' || s.key === 'blank'">
            <template v-if="sheet && s.key === 'talk'">
              <p>{{ readable(sheet.talk) }}</p>
              <div v-if="sheet.quote">
                <p class="rounded-lg bg-secondary px-3 py-2 leading-relaxed text-secondary-foreground">{{ showQuote ? flow(sheet.quote) : '가려 둠. 말한 뒤 다시 열어 확인하기' }}</p>
                <button type="button" :class="SMALL_BTN" class="mt-2" :aria-expanded="showQuote" @click="showQuote = !showQuote">{{ showQuote ? '가리고 말하기' : '흐름 다시 보기' }}</button>
              </div>
            </template>
            <EiaAnswers v-if="s.key === 'talk' && recallList.length" :list="recallList" @date="d => $emit('date', d)" />
            <EiaAnswers v-else-if="!(sheet && s.key === 'talk') && topicList.length" :list="topicList" :ask="s.key === 'blank' ? '쓴 뒤 답 확인' : undefined">
              <div v-if="s.key === 'blank' && refs" class="mt-2"><h4 class="font-semibold">근거를 맞춰 볼 자료</h4><EiaRefs :data="data" :refs="refs" /></div>
            </EiaAnswers>
            <p v-if="needPick">첫 단계에서 과목을 고르면 {{ s.key === 'blank' ? '쓸' : '말할' }} 주제가 나옵니다.</p>
            <EiaRecall v-else-if="s.key === 'talk'" :day="day" />
          </template>

          <!-- 정독 -->
          <template v-else-if="s.key === 'read'">
            <EiaRefs v-if="refs" :data="data" :refs="refs" />
            <p v-else-if="!needPick">이 날짜의 볼 자료는 아직 정하지 않았습니다. 과목 지도에서 {{ subject }} 주제 하나를 고르세요.</p>
            <button v-if="!refs && !needPick" type="button" :class="SMALL_BTN" @click="$emit('materials')">자료 탭에서 과목 지도 보기</button>
          </template>

          <!-- 쓰기 -->
          <template v-else-if="s.key === 'write'">
            <p v-if="needPick">첫 단계에서 과목을 고르면 문제가 나옵니다.</p>
            <article v-for="q in questions" :key="q.code">
              <h4 class="flex flex-wrap items-center gap-x-3 font-semibold text-info">{{ codeName(q.code) }} <span class="font-normal tabular-nums text-muted-foreground">{{ q.min }}분 · {{ q.points }}점</span> <Badge variant="outline" class="font-normal text-muted-foreground">{{ tagName(q.tag) }}</Badge></h4>
              <p class="mt-1 text-base leading-relaxed">{{ q.text }}</p>
            </article>
            <div v-if="!sheet && !needPick" id="eia-chosen" class="space-y-4">
              <div v-if="refItems.length">
                <p>이날 볼 자료의 100선 문항에서 단답 1개, 논술 1개를 골라 씁니다.</p>
                <ul class="mt-2 divide-y divide-border">
                  <li v-for="x in refItems" :key="x!.no" class="flex flex-wrap items-center gap-x-3 gap-y-1 py-1.5">
                    <span class="flex min-w-0 flex-1 basis-48 gap-2"><span class="w-7 shrink-0 text-right tabular-nums text-muted-foreground">{{ x!.no }}</span>{{ x!.title }}</span>
                    <span class="flex min-w-0 flex-wrap gap-2 max-sm:pl-9" role="group" :aria-label="`${x!.no}번을 쓸 문제로 고르기`">
                      <button v-for="c in choices" :key="c.key" type="button" :aria-pressed="c.item?.no === x!.no" :class="chip(c.item?.no === x!.no)" @click="choose(c.key, itemText(x!))">{{ c.key }}</button>
                    </span>
                  </li>
                </ul>
                <p class="mt-1 empty:hidden" role="status">{{ day.switched.value }}</p>
              </div>
              <template v-else>
                <p>{{ subject }} 기출에서 단답 1개, 논술 1개를 골라 씁니다.</p>
                <div class="form-grid max-w-xl">
                  <div v-for="c in choices" :key="c.key" class="form-field">
                    <label :for="`eia-q-${c.key}`">고른 {{ c.key }} 문제</label>
                    <input :id="`eia-q-${c.key}`" v-model="draft.chosen[c.key]" type="text" autocomplete="off" placeholder="예: 제28회 2번 비점오염원">
                  </div>
                </div>
              </template>
              <div class="flex flex-wrap gap-x-5 gap-y-1"><EiaLink :href="docHref('exams')">기출 출제지도</EiaLink><EiaLink :href="docHref('items')">100선 목차</EiaLink></div>
            </div>
            <EiaTimes v-if="!needPick" :day="day" :fields="day.timeFields(s.key)" :hot="day.timerTarget(s.key)" />
            <EiaLink v-if="sheet" :href="docHref('sheet')">인쇄용 실행지(채점표 포함)</EiaLink>
          </template>

          <!-- 채점 · 첨삭·오답 -->
          <template v-else-if="s.key === 'score' || s.key === 'fix'">
            <EiaChosen :list="choices" />
            <EiaRubric v-if="questions.length" :day="day" />
            <p v-else-if="needPick">첫 단계에서 과목을 고르면 채점표가 나옵니다.</p>
            <EiaScores v-else :day="day" :scoring="data.scoring" />
            <EiaLink :href="docHref('answer')">답안작성기준</EiaLink>
            <EiaStuck v-if="!needPick" :id="`eia-stuck-${s.key}`" :day="day" />
            <div v-if="s.key === 'fix' && refs && draft.stuck !== '없음'"><h4 class="font-semibold">막힌 곳 찾을 자료</h4><EiaRefs :data="data" :refs="refs" /></div>
          </template>

          <!-- 설명 -->
          <template v-else-if="s.key === 'explain'">
            <EiaAnswers v-if="explainList.length" :list="explainList" />
            <EiaAnswers v-else-if="topicList.length" :list="topicList" />
            <EiaStuck v-if="!needPick" id="eia-stuck-explain" :day="day" />
            <div v-if="refs && draft.stuck !== '없음'"><h4 class="font-semibold">막힌 곳 찾을 자료</h4><EiaRefs :data="data" :refs="refs" /></div>
          </template>

          <!-- 누적 복기 -->
          <template v-else-if="s.key === 'review'">
            <EiaAnswers v-if="recallList.length" :list="recallList" @date="d => $emit('date', d)" />
            <template v-else>
              <p>이날 복습일이 된 문제가 없습니다.<template v-if="nextReview"> 다음은 {{ shortDay(nextReview.due) }} {{ short(nextReview.subject) }}입니다.</template> 대신 아래 중심 주제와 지난 막힌 곳을 자료 없이 말해 봅니다.</p>
              <EiaAnswers v-if="topicList.length" :list="topicList" />
            </template>
            <EiaPast :list="stuckList" />
            <EiaRecall :day="day" />
          </template>

          <!-- 모의 -->
          <template v-else-if="s.key === 'prep'">
            <p v-if="mockFixed">4과목 가운데 {{ date === today ? '오늘' : '이날' }}은 {{ mockSubjects.join('·') }} 두 과목을 실제 교시 순서로 봅니다.<template v-if="otherDay"> 나머지 두 과목은 {{ shortDay(otherDay) }}입니다.</template></p>
            <p v-if="event?.goal">목표 : {{ event.goal }}</p>
            <p>문제 고르기와 답안작성기준 훑기는 여기서 마치고 자료를 덮습니다. 첫 과목을 마치면 20분 동안 쉽니다.</p>
            <div v-if="!needPick" class="form-grid max-w-xl">
              <div v-for="c in choices" :key="c.key" class="form-field">
                <label :for="`eia-q-${c.key}`">{{ c.key }} 고른 문제</label>
                <input :id="`eia-q-${c.key}`" v-model="draft.chosen[c.key]" type="text" autocomplete="off" placeholder="예: 제28회 기출">
              </div>
            </div>
            <div class="flex flex-wrap gap-x-5 gap-y-1"><EiaLink :href="docHref('exams')">기출 출제지도에서 문제 고르기</EiaLink><EiaLink :href="docHref('answer')">답안작성기준</EiaLink></div>
          </template>
          <template v-else-if="s.key.startsWith('exam-')">
            <p>{{ s.min }}분을 재고 자료 없이 씁니다. 시간이 끝나면 쓰던 곳에서 멈춥니다.</p>
            <EiaTimes v-if="!needPick" :day="day" :fields="day.timeFields(s.key)" :hot="day.timerTarget(s.key)" />
            <p v-if="!needPick" class="flex flex-wrap items-center gap-x-3 gap-y-1">고른 문제 : {{ choices.find(c => s.key === `exam-${c.key}`)?.text || '아직 적지 않음' }}<button v-if="!choices.find(c => s.key === `exam-${c.key}`)?.text" type="button" :class="SMALL_BTN" @click="goMockChosen(s.key)">준비 단계에서 적기</button></p>
          </template>
          <template v-else-if="s.key === 'mock-review'">
            <EiaChosen :list="choices" />
            <p>과목마다 100점으로 채점하고, 틀린 근거와 시간이 모자란 문제를 막힌 곳에 적습니다.</p>
            <EiaScores :day="day" :scoring="data.scoring" />
            <EiaStuck id="eia-stuck-mock-review" :day="day" />
            <EiaLink :href="docHref('answer')">답안작성기준</EiaLink>
          </template>

          <!-- 기록 -->
          <EiaRecord v-else-if="s.key === 'record'" :day="day" @pick="goPick()" @chosen="goChosen" @step="goFill" @today="emit('date', today)" @move="moveRecord" />

          <EiaWords />

          <div v-if="s.key !== 'record'" class="pt-1">
            <button v-if="filling === s.key" type="button" :class="[SMALL_BTN, 'mb-2 mr-2']" @click="focusStep(cameFrom)"><CornerDownLeft aria-hidden="true" />{{ cameFrom === 'record' ? '기록으로' : `${steps.find(x => x.key === cameFrom)?.name} 단계로` }} 돌아가기</button>
            <button v-if="isDone(s.key)" type="button" :class="SMALL_BTN" @click="undo(s.key)"><Undo2 aria-hidden="true" />끝냄 취소</button>
            <template v-else>
              <Button :variant="current === s.key ? 'solid' : 'default'" :class="current === s.key ? SOLID : ''" :disabled="needPick" :aria-describedby="needPick ? 'eia-need' : undefined" size="wrap" data-main aria-keyshortcuts="Control+Enter Meta+Enter" @click="finish(s.key)">
                <Check aria-hidden="true" />{{ s.name }} 끝냄<template v-if="nextAfter(s.key)"> · 다음 {{ nextAfter(s.key)!.name }}</template><EiaKey mod="ctrl" name="Enter" />
              </Button>
              <div v-if="asking === s.key" id="eia-ask" role="alert" class="mt-2 rounded-lg border border-warning-border bg-warning-soft px-3 py-2 text-foreground">
                <p>{{ timingName }}시간을 {{ passed }}분째 재고 있습니다. 끄는 것을 잊었다면 쓴 시간을 고르세요.</p>
                <div class="mt-2 flex flex-wrap gap-2">
                  <button v-if="timingGoal" type="button" :class="SMALL_BTN" @click="finish(s.key, 'goal')">목표 {{ timingGoal }}분 넣고 끝냄</button>
                  <button v-if="passed <= TIME_MAX" type="button" :class="SMALL_BTN" @click="finish(s.key, 'timed')">잰 {{ passed }}분 넣고 끝냄</button>
                  <button type="button" :class="SMALL_BTN" @click="finish(s.key, 'none')">시간은 비우고 끝냄</button>
                </div>
              </div>
              <p v-if="stopped === s.key" class="mt-1 text-destructive" role="alert">{{ wrongText(s.key) }}</p>
              <p v-else-if="wrongOf(s.key).length" class="mt-1 text-destructive">{{ wrongText(s.key) }}</p>
              <p v-else-if="!needPick && gapsOf(s.key).length" class="mt-1 text-muted-foreground">빈칸 : {{ gapsOf(s.key).join(', ') }}. 비운 채 넘어가도 기록 단계에서 채울 수 있습니다.</p>
              <p v-if="needPick" id="eia-need" class="mt-1 text-muted-foreground">{{ kind !== 'mock' ? '과목을 고르면' : draft.picked.length ? '한 과목 더 고르면' : '볼 과목 두 개를 고르면' }} 넘어갈 수 있습니다.</p>
            </template>
          </div>
        </EiaStep>
        <li v-if="justDone === s.key && isDone(s.key) && open !== s.key" class="px-4 py-3 pl-14 sm:pl-15"><button type="button" :class="SMALL_BTN" :aria-label="`${s.name} 끝냄 취소`" @click="undo(s.key)"><Undo2 class="size-4" aria-hidden="true" />끝냄 취소</button></li>
        <li v-if="s.rest" class="py-2 pl-14 pr-4 text-sm text-muted-foreground sm:pl-15 sm:pr-5">{{ s.rest }}분 쉬기</li>
        </template>
      </ol>
      <!-- 마지막 단계인 기록의 복사 버튼 바로 아래. 다 접혀 있어도 순서 끝에 보인다 -->
      <div v-if="allDone" class="flex flex-wrap items-center justify-between gap-3 rounded-b-xl border-t border-border bg-primary-soft px-4 py-3 text-sm text-primary-soft-foreground sm:px-5">
        <p><b class="font-semibold">순서를 모두 마쳤습니다.</b> 문안을 환평 봇에 붙여넣었으면 끝입니다.</p>
        <button type="button" :class="SMALL_BTN" @click="$emit('date', nextDay)">다음 공부일 {{ shortDay(nextDay) }}</button>
      </div>
      <p class="sr-only" role="status">{{ said }}</p>
    </section>

    <!-- 오늘 정보 -->
    <aside :class="[CARD, 'min-w-0']" aria-labelledby="eia-info">
      <h2 id="eia-info" :class="H2">{{ date === today ? '오늘' : shortDay(date) }} 정보</h2>
      <dl class="mt-2 divide-y divide-border text-sm [&>div]:py-2 [&_dt]:text-xs [&_dt]:text-muted-foreground">
        <div v-if="kind === 'mock'"><dt>모의</dt><dd>{{ event!.label }}</dd></div>
        <div v-if="subjectMap"><dt>과목</dt><dd><b class="font-semibold">{{ subjectMap.subject }}</b><br>{{ subjectMap.period }}교시 <span class="tabular-nums">{{ subjectMap.time }}</span></dd></div>
        <div v-if="week"><dt>{{ week.no }}주차 계획</dt><dd>{{ week.plan }}</dd></div>
        <div v-if="phase"><dt>단계</dt><dd>{{ phase.no }}단계 {{ phase.name }}</dd></div>
        <div v-if="episode">
          <dt>음원 {{ episode.ep }}</dt>
          <dd class="flex flex-wrap items-center gap-x-5">
            <EiaLink v-if="episode.audio" :href="episode.audio">듣기</EiaLink>
            <EiaLink v-if="episode.script" :href="docHref(`script${episode.ep.slice(2)}`)">대본</EiaLink>
            <EiaLink v-if="episode.summary" :href="summaryHref(episode.ep)">요약서</EiaLink>
          </dd>
        </div>
        <div v-if="nextReview"><dt>다음 복습</dt><dd>{{ shortDay(nextReview.due) }} {{ short(nextReview.subject) }} {{ nextReview.codes.length }}문제</dd></div>
        <div><dt>고정한 자료</dt><dd v-if="!pins.length">자료 탭에서 「고정」한 자료가 여기에 나옵니다.<br><button type="button" :class="LINK" @click="$emit('materials')">자료 탭에서 고르기</button></dd><dd v-else><ul><li v-for="p in pins" :key="p.href"><EiaLink :href="p.href">{{ p.text }}</EiaLink></li></ul></dd></div>
      </dl>
    </aside>
  </div>

  <EiaMapModal ref="figure" :maps="data.maps" />
</template>
