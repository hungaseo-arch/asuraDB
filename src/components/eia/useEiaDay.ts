// 하루 화면의 계산 — 날짜 종류, 단계, 채점 합계, 한 줄 문안.
// 화면은 날짜와 자료 사본이 바뀔 때마다 새로 만들어지므로(EiaStudy.vue 의 :key) 초안에 딸린 값만 반응형이다.
import { computed, reactive, ref, watch } from 'vue';
import {
  addDays, weekdayIndex, weekdayName, type Check, type EiaStudy, type Question, type Refs,
} from '@/lib/eiaStudy';
import { numberError, readDraft, saveDraft, type Draft } from '@/lib/eiaDraft';

export interface Step { key: string; name: string; min: number | null; hint: string }
/** 말로 꺼내 볼 문제 하나 */
export interface Recall { code: string; name: string; text: string; from: string; step: number; check?: Check }

/** 모의 하루 = 두 과목 200분 + 가운데 휴식 20분 + 당일 복기 20분 */
const MOCK = { exam: 100, rest: 20, review: 20 };
const MOCK_KEY = '모의';

/** 240분판 단계 — 이름과 시간은 학습계획(plan.daily)에서, 하는 방법만 여기서 */
const DAILY: Record<string, [key: string, hint: string]> = {
  '정독': ['read', '볼 자료 읽기. 모자라면 카드 먼저'],
  '백지 복기': ['blank', '자료를 덮고 빈 종이에 목차와 근거 쓰기'],
  '쓰기': ['write', '자료 없이 단답 1·논술 1 쓰기'],
  '첨삭·오답': ['fix', '기준과 대조해 고치고 틀린 근거 적기'],
  '누적 복기': ['review', '복습일이 된 문제를 다시 말하기'],
};
const RECORD: Step = { key: 'record', name: '기록', min: null, hint: '문안을 복사해 환평 봇에 붙여넣기' };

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
  const saved = ref(true);
  watch(draft, () => { saved.value = saveDraft(date, draft); }, { deep: true });

  // ── 과목: 월~목은 고정, 금요일은 직접 고른다 ──
  const subject = computed(() => (kind !== 'study' ? '' : isFriday ? draft.picked[0] ?? '' : subjects[weekday]));
  const subjectMap = computed(() => (subject.value ? mapOf(subject.value) : undefined));

  /** 모의 과목 — 이틀에 나누는 모의는 실제 교시 순서로 첫날 1·2교시, 이튿날 3·4교시. 그 밖에는 두 과목을 고른다 */
  const mockFixed = kind === 'mock' && event!.days.length === 2
    ? data.maps.filter(m => Math.ceil(m.period / 2) === event!.days.indexOf(date) + 1).map(m => short(m.subject)) : null;
  const mockSubjects = computed(() => mockFixed
    ?? data.maps.map(m => short(m.subject)).filter(s => draft.picked.includes(s)));

  function pick(s: string) {
    if (kind !== 'mock') draft.picked = [s];
    else draft.picked = draft.picked.includes(s) ? draft.picked.filter(x => x !== s) : [...draft.picked, s].slice(-2);
  }

  // ── 단계 ──
  const mode = computed<60 | 240>({
    get: () => draft.mode ?? (data.sheet.some(s => s.date >= date) ? 60 : 240),
    set: (m) => { draft.mode = m; },
  });
  const sheetSteps = (sheet ?? data.sheet[0]).steps;
  const sheetMin = (...names: string[]) => sheetSteps.filter(s => names.includes(s.name)).reduce((a, s) => a + s.min, 0);

  const steps = computed<Step[]>(() => {
    if (kind === 'mock') {
      return [
        { key: 'prep', name: '준비', min: null, hint: '자료를 치우고 답안지와 시계 준비' },
        // 과목을 고르기 전에도 하루 길이와 순서는 그대로 보인다
        ...['첫째 과목', '둘째 과목'].map((blank, i) => ({
          key: `exam-${mockSubjects.value[i] ?? i + 1}`, name: `${mockSubjects.value[i] ?? blank} 쓰기`, min: MOCK.exam, hint: '단답 3문제 25점, 논술 3문제 75점',
        })),
        { key: 'mock-review', name: '채점·복기', min: MOCK.review, hint: '기준으로 채점하고 막힌 곳만 적기' },
        RECORD,
      ];
    }
    if (mode.value === 240) {
      return [...plan.daily.map(d => ({ key: DAILY[d.name]?.[0] ?? d.name, name: d.name, min: d.min, hint: DAILY[d.name]?.[1] ?? '' })), RECORD];
    }
    return [
      { key: 'warm', name: '예열', min: sheetMin('예열'), hint: isFriday ? '이번 주 점수를 보고 과목 고르기' : '문제를 읽고 떠올리기만 하기' },
      { key: 'talk', name: '말하기', min: sheetMin('말하기'), hint: '자료를 덮고 소리 내어 설명하기' },
      { key: 'write', name: '쓰기', min: sheetMin('단답', '논술'), hint: `자료 없이 쓰기 : 단답 ${sheetMin('단답')}분, 논술 ${sheetMin('논술')}분` },
      { key: 'score', name: '채점', min: sheetMin('채점'), hint: '채점표로 점수 매기기' },
      { key: 'explain', name: '설명', min: sheetMin('설명'), hint: '막힌 곳만 자료에서 찾아 말로 설명하기' },
      RECORD,
    ];
  });
  const totalMin = computed(() => (kind === 'mock'
    ? 2 * MOCK.exam + MOCK.rest + MOCK.review
    : mode.value === 240 ? plan.daily.reduce((a, d) => a + d.min, 0) : sheetSteps.reduce((a, s) => a + s.min, 0)));
  const restMin = computed(() => (kind === 'mock' ? MOCK.rest : mode.value === 60 ? sheetMin('휴식') : 0));
  /** 끝냄으로 표시한 단계의 시간 합계 */
  const doneMin = computed(() => steps.value.filter(s => draft.done.includes(s.key)).reduce((a, s) => a + (s.min ?? 0), 0));

  // ── 볼 자료: 금요일은 그 주에 본 자료 가운데 고른 과목 것을 다시 본다 ──
  const refs = computed<Partial<Refs> | undefined>(() => {
    const row = startDays.find(d => d.date === date);
    if (!isFriday) return row;
    const same = startDays.find(d => d.date >= addDays(date, -4) && d.date < date && d.subject === subject.value);
    if (!same || !row) return same ?? row;
    return { ...same, items: [...row.items, ...same.items] };
  });
  const refItems = computed(() => (refs.value?.items ?? []).map(n => data.items.find(i => i.no === n)).filter(i => !!i));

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
      ? String(marks.reduce((a, [m]) => a + Number(m), 0)) : '';
  }
  const codes = computed(() => (['단', '논'] as const).map(k => `${subject.value[0] ?? '_'}-${k}`));
  /** 직접 적은 점수가 먼저, 없으면 채점표 합계 */
  const scoreOf = (d: Draft, code: string) => d.scores[code] ?? markSum(d, code);

  /** 금요일: 이번 주 월~목에 이 기기에 적은 점수 */
  const weekScores = isFriday && kind === 'study' ? subjects.map((s, i) => {
    const d = readDraft(addDays(date, i - 4));
    const [a, b] = ['단', '논'].map(k => scoreOf(d, `${s[0]}-${k}`));
    return { subject: s, sum: a && b ? Number(a) + Number(b) : null };
  }) : [];

  // ── 말로 꺼낼 문제: 복습일이 된 것 + 어제 쓴 것 ──
  const allChecks = data.sheet.flatMap(s => s.checks);
  const recalls: Recall[] = [
    ...data.reviews.filter(r => r.due === date).flatMap(r => r.codes.map(code => ({ code, from: r.from, step: r.step }))),
    ...(sheet?.checks ?? []).filter(c => c.when === '어제').map(c => ({ code: c.code, from: addDays(date, -1), step: 1 })),
  ].filter((r, i, all) => all.findIndex(x => x.code === r.code) === i).map(r => ({
    ...r, name: codeName(r.code), text: textOf(r.code), check: allChecks.find(c => c.code === r.code),
  }));
  const explains = (sheet?.checks ?? []).filter(c => c.when !== '어제');
  const nextReview = data.reviews.find(r => r.due > date);

  // ── 한 줄 문안 ──
  const defaultDid = computed(() => {
    if (sheet) {
      const did = sheet.line.split(' | ')[1].replace(/^60분판 /, '');
      return subject.value ? did.replace(/__(?=-)/g, subject.value[0]) : did;
    }
    return steps.value.filter(s => s.key !== 'record' && draft.done.includes(s.key)).map(s => s.name).join('·');
  });

  interface NumField { id: string; label: string; store: 'mins' | 'scores' | 'total'; key: string; max: number; unit: string; sum: string }
  const numbers = computed<NumField[]>(() => {
    const total: NumField = { id: 'eia-total', label: '오늘 총 학습(분)', store: 'total', key: '', max: 960, unit: '분', sum: '' };
    if (kind === 'mock') {
      return [
        { id: 'eia-m1', label: '응시 시간(분)', store: 'mins', key: MOCK_KEY, max: 400, unit: '분', sum: '' },
        ...mockSubjects.value.map((s, i): NumField => ({ id: `eia-s${i + 1}`, label: `${s} 점수 /100`, store: 'scores', key: `${MOCK_KEY}-${s}`, max: 100, unit: '점', sum: '' })),
        total,
      ];
    }
    const [a, b] = codes.value;
    return [
      { id: 'eia-m1', label: '단답(분)', store: 'mins', key: a, max: 240, unit: '분', sum: '' },
      { id: 'eia-m2', label: '논술(분)', store: 'mins', key: b, max: 240, unit: '분', sum: '' },
      { id: 'eia-s1', label: '단답 점수 /9', store: 'scores', key: a, max: 9, unit: '점', sum: markSum(draft, a) },
      { id: 'eia-s2', label: '논술 점수 /25', store: 'scores', key: b, max: 25, unit: '점', sum: markSum(draft, b) },
      total,
    ];
  });
  const rawOf = (f: NumField) => (f.store === 'total' ? draft.total : draft[f.store][f.key] ?? f.sum);
  const errorOf = (f: NumField) => numberError(rawOf(f), f.max, f.unit);
  /** 문안에 들어갈 값 — 잘못된 값은 넣지 않는다 */
  const valueOf = (id: string) => {
    const f = numbers.value.find(x => x.id === id);
    return f && !errorOf(f) ? rawOf(f).trim() : '';
  };
  function setNumber(f: NumField, v: string) {
    if (f.store === 'total') draft.total = v; else draft[f.store][f.key] = v;
  }

  const clean = (v: string) => v.replace(/[\s|]+/g, ' ').trim();
  const line = computed(() => {
    const s = subject.value || '__';
    const day = `${date}(${weekdayName(date)})`;
    const sound = episode ? `음원 ${episode.ep} ${draft.audio || '들음/안 들음'}` : '음원 계획 없음';
    const stuck = `막힌 곳 ${clean(draft.stuck) || '____'}`;
    const total = `총 ${valueOf('eia-total') || '__'}분`;
    if (kind === 'mock') {
      const names = mockSubjects.value.length ? mockSubjects.value : ['__'];
      return [
        `${day} 모의`, clean(draft.did) || `${event!.label} : ${names.join('·')}`, sound,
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
      `인출 ${draft.recall || '○/×'}`,
      total,
    ].join(' | ');
  });

  /** 문안에 아직 빈칸으로 남은 것 — id 는 누르면 옮겨 갈 자리 */
  const blanks = computed(() => [
    ...((kind === 'mock' ? mockSubjects.value.length === 2 : subject.value) ? [] : [{ id: 'eia-pick', label: '과목' }]),
    ...(kind === 'mock' || clean(draft.did) || defaultDid.value ? [] : [{ id: 'eia-did', label: '한 일' }]),
    ...numbers.value.filter(f => !valueOf(f.id)).map(f => ({ id: f.id, label: f.label.replace(/ ?\(분\)| ?\/\d+/, '') + (f.store === 'mins' && kind !== 'mock' ? ' 시간' : '') })),
    ...(clean(draft.stuck) ? [] : [{ id: 'eia-stuck', label: '막힌 곳' }]),
    ...(episode && !draft.audio ? [{ id: 'eia-audio', label: '음원' }] : []),
    ...(kind !== 'mock' && !draft.recall ? [{ id: 'eia-recall', label: '인출' }] : []),
  ]);

  // ── 진행 ──
  const isDone = (key: string) => (key === 'record' ? draft.copied === line.value : draft.done.includes(key));
  const doneCount = computed(() => steps.value.filter(s => isDone(s.key)).length);
  const current = computed(() => steps.value.find(s => !isDone(s.key))?.key ?? '');

  return {
    data, date, plan, kind, event, sheet, week, phase, episode, isFriday, subjects, short, mapOf, codeName, readable, textOf,
    draft, saved, subject, subjectMap, mockFixed, mockSubjects, pick, mode, steps, totalMin, restMin, doneMin,
    refs, refItems, questions, rubricOf, scoreOf, markSum, weekScores, recalls, explains, nextReview,
    defaultDid, numbers, rawOf, errorOf, setNumber, line, blanks, isDone, doneCount, current,
  };
}
export type EiaDay = ReturnType<typeof useEiaDay>;
