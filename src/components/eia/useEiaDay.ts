// 하루 화면의 계산 — 날짜 종류, 단계, 채점 합계, 한 줄 문안.
// 화면은 날짜와 자료 사본이 바뀔 때마다 새로 만들어지므로(EiaStudy.vue 의 :key) 초안에 딸린 값만 반응형이다.
import { computed, onUnmounted, reactive, ref, watch } from 'vue';
import {
  addDays, shortDay, weekdayIndex, weekdayName, type Check, type EiaStudy, type Question, type Refs,
} from '@/lib/eiaStudy';
import { wibDate } from '@/lib/datetime';
import { canSave, draftKey, emptyDraft, isEmptyDraft, mergeDraft, numberError, pastStuck, readDraft, readOpened, saveDraft, saveOpened, storedDraft, type Draft } from '@/lib/eiaDraft';

/** rest = 이 단계 뒤에 쉬는 분 */
export interface Step { key: string; name: string; min: number | null; hint: string; rest?: number }
/** 숫자 칸 하나. sum = 다른 칸에서 나온 합계(직접 적은 값이 없으면 이 값) */
export interface NumField { id: string; label: string; store: 'mins' | 'scores' | 'total'; key: string; max: number; unit: string; sum: string }
/** 말로 꺼내 볼 문제 하나 */
export interface Recall { code: string; name: string; text: string; from: string; step: number; check?: Check }

/** 모의 하루 = 두 과목 200분 + 가운데 휴식 20분 + 당일 복기 20분 */
const MOCK = { exam: 100, rest: 20, review: 20 };
const MOCK_KEY = '모의';
/** 쓰기 말고 다른 단계를 잰 시간의 이름 앞머리. 기록 문안에는 들어가지 않는다 */
const STEP_KEY = '단계-';
/** 쓰기 한 번에 넣을 수 있는 가장 긴 분. 이보다 길면 끄는 것을 잊은 것으로 본다 */
export const TIME_MAX = 240;

/** 240분판 단계 — 이름과 시간은 학습계획(plan.daily)에서, 하는 방법만 여기서 */
const DAILY: Record<string, [key: string, hint: string]> = {
  '정독': ['read', '볼 자료 읽기. 모자라면 카드 먼저'],
  '백지 복기': ['blank', '자료를 덮고 빈 종이에 목차와 근거 쓰기'],
  '쓰기': ['write', '자료 없이 단답 1·논술 1 쓰기'],
  '첨삭·오답': ['fix', '기준과 대조해 고치고 틀린 근거 적기'],
  '누적 복기': ['review', '복습일이 된 문제를 다시 말하기'],
};
const RECORD: Step = { key: 'record', name: '기록', min: null, hint: '문안을 복사해 환평 봇에 붙여넣기' };

/** 소수 첫째 자리까지 — 1.1 + 2.2 가 3.3000000000000003 이 되지 않게 */
const round1 = (n: number) => String(Math.round(n * 10) / 10);

const clean = (v: string) => v.replace(/[\s|]+/g, ' ').trim();

/** 맞출 시간의 두 배를, 짧은 단계는 20분 넘게 넘기면 끄는 것을 잊었는지 묻는다 */
const farOver = (goal: number) => Math.max(goal * 2, goal + 20);

export function useEiaDay(data: EiaStudy, date: string) {
  const { plan } = data;
  const subjects = plan.weekdays.slice(0, 4);
  const short = (s: string) => subjects.find(x => s.includes(x)) ?? s;
  const mapOf = (s: string) => data.maps.find(m => m.subject.includes(s));
  /** '실-단' → '실무 단답' */
  const codeName = (code: string) => {
    const s = subjects.find(x => x[0] === code[0]);
    return s && /-[단논]$/.test(code) ? `${s} ${code.endsWith('단') ? '단답' : '논술'}` : code;
  };

  /** 노트 문장 속 문제 코드를 이름으로 */
  const readable = (s: string) => s.replace(/[가-힣]-[단논](?![가-힣])/g, codeName);
  const textOf = (code: string) => data.sheet.flatMap(s => s.questions).find(q => q.code === code)?.text ?? '';

  // ── 날짜 종류 ──
  const weekday = weekdayIndex(date);
  const event = plan.events.find(e => e.days.includes(date));
  const startDays = data.start.days;
  const kind = date > plan.exam.date ? 'after'
    : date === plan.exam.date ? 'exam'
      : date < startDays[0].date ? 'before'
        : weekday > 4 ? 'weekend'
          : event ? 'mock' : 'study';
  const isFriday = weekday === 4;
  const sheet = data.sheet.find(s => s.date === date);
  const week = data.weeks.find(w => w.from <= date && date <= w.to);
  const phase = plan.phases.find(p => p.no === week?.phase);
  const audio = plan.audio.find(x => x.date === date);
  const episode = audio && data.episodes.find(e => e.ep === audio.ep);

  // ── 초안 ──
  const draft = reactive<Draft>(readDraft(date));
  const saved = ref(canSave());
  const copy = (d: Draft) => JSON.parse(JSON.stringify(d)) as Draft;
  /** 이 탭이 마지막으로 저장소와 맞춘 값 */
  let base = copy(draft);
  /** 다른 탭이 그사이 바꾼 값과 합쳐 저장하고, 합친 값을 화면에도 옮긴다 */
  function sync() {
    const stored = storedDraft(date);
    const next = copy(stored ? mergeDraft(base, draft, stored) : draft);
    saved.value = saveDraft(date, next);
    if (!saved.value) return;
    base = copy(next);
    for (const k of Object.keys(next) as (keyof Draft)[]) {
      if (JSON.stringify(draft[k]) !== JSON.stringify(next[k])) Object.assign(draft, { [k]: next[k] });
    }
  }
  watch(draft, sync, { deep: true });
  const onStorage = (e: StorageEvent) => { if (e.key === draftKey(date) && e.newValue) sync(); };
  window.addEventListener('storage', onStorage);
  onUnmounted(() => window.removeEventListener('storage', onStorage));

  // ── 과목: 월~목은 고정, 금요일은 직접 고른다 ──
  const subject = computed(() => (kind !== 'study' ? '' : isFriday ? draft.picked[0] ?? '' : subjects[weekday]));
  const subjectMap = computed(() => (subject.value ? mapOf(subject.value) : undefined));

  /** 모의 과목 — 이틀에 나누는 모의는 실제 교시 순서로 첫날 1·2교시, 이튿날 3·4교시. 그 밖에는 두 과목을 고른다 */
  const mockFixed = kind === 'mock' && event!.days.length === 2
    ? data.maps.filter(m => Math.ceil(m.period / 2) === event!.days.indexOf(date) + 1).map(m => short(m.subject)) : null;
  const mockSubjects = computed(() => mockFixed
    ?? data.maps.map(m => short(m.subject)).filter(s => draft.picked.includes(s)));

  /** 금요일 과목 바꾸기. 끝냄 표시는 과목마다 따로 두고, 앞 과목에서 고른 문제는 남기지 않는다 */
  const swapped = ref('');
  function swap(from: string, to: string) {
    const kept = draft.done.length;
    const others = Object.fromEntries(Object.entries(draft.doneOf).filter(([k]) => k !== from && k !== to));
    const back = draft.doneOf[to] ?? [];
    draft.doneOf = from && kept ? { ...others, [from]: [...draft.done] } : others;
    draft.done = back;
    draft.picked = to ? [to] : [];
    draft.chosen = {};
    swapped.value = [
      kept ? `${from}에서 끝낸 단계 ${kept}개는 ${from} 과목을 다시 고르면 돌아옵니다.` : '',
      back.length ? `${to}에서 끝냈던 단계 ${back.length}개를 되살렸습니다.` : '',
    ].filter(Boolean).join(' ');
  }

  /** 다시 누르면 빠진다. 고를 수 있는 수(모의 둘, 금요일 하나)를 채우면 모의는 나머지를 잠그고 금요일은 바꾼다 */
  function pick(s: string) {
    if (!draft.timing?.key.startsWith(STEP_KEY)) stopTimer(); // 과목을 바꾸면 재던 칸이 화면에서 사라진다
    if (kind !== 'mock') { swap(draft.picked[0] ?? '', draft.picked[0] === s ? '' : s); return; }
    if (draft.picked.includes(s)) draft.picked = draft.picked.filter(x => x !== s);
    else if (draft.picked.length < 2) draft.picked = [...draft.picked, s];
  }

  // ── 단계 ──
  /** 계획한 분량 — 실행지가 있는 동안은 60분판 */
  const planned = (d: string): 60 | 240 => (data.sheet.some(s => s.date >= d) ? 60 : 240);
  /** 지난 14일 가운데 마지막으로 직접 고른 분량. 계획한 분량이 바뀌면 이어 가지 않는다 */
  const lastMode = Array.from({ length: 14 }, (_, i) => addDays(date, -1 - i))
    .filter(d => planned(d) === planned(date)).map(d => readDraft(d).mode).find(m => m !== null);
  const mode = computed<60 | 240>({
    get: () => draft.mode ?? lastMode ?? planned(date),
    // 바꾼 분량에 없는 단계를 재고 있었으면 끝낸다
    set: (m) => { draft.mode = m; if (draft.timing && !steps.value.some(s => s.key === timingStep.value)) stopTimer(); },
  });
  const sheetSteps = (sheet ?? data.sheet[0]).steps;
  const sheetMin = (...names: string[]) => sheetSteps.filter(s => names.includes(s.name)).reduce((a, s) => a + s.min, 0);

  const steps = computed<Step[]>(() => {
    if (kind === 'mock') {
      return [
        { key: 'prep', name: '준비', min: null, hint: '문제를 고르고 자료를 치운 뒤 답안지와 시계 준비' },
        // 과목을 고르기 전에도 하루 길이와 순서는 그대로 보인다
        ...['첫째 과목', '둘째 과목'].map((blank, i) => ({
          key: `exam-${mockSubjects.value[i] ?? i + 1}`, name: `${mockSubjects.value[i] ?? blank} 쓰기`, min: MOCK.exam, hint: '단답 3문제 25점, 논술 3문제 75점', rest: i ? 0 : MOCK.rest,
        })),
        { key: 'mock-review', name: '채점·복기', min: MOCK.review, hint: '기준으로 채점하고 막힌 곳만 적기' },
        RECORD,
      ];
    }
    if (mode.value === 240) {
      return [...plan.daily.map(d => ({ key: DAILY[d.name]?.[0] ?? d.name, name: d.name, min: d.min, hint: DAILY[d.name]?.[1] ?? '' })), RECORD];
    }
    return [
      { key: 'warm', name: '예열', min: sheetMin('예열'), hint: isFriday ? '이번 주 점수를 보고 과목 고르기' : sheet ? '문제를 읽고 떠올리기만 하기' : '중심 주제를 보고 떠올리기만 하기' },
      { key: 'talk', name: '말하기', min: sheetMin('말하기'), hint: '자료를 덮고 소리 내어 설명하기' },
      { key: 'write', name: '쓰기', min: sheetMin('단답', '논술'), hint: `자료 없이 쓰기 : 단답 ${sheetMin('단답')}분, 논술 ${sheetMin('논술')}분` },
      { key: 'score', name: '채점', min: sheetMin('채점'), hint: '채점표로 점수 매기기' },
      { key: 'explain', name: '설명', min: sheetMin('설명'), hint: '막힌 곳만 자료에서 찾아 말로 설명하기', rest: sheetMin('휴식') },
      RECORD,
    ];
  });
  const totalMin = computed(() => (kind === 'mock'
    ? 2 * MOCK.exam + MOCK.rest + MOCK.review
    : mode.value === 240 ? plan.daily.reduce((a, d) => a + d.min, 0) : sheetSteps.reduce((a, s) => a + s.min, 0)));

  // ── 볼 자료: 금요일은 그 주에 본 자료 가운데 고른 과목 것을 다시 본다 ──
  const refs = computed<Partial<Refs> | undefined>(() => {
    const row = startDays.find(d => d.date === date);
    if (!isFriday) return row;
    const same = startDays.find(d => d.date >= addDays(date, -4) && d.date < date && d.subject === subject.value);
    if (!same || !row) return same ?? row;
    return { ...same, items: [...row.items, ...same.items] };
  });
  const refItems = computed(() => (refs.value?.items ?? []).map(n => data.items.find(i => i.no === n)).filter(i => !!i));

  // ── 실행지가 없는 날 직접 고른 문제 ── 목록에서 고르면 '12. 제목', 직접 적으면 적은 그대로
  const itemText = (x: { no: number; title: string }) => `${x.no}. ${x.title}`;
  const choiceOf = (key: string) => {
    const text = clean(draft.chosen[key] ?? '');
    return { key, text, item: data.items.find(x => itemText(x) === text) };
  };
  const choices = computed(() => (sheet ? [] : kind === 'mock' ? mockSubjects.value : ['단답', '논술']).map(choiceOf));
  /** 한 문제는 단답·논술 가운데 하나로만 고른다. 다시 누르면 빠진다 */
  const switched = ref('');
  function choose(key: string, text: string) {
    const on = draft.chosen[key] === text;
    const from = Object.keys(draft.chosen).find(k => k !== key && draft.chosen[k] === text);
    switched.value = from && !on ? `${text.split('.')[0]}번을 ${from}에서 ${key === '단답' ? '단답으로' : '논술로'} 옮겼습니다. ${from} 문제를 다시 고르세요.` : '';
    draft.chosen = { ...Object.fromEntries(Object.entries(draft.chosen).filter(([k, v]) => k !== key && v !== text)), ...(on ? {} : { [key]: text }) };
  }

  // ── 문제와 채점 ──
  const questions = computed<Question[]>(() => {
    const all = sheet?.questions ?? [];
    // 문제 번호 첫 글자가 과목 약칭의 첫 글자와 같다(정-단, 국-논 …)
    return sheet?.pick.length ? all.filter(q => subject.value && q.code[0] === subject.value[0]) : all;
  });
  const rubricOf = (code: string) => data.sheet.flatMap(s => s.rubrics).find(r => r.code === code);
  /** 채점표 칸을 모두 맞게 채웠을 때만 합계가 나온다 */
  function markSum(d: Draft, code: string): string {
    const rows = rubricOf(code)?.rows ?? [];
    const marks = rows.map((r, i) => [d.marks[`${code}:${i}`] ?? '', r.points] as const);
    return marks.length && marks.every(([m, max]) => m && !numberError(m, max, '점'))
      ? round1(marks.reduce((a, [m]) => a + Number(m), 0)) : '';
  }
  const codes = computed(() => (['단', '논'] as const).map(k => `${subject.value[0] ?? '_'}-${k}`));
  /** 직접 적은 점수가 먼저, 없으면 채점표 합계 */
  const scoreOf = (d: Draft, code: string) => d.scores[code] ?? markSum(d, code);

  // ── 쓴 시간: 잰 값이 있으면 계획 시간 대신 쓴다 ──
  const minsOf = (key: string) => {
    const v = draft.mins[key]?.trim();
    return v && !numberError(v, 240, '분') ? Number(v) : null;
  };
  const mockKey = (s: string) => `${MOCK_KEY}-${s}`;
  /** 시간 재기의 목표 분. 240분판은 단답·논술을 나눈 계획이 없다 */
  const goalOf = (key: string) => (key.startsWith(STEP_KEY) ? steps.value.find(s => s.key === key.slice(STEP_KEY.length))?.min ?? null : kind === 'mock' ? MOCK.exam : mode.value === 60 ? sheetMin(key.endsWith('단') ? '단답' : '논술') : null);
  function timed(step: Step): number | null {
    if (step.key.startsWith('exam-')) return minsOf(mockKey(step.key.slice(5)));
    if (step.key !== 'write') return minsOf(STEP_KEY + step.key);
    const own = codes.value.map(minsOf);
    if (own.every(v => v === null)) return null;
    const all = own.map((v, i) => v ?? goalOf(codes.value[i]));
    return all.some(v => v === null) ? null : all.reduce<number>((a, v) => a + v!, 0);
  }
  /** 끝냄으로 표시한 단계의 시간 합계. measured = 잰 시간이 들어갔는지 */
  const doneMin = computed(() => {
    const done = steps.value.filter(s => draft.done.includes(s.key));
    // 아직 끝냄을 누르지 않은 단계도 잰 시간은 더한다
    const open = steps.value.filter(s => !done.includes(s)).flatMap(s => (s.key === 'write' ? codes.value.map(minsOf) : [timed(s)])).filter(v => v !== null);
    return {
      sum: round1(done.reduce((a, s) => a + (timed(s) ?? s.min ?? 0), 0) + open.reduce((a, v) => a + v, 0)),
      measured: open.length > 0 || done.some(s => timed(s) !== null), guessed: done.some(s => s.min && timed(s) === null),
    };
  });

  /** 금요일: 이번 주 월~목에 이 기기에 적은 점수 */
  const weekScores = isFriday && kind === 'study' ? subjects.map((s, i) => {
    const on = addDays(date, i - 4);
    const d = readDraft(on);
    const own = ['단', '논'].map(k => `${s[0]}-${k}`);
    const [a, b] = own.map(k => scoreOf(d, k));
    // 쓴 시간이 둘 다 있고 그날이 실행지를 쓴 60분판이면 목표를 얼마나 넘겼는지도 본다
    const used = own.map(k => (d.mins[k] && !numberError(d.mins[k], TIME_MAX, '분') ? Number(d.mins[k]) : null));
    const goal = d.mode !== 240 && data.sheet.some(x => x.date === on) ? sheetMin('단답', '논술') : null;
    return {
      subject: s, sum: a && b ? round1(Number(a) + Number(b)) : null,
      late: goal && used.every(v => v !== null) ? Number(round1(used[0]! + used[1]! - goal)) : null,
    };
  }) : [];
  /** 금요일에 먼저 볼 과목 — 점수가 없는 과목, 합계가 가장 낮은 과목, 같으면 시간을 가장 많이 넘긴 과목. 적은 점수가 하나도 없으면 가리지 않는다 */
  const firstPicks = (() => {
    if (!weekScores.some(w => w.sum !== null)) return [];
    const none = weekScores.filter(w => w.sum === null);
    if (none.length) return none.map(w => w.subject);
    const low = Math.min(...weekScores.map(w => Number(w.sum)));
    const lows = weekScores.filter(w => Number(w.sum) === low);
    const late = Math.max(...lows.map(w => w.late ?? 0));
    return lows.filter(w => (w.late ?? 0) === late).map(w => w.subject);
  })();

  /** 모의 과목을 고를 때 볼 점수 — 지난 14일에 이 기기에 적은 가장 최근 것 */
  function recentScore(s: string): string {
    for (let i = 1; i <= 14; i++) {
      const on = addDays(date, -i);
      const d = readDraft(on);
      const mock = d.scores[mockKey(s)];
      if (mock) return `${mock}/100 · ${shortDay(on)}`;
      const [a, b] = ['단', '논'].map(k => scoreOf(d, `${s[0]}-${k}`));
      if (a && b) return `${round1(Number(a) + Number(b))}/34 · ${shortDay(on)}`;
    }
    return '';
  }

  // ── 말로 꺼낼 문제: 복습일이 된 것 + 어제 쓴 것 ──
  const allChecks = data.sheet.flatMap(s => s.checks);
  const recalls: Recall[] = [
    ...data.reviews.filter(r => r.due === date).flatMap(r => r.codes.map(code => ({ code, from: r.from, step: r.step }))),
    ...(sheet?.checks ?? []).filter(c => c.when === '어제').map(c => ({ code: c.code, from: addDays(date, -1), step: 1 })),
  ].filter((r, i, all) => all.findIndex(x => x.code === r.code) === i).map(r => ({
    ...r, name: codeName(r.code), text: textOf(r.code), check: allChecks.find(c => c.code === r.code),
  }));
  const explains = (sheet?.checks ?? []).filter(c => c.when !== '어제');
  const stuckList = pastStuck(date).map(x => ({
    ...x, subject: plan.events.some(e => e.days.includes(x.date)) ? '모의' : subjects[weekdayIndex(x.date)] ?? x.picked[0] ?? '',
  }));
  const nextReview = data.reviews.find(r => r.due > date);

  // ── 한 줄 문안 ──
  /** 단답·논술(모의는 두 과목) 가운데 실제로 쓴 것 — 단계를 끝냈거나, 시간·점수를 적은 것 */
  const wrote = computed(() => {
    // 「abc」처럼 잘못 적은 값은 쓴 것으로 치지 않는다
    const right = (v: string | undefined, max: number, unit: string) => !!v?.trim() && !numberError(v, max, unit);
    const has = (key: string, sum = '') => right(draft.mins[key], TIME_MAX, '분') || right(draft.scores[key], key.endsWith('단') ? 9 : key.endsWith('논') ? 25 : 100, '점') || !!sum;
    return kind === 'mock'
      ? mockSubjects.value.filter(s => draft.done.includes(`exam-${s}`) || right(draft.mins[MOCK_KEY], 400, '분') || has(mockKey(s)))
      : ['단답', '논술'].filter((_, i) => draft.done.includes('write') || has(codes.value[i], markSum(draft, codes.value[i])));
  });
  /** 직접 적지 않았을 때의 한 일 — 끝냄으로 표시한 것만 넣는다. 아무것도 안 했으면 비워 둔다 */
  const defaultDid = computed(() => {
    // 앞날 화면에서 쓴 것을 옮겨 왔으면 쓴 문제의 이름은 그날 것이다
    const from = draft.moved?.wrote && wrote.value.length ? draft.moved : null;
    const own = from ? data.sheet.find(s => s.date === from.from) : sheet;
    if (kind === 'mock') {
      const names = wrote.value;
      if (!names.length) return '';
      return `${event!.label} : ${names.map((n) => { const c = clean(choices.value.find(x => x.key === n)?.text ?? ''); return c ? `${n}(${c})` : n; }).join('·')}`;
    }
    if (own) {
      // '60분판 실행지 1일차, 실-단·실-논 작성' 에서 앞은 그대로 두고, 뒤는 실제로 쓴 것만 남긴다
      const [name, what = ''] = own.line.split(' | ')[1].replace(/^60분판 /, '').split(', ');
      const did = wrote.value.length
        ? `${wrote.value.map(k => `${from?.subject || subject.value || '__'} ${k}`).join('·')}${what.endsWith('다시 작성') ? ' 다시' : ''} 작성`
        : steps.value.filter(s => s.key !== 'record' && draft.done.includes(s.key)).map(s => s.name).join('·');
      return did && `${name}, ${did}`;
    }
    const chosen = (from ? ['단답', '논술'].map(key => choiceOf(key)) : choices.value).filter(c => c.text).map(c => `${c.key} ${c.item ? `${c.item.no}번` : c.text}`).join('·');
    return steps.value.filter(s => s.key !== 'record' && (draft.done.includes(s.key) || (s.key === 'write' && wrote.value.length)))
      .map(s => s.name + (s.key === 'write' && chosen ? `(${chosen})` : '')).join('·');
  });
  /** 이날 말로 꺼낼 것이 정해져 있는지 — 60분판은 말하기 단계가 늘 있고, 240분판은 복습일이 된 문제가 있을 때만 */
  const needRecall = computed(() => kind !== 'mock' && (mode.value === 60 || recalls.some(r => r.check)));

  const numbers = computed<NumField[]>(() => {
    // 모두 잰 시간일 때만 저절로 넣는다. 목표 시간이 섞인 합계는 기록 단계에서 눌러야 들어간다
    const total: NumField = { id: 'eia-total', label: '오늘 총 학습(분)', store: 'total', key: '', max: 960, unit: '분', sum: +doneMin.value.sum && !doneMin.value.guessed ? doneMin.value.sum : '' };
    if (kind === 'mock') {
      const own = mockSubjects.value.map(s => minsOf(mockKey(s)));
      return [
        { id: 'eia-m1', label: '응시 시간(분)', store: 'mins', key: MOCK_KEY, max: 400, unit: '분', sum: own.length === 2 && own.every(v => v !== null) ? round1(own[0]! + own[1]!) : '' },
        ...mockSubjects.value.map((s, i): NumField => ({ id: `eia-s${i + 1}`, label: `${s} 점수 /100`, store: 'scores', key: mockKey(s), max: 100, unit: '점', sum: '' })),
        total,
      ];
    }
    const [a, b] = codes.value;
    return [
      { id: 'eia-m1', label: '단답(분)', store: 'mins', key: a, max: TIME_MAX, unit: '분', sum: '' },
      { id: 'eia-m2', label: '논술(분)', store: 'mins', key: b, max: TIME_MAX, unit: '분', sum: '' },
      { id: 'eia-s1', label: '단답 점수 /9', store: 'scores', key: a, max: 9, unit: '점', sum: markSum(draft, a) },
      { id: 'eia-s2', label: '논술 점수 /25', store: 'scores', key: b, max: 25, unit: '점', sum: markSum(draft, b) },
      total,
    ];
  });
  const rawOf = (f: NumField) => ((f.store === 'total' ? draft.total : draft[f.store][f.key]) ?? f.sum);
  const errorOf = (f: NumField) => numberError(rawOf(f), f.max, f.unit);
  /** 문안에 들어갈 값 — 잘못된 값은 넣지 않는다 */
  const valueOf = (id: string) => {
    const f = numbers.value.find(x => x.id === id);
    return f && !errorOf(f) ? rawOf(f).trim() : '';
  };
  function setNumber(f: NumField, v: string) {
    // 한글 자판에서 들어온 전각 숫자(１２)는 반각으로 바꿔 받는다
    const n = v.normalize('NFKC');
    if (f.store === 'total') draft.total = n; else draft[f.store][f.key] = n;
  }

  /** 채점표가 없는 날의 점수 칸 — 기록 단계와 같은 값 */
  const scoreFields = computed(() => numbers.value.filter(f => f.store === 'scores'));

  // ── 시간 재기: 한 번에 하나만. 다른 것을 시작하면 앞의 것을 끝낸다 ──
  /** 그 단계에서 시간을 재는 칸 */
  function timeFields(step: string): NumField[] {
    if (step === 'write') return numbers.value.filter(f => f.store === 'mins');
    const own = (name: string, key: string): NumField[] => [{ id: '', label: `${name}(분)`, store: 'mins', key, max: TIME_MAX, unit: '분', sum: '' }];
    if (step.startsWith('exam-')) return own(step.slice(5), mockKey(step.slice(5)));
    const found = steps.value.find(s => s.key === step);
    return found?.min ? own(found.name, STEP_KEY + step) : [];
  }
  const timingStep = computed(() => (!draft.timing ? '' : draft.timing.key.startsWith(STEP_KEY) ? draft.timing.key.slice(STEP_KEY.length) : kind === 'mock' ? draft.timing.key.replace(`${MOCK_KEY}-`, 'exam-') : 'write'));
  // 재는 동안 지난 분과, 봇 점검 시각(21:30)이 지났는지가 이 시계를 본다
  const now = ref(Date.now());
  const tick = window.setInterval(() => { now.value = Date.now(); }, 5000);
  onUnmounted(() => window.clearInterval(tick));
  const today = computed(() => wibDate(new Date(now.value)));
  const ahead = computed(() => date > today.value);
  const passed = computed(() => Math.max(0, Math.floor((now.value - (draft.timing?.at ?? now.value)) / 60_000)));
  /** 재고 있는 칸이 맞출 시간. 240분판은 단답·논술을 나눈 계획이 없어, 두 칸을 더해 쓰기 단계 시간과 견준다 */
  const aim = computed(() => {
    const key = draft.timing?.key;
    if (!key) return null;
    const goal = goalOf(key);
    if (goal !== null) return { goal, used: passed.value, name: '목표' };
    if (!writeMin.value) return null;
    const other = codes.value.filter(c => c !== key).reduce((a, c) => a + (minsOf(c) ?? 0), 0);
    return { goal: writeMin.value, used: Number(round1(passed.value + other)), name: `쓰기 ${writeMin.value}분` };
  });
  const writeMin = computed(() => (kind === 'mock' ? null : steps.value.find(s => s.key === 'write')?.min ?? null));
  /** 맞출 시간을 넘긴 분. 맞출 시간이 없거나 아직이면 null, 막 닿았으면 0 */
  const over = computed(() => (aim.value && aim.value.used >= aim.value.goal ? Number(round1(aim.value.used - aim.value.goal)) : null));
  /** 끄는 것을 잊은 듯한 재기 */
  const forgot = computed(() => !!draft.timing && (passed.value > TIME_MAX || (!!aim.value && aim.value.used >= farOver(aim.value.goal))));

  /** 들어간 시간이 지나치게 길 때의 알림. 길지 않으면 '' */
  function tooLong(key: string): string {
    const m = minsOf(key);
    // 240분판은 단답·논술을 나눈 목표가 없어 쓰기 단계 시간과, 모의의 응시 시간은 두 과목 시간과 견준다
    const [goal, name] = key === MOCK_KEY ? [2 * MOCK.exam, '두 과목'] : goalOf(key) !== null ? [goalOf(key), '목표'] : codes.value.includes(key) ? [writeMin.value, '쓰기 단계'] : [null, ''];
    if (!goal || m === null || m < farOver(goal)) return '';
    const last = lastTimed.value;
    const timedNow = last?.key === key && last.how === 'set' && m === Math.round(last.ms / 60_000);
    return `${name} ${goal}분보다 많이 깁니다. ${timedNow ? '끄는 것을 잊었으면' : '잘못 적었으면'} 고치세요.`;
  }

  /** 방금 끝낸 재기 — was: 지워진 앞의 값, how: 넣음 · 1분이 안 되거나 240분을 넘겨 안 넣음 · 취소, ms: 잰 길이 */
  const lastTimed = ref<{ key: string; was: string; how: 'set' | 'short' | 'long' | 'cancel'; ms: number } | null>(null);
  function endTimer(cancel: boolean) {
    if (!draft.timing) return;
    const { key, at } = draft.timing;
    const ms = Date.now() - at;
    const how = cancel ? 'cancel' : ms < 60_000 ? 'short' : Math.round(ms / 60_000) > TIME_MAX ? 'long' : 'set';
    lastTimed.value = { key, was: draft.mins[key] ?? '', how, ms };
    draft.timing = null;
    if (how === 'set') draft.mins[key] = String(Math.round(ms / 60_000));
  }
  const stopTimer = () => endTimer(false);
  const cancelTimer = () => endTimer(true);
  /** 재던 것이 있으면 끝낸다. 그 결과는 남겨 두어 그 칸에서 되돌리거나 이어서 잴 수 있게 한다. ms = 이미 잰 길이(이어서 잴 때) */
  function startTimer(key: string, ms = 0) {
    stopTimer();
    if (lastTimed.value?.key === key) lastTimed.value = null;
    now.value = Date.now();
    draft.timing = { key, at: now.value - ms };
    const step = steps.value.find(s => s.key === timingStep.value)?.name ?? '';
    Object.assign(draft.timing, { name: timingStep.value === 'write' ? (key.endsWith('단') ? '단답' : '논술') : step, goal: goalOf(key) });
  }
  /** 이어서 재기 — 방금 넣은 값을 물리고 잰 길이부터 다시 잰다 */
  function resumeTimer() {
    const last = lastTimed.value;
    if (!last) return;
    if (last.how === 'set') draft.mins[last.key] = last.was;
    startTimer(last.key, last.ms);
  }
  /** 끄는 것을 잊은 재기 대신 목표 시간을 넣는다 */
  function setGoalTime(key: string) {
    if (draft.timing?.key === key) draft.timing = null;
    lastTimed.value = null;
    draft.mins[key] = String(goalOf(key));
  }
  function restoreTime() {
    if (lastTimed.value) draft.mins[lastTimed.value.key] = lastTimed.value.was;
    lastTimed.value = null;
  }
  /** 단축키가 다룰 칸 — 재고 있는 칸, 없으면 그 단계에서 아직 비어 있는 첫 칸 */
  const timerTarget = (step: string) => draft.timing?.key ?? timeFields(step).find(f => !rawOf(f))?.key;

  // ── 오늘이 아닌 날에 적은 기록 ──
  /** 이 화면을 열었을 때의 초안. 앞날은 아무것도 없던 때와, 지난날은 연 때와 견준다. 오늘은 null */
  const start = ref<Draft | null>(ahead.value ? emptyDraft() : date < today.value ? readOpened(date) ?? copy(draft) : null);
  const keepStart = () => { if (!ahead.value && start.value) saveOpened(date, copy(start.value)); };
  keepStart();
  // 켜 둔 채 자정을 넘기면 그때부터 새로 적는 것을 가린다
  watch(today, () => { if (date < today.value && !start.value) { start.value = copy(draft); keepStart(); } });
  onUnmounted(() => saveOpened(date, null));
  const TEXTS = [['did', '한 일'], ['stuck', '막힌 곳'], ['recall', '자료 없이 말하기'], ['total', '총 학습'], ['audio', '음원']] as const;
  const isWritten = (v: string | null | undefined) => !!v?.trim();
  /** 이날 비어 있던 자리에 새로 적은 것. 있던 값을 고친 것은 그날 기록을 고친 것으로 본다 */
  const fresh = computed(() => {
    const was = start.value;
    if (!was) return null;
    const cells = (k: 'mins' | 'marks' | 'chosen') => Object.keys(draft[k]).filter(x => isWritten(draft[k][x]) && !isWritten(was[k][x]));
    return {
      mins: cells('mins'), marks: cells('marks'), chosen: cells('chosen'),
      scores: [...codes.value, ...mockSubjects.value.map(mockKey)].filter(c => scoreOf(draft, c) && !scoreOf(was, c)),
      texts: TEXTS.filter(([k]) => isWritten(draft[k]) && !isWritten(was[k])),
      done: draft.done.filter(k => !was.done.includes(k)), timing: !!draft.timing && !was.timing,
    };
  });
  const strayed = computed(() => !!fresh.value && Object.values(fresh.value).some(v => (Array.isArray(v) ? v.length : v)));
  /** 오늘 초안에서 이미 쓴 문제가 있는지 */
  const hasWritten = (d: Draft, own: string[]) => d.done.includes('write') || own.some(c => isWritten(d.mins[c]) || scoreOf(d, c));

  /** 새로 적은 것을 오늘 기록의 빈칸에 넣어 본다. 오늘 값이 있으면 그 값을 두고, 넣지 못한 것은 원래 날에 남긴다 */
  function planMove() {
    const f = fresh.value!;
    const to = today.value;
    const friday = weekdayIndex(to) === 4;
    const before = readDraft(to);
    const own = friday ? before.picked[0] ?? subject.value : subjects[weekdayIndex(to)];
    const toCodes = ['단', '논'].map(k => `${own[0]}-${k}`);
    const after = { ...copy(before), moved: null };
    const left = copy(draft);
    const kept: string[] = [];
    let count = 0;
    const put = (name: string, had: string | null | undefined, value: string, set: () => void, drop: () => void) => {
      if (isWritten(had) && had!.trim() !== value.trim()) { kept.push(name); return; }
      if (!isWritten(had)) set();
      drop();
      count += 1;
    };
    const codeAt = (key: string) => toCodes[codes.value.indexOf(key)];
    for (const key of f.mins) {
      const k = codeAt(key) ?? key;
      const name = key.startsWith(STEP_KEY) ? steps.value.find(s => s.key === key.slice(STEP_KEY.length))?.name ?? '' : key.endsWith('단') ? '단답' : '논술';
      put(`${name} 시간`, before.mins[k], draft.mins[key], () => { after.mins[k] = draft.mins[key]; }, () => { delete left.mins[key]; });
    }
    // 채점표 칸은 문제가 달라 합계만 옮긴다. 다 채우지 못한 채점표는 그대로 둔다
    for (const key of f.scores) {
      const k = codeAt(key);
      const sum = scoreOf(draft, key);
      put(`${key.endsWith('단') ? '단답' : '논술'} 점수`, scoreOf(before, k), sum, () => { after.scores[k] = sum; }, () => {
        delete left.scores[key];
        for (const m of f.marks) if (m.startsWith(`${key}:`)) delete left.marks[m];
      });
    }
    if (f.marks.some(m => left.marks[m] !== undefined && !f.scores.includes(m.split(':')[0]))) kept.push('채점표');
    for (const key of f.chosen) put(`고른 ${key} 문제`, before.chosen[key], draft.chosen[key], () => { after.chosen[key] = draft.chosen[key]; }, () => { delete left.chosen[key]; });
    for (const [key, name] of f.texts) {
      if (key === 'audio' && !plan.audio.some(x => x.date === to)) { kept.push(name); continue; }
      put(name, before[key], draft[key]!, () => { Object.assign(after, { [key]: key === 'did' ? clean(draft.did) : draft[key] }); }, () => { Object.assign(left, { [key]: key === 'total' ? null : '' }); });
    }
    for (const key of f.done) { if (!after.done.includes(key)) after.done.push(key); count += 1; }
    left.done = left.done.filter(k => !f.done.includes(k));
    if (friday && !after.picked.length) after.picked = [own];
    if (isEmptyDraft(before)) after.mode = mode.value === planned(to) ? null : mode.value;
    left.timing = null;
    // 모두 옮겼으면 앞날은 처음처럼 비운다
    const rest = ahead.value && !kept.length ? { ...emptyDraft(), mode: draft.mode } : left;
    return { to, before, after, left: rest, kept, count, wrote: !!wrote.value.length && !hasWritten(before, toCodes) };
  }
  /** 옮길 수 없는 까닭. 옮길 수 있거나 적은 것이 없으면 '' */
  const stuckHere = computed(() => {
    if (!strayed.value) return '';
    const to = today.value;
    if (kind !== 'study') return '모의 기록은 칸이 달라 옮길 수 없습니다.';
    if (to < startDays[0].date) return '첫 공부일 전이라 아직 옮길 오늘 기록이 없습니다.';
    if (weekdayIndex(to) > 4) return '오늘은 쉬는 날이라 옮길 오늘 기록이 없습니다.';
    if (plan.events.some(e => e.days.includes(to))) return '오늘은 모의 보는 날이라 칸이 달라 옮길 수 없습니다.';
    if (!subject.value) return '과목을 고르면 오늘 기록으로 옮길 수 있습니다.';
    const { count, kept } = planMove();
    return count || draft.timing ? '' : kept.length ? '오늘 기록에 같은 칸이 이미 차 있어 옮길 것이 없습니다.' : '';
  });
  const movable = computed(() => strayed.value && !stuckHere.value && !!fresh.value && (!!draft.timing || planMove().count > 0));
  function moveToToday() {
    stopTimer();
    const { to, before, after, left, kept, wrote: own } = planMove();
    saveDraft(to, { ...after, moved: { from: date, subject: subject.value, wrote: own, kept, source: copy(draft), left, before, after } });
    Object.assign(draft, copy(left));
  }
  /** 옮기기 취소 — 옮긴 값은 그날로 돌려놓고, 옮긴 뒤 두 날에 새로 적은 것은 남긴다. 돌아갈 날짜를 준다 */
  function undoMove(): string {
    const { from, source, left, before, after } = copy(draft).moved!;
    saveDraft(from, mergeDraft(left, readDraft(from), source));
    Object.assign(draft, mergeDraft(after, { ...copy(draft), moved: null }, before), { moved: before.moved });
    return from;
  }

  const line = computed(() => {
    const s = subject.value || '__';
    const day = `${date}(${weekdayName(date)})`;
    const sound = episode ? `음원 ${episode.ep} ${draft.audio || '들음/안 들음'}` : '음원 계획 없음';
    const stuck = `막힌 곳 ${clean(draft.stuck) || '____'}`;
    const total = `총 ${valueOf('eia-total') || '__'}분`;
    if (kind === 'mock') {
      const names = mockSubjects.value.length ? mockSubjects.value : ['__'];
      return [
        `${day} 모의`, clean(draft.did) || defaultDid.value || `${event!.label} : ____`, sound,
        `응시 ${valueOf('eia-m1') || '__'}분`, `점수 ${names.map((n, i) => `${n} ${valueOf(`eia-s${i + 1}`) || '__'}/100`).join('·')}`,
        stuck, '인출 해당 없음', total,
      ].join(' | ');
    }
    return [
      `${day} ${sheet?.pick.length ? `재작성(과목 ${s})` : s}`,
      `${mode.value}분판 ${clean(draft.did) || defaultDid.value || '____'}`,
      sound,
      `단답 ${valueOf('eia-m1') || '__'}분·논술 ${valueOf('eia-m2') || '__'}분`,
      `단답 ${valueOf('eia-s1') || '_'}/9·논술 ${valueOf('eia-s2') || '_'}/25`,
      stuck,
      `인출 ${draft.recall || (needRecall.value ? '○/×' : '해당 없음')}`,
      total,
    ].join(' | ');
  });

  /** 실행지가 없는 날 아직 고르지 않은 문항. 한 일을 직접 적었으면 묻지 않는다 */
  const unchosen = computed(() => (kind === 'mock' || clean(draft.did) ? [] : choices.value.filter(c => !c.text).map(c => c.key)));

  /** 문안에 아직 빈칸으로 남은 것 — id 는 누르면 옮겨 갈 자리 */
  const blanks = computed(() => [
    ...((kind === 'mock' ? mockSubjects.value.length === 2 : subject.value) ? [] : [{ id: 'eia-pick', label: '과목' }]),
    // 실행지가 없는 날은 무엇을 썼는지가 고른 문항에만 남는다
    ...(unchosen.value.length ? [{ id: 'eia-chosen', label: `고른 문항(${unchosen.value.join('·')})` }] : []),
    ...(clean(draft.did) || defaultDid.value ? [] : [{ id: 'eia-did', label: '한 일' }]),
    ...numbers.value.filter(f => !valueOf(f.id)).map(f => ({ id: f.id, label: f.label.replace(/ ?\(분\)| ?\/\d+/, '') + (f.store === 'mins' && kind !== 'mock' ? ' 시간' : '') })),
    ...(clean(draft.stuck) ? [] : [{ id: 'eia-stuck', label: '막힌 곳' }]),
    ...(episode && !draft.audio ? [{ id: 'eia-audio', label: '음원' }] : []),
    ...(needRecall.value && !draft.recall ? [{ id: 'eia-recall', label: '자료 없이 말하기(인출)' }] : []),
  ]);

  // ── 단계마다 남길 것 ──
  const SCORED = ['eia-s1', 'eia-s2', 'eia-stuck'];
  const WANTS: Record<string, string[]> = {
    talk: ['eia-recall'], review: ['eia-recall'], write: ['eia-chosen', 'eia-m1', 'eia-m2'],
    score: SCORED, fix: SCORED, 'mock-review': SCORED, explain: ['eia-stuck'],
  };
  /** 그 단계에서 아직 비어 있는 칸 이름. 재는 중인 시간은 끝낼 때 들어가므로 뺀다 */
  function gapsOf(step: string): string[] {
    if (step.startsWith('exam-')) return timeFields(step).filter(f => f.key !== draft.timing?.key && !draft.mins[f.key]).map(() => '쓴 시간');
    const running = numbers.value.find(f => f.store === 'mins' && f.key === draft.timing?.key)?.id;
    return blanks.value.filter(b => b.id !== running && WANTS[step]?.includes(b.id)).map(b => b.label);
  }
  /** 그 단계에서 잘못 적은 칸 이름 */
  function wrongOf(step: string): string[] {
    const marks = step === 'score' || step === 'fix'
      ? questions.value.filter(q => rubricOf(q.code)?.rows.some((r, i) => numberError(draft.marks[`${q.code}:${i}`], r.points, '점'))).map(q => `${codeName(q.code)} 채점표`) : [];
    const scores = numbers.value.filter(f => f.store === 'scores' && !questions.value.length && WANTS[step]?.includes(f.id) && errorOf(f)).map(f => f.label.replace(/ ?\/\d+/, ''));
    return [...timeFields(step).filter(f => errorOf(f)).map(f => f.label.replace('(분)', ' 시간')), ...marks, ...scores];
  }
  /** 끝낸 단계 머리에 남기는 한 줄 — 적은 값과 아직 빈칸 */
  function resultOf(step: string): string {
    const mine = numbers.value.filter(f => WANTS[step]?.includes(f.id) && valueOf(f.id));
    const own = minsOf(step.startsWith('exam-') ? mockKey(step.slice(5)) : STEP_KEY + step);
    const times = step === 'write' ? mine.filter(f => f.store === 'mins') : [];
    const took = own !== null ? `${own}분` : times.map(f => `${f.label.replace('(분)', '')} ${valueOf(f.id)}분`).join('·');
    const goal = own !== null || times.length === 2 ? steps.value.find(s => s.key === step)?.min : null;
    const gaps = gapsOf(step);
    return [
      // 이 줄에서는 목표보다 걸린 시간이 먼저다
      ...(took ? [`걸린 시간 ${took}${goal ? `(목표 ${goal}분)` : ''}`] : []),
      ...mine.filter(f => f.store !== 'mins').map(f => `${f.label.replace(/ 점수.*/, '')} ${valueOf(f.id)}/${f.max}`),
      ...(WANTS[step]?.includes('eia-recall') && draft.recall ? [`말하기 ${draft.recall}`] : []),
      ...(gaps.length ? [`빈칸 : ${gaps.join(', ')}`] : []),
    ].join(' · ');
  }

  watch(line, (v) => { draft.line = v; });

  /** 복사를 막지는 않지만 다시 볼 것 */
  const doubts = computed(() => {
    const spent = numbers.value.filter(f => f.store === 'mins').reduce((a, f) => a + Number(valueOf(f.id)), 0);
    const total = valueOf('eia-total');
    const long = [
      ...numbers.value.filter(f => f.store === 'mins').map(f => ({ id: f.id, key: f.key, name: f.label.replace('(분)', ''), go: '시간 고치기' })),
      ...steps.value.filter(s => s.key !== 'write').map(s => ({ id: `eia-step-${s.key}`, key: s.key.startsWith('exam-') ? mockKey(s.key.slice(5)) : STEP_KEY + s.key, name: s.name, go: '그 단계로 가기' })),
    ].filter(x => tooLong(x.key));
    return [
      ...(ahead.value ? [{ id: 'today', text: `아직 오지 않은 ${shortDay(date)}의 기록입니다.`, go: '오늘로 가기' }] : []),
      ...long.map(x => ({ id: x.id, text: `${x.name} ${minsOf(x.key)}분이 ${tooLong(x.key)}`, go: `${x.name} ${x.go}` })),
      ...(total && Number(total) < spent ? [{ id: 'eia-total', text: `총 학습 ${total}분이 쓴 시간 합 ${round1(spent)}분보다 짧습니다.`, go: '총 학습 고치기' }] : []),
      // 쓰기를 끝냄으로 표시하지 않으면 한 일에 '작성'이 들어가지 않는다
      ...(kind === 'study' && !clean(draft.did) && defaultDid.value && !wrote.value.length ? [{ id: 'eia-step-write', text: '쓰기를 끝내지 않아 한 일에 「작성」이 빠졌습니다.', go: '쓰기 단계로 가기' }] : []),
      ...(draft.timing ? [{ id: `eia-step-${timingStep.value}`, text: '아직 시간을 재고 있습니다.', go: '재는 단계로 가기' }] : []),
    ];
  });

  // ── 봇 점검 시각 ── 지난 뒤에 보내는 기록은 원장을 고쳐 달라는 말을 앞에 붙인다
  const late = computed(() => now.value >= Date.parse(`${date}T21:30:00+07:00`));
  /** 점검 전에 복사한 문안이 있는데 값이 달라졌으면 늦게 보내는 것이 아니라 고치는 것이다 */
  const revised = computed(() => late.value && !!draft.early && draft.early !== line.value);
  const message = computed(() => (late.value ? `원장 정정 요청 | ${line.value} | 사유 : ${revised.value ? '값 고침' : '늦게 보냄'}` : line.value));

  // ── 진행 ──
  // 빈칸이 있는 채 복사한 기록은 끝난 것으로 치지 않는다
  const isDone = (key: string) => (key === 'record' ? draft.copied === line.value && !blanks.value.length : draft.done.includes(key));
  /** 지금 분량에는 없는, 다른 분량에서 끝낸 단계 수 */
  const doneElsewhere = computed(() => (kind === 'study' ? draft.done.filter(k => !steps.value.some(s => s.key === k)).length : 0));
  const doneCount = computed(() => steps.value.filter(s => isDone(s.key)).length);
  const current = computed(() => steps.value.find(s => !isDone(s.key))?.key ?? '');

  return {
    data, date, plan, kind, event, sheet, week, phase, episode, isFriday, subjects, short, mapOf, codeName, readable, textOf,
    draft, saved, subject, subjectMap, mockFixed, mockSubjects, pick, mode, plannedMode: planned(date), steps, totalMin, doneMin,
    refs, refItems, itemText, choices, choose, switched, gapsOf, resultOf, questions, rubricOf, scoreOf, markSum, weekScores, firstPicks, recentScore, recalls, explains, stuckList, nextReview,
    defaultDid, needRecall, numbers, scoreFields, rawOf, errorOf, setNumber, goalOf, timeFields, timingStep, passed, aim, writeMin, over, forgot, tooLong, swapped, lastTimed, timerTarget, startTimer, resumeTimer, stopTimer, cancelTimer, restoreTime, setGoalTime, line, message, late, revised, ahead, strayed, stuckHere, movable, moveToToday, undoMove, blanks, doubts, wrongOf, isDone, doneCount, doneElsewhere, current,
  };
}
export type EiaDay = ReturnType<typeof useEiaDay>;
