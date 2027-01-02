import type { Session } from '@supabase/supabase-js';
import { supabase } from '@/lib/supabase';

/**
 * '환평준비' 탭의 접근 판정과 자료 읽기.
 *
 * 저장소와 배포본이 공개라서 학습 자료·일정·계정 식별값을 코드에 두지 않는다.
 *   - 접근: 계정의 app_metadata.eia_study === true (user_metadata 는 본인이 바꿀 수 있어 쓰지 않는다).
 *     개발 서버에서는 super_admin 도 허용한다.
 *   - 자료: 개발 서버는 vite.config.ts 의 eiaStudyDev, 배포본은 비공개 버킷 `eia-study`
 *     (supabase/migrations/storage_eia_study_private.sql). 올리는 것은 scripts/build_eia_study.py --upload.
 */
export function canUseEiaStudy(session: Session | null): boolean {
  const meta = session?.user.app_metadata as Record<string, unknown> | undefined;
  return meta?.eia_study === true || (import.meta.env.DEV && meta?.role === 'super_admin');
}

export interface Question { code: string; min: number; points: number; tag: string; text: string }
export interface Rubric { code: string; basis: string | null; rows: { points: number; what: string }[] }
/** 채점할 때 볼 것 — 답안작성기준의 「채점 체크」. mock = 모의에서 그 형식의 배점 */
export interface Scoring { name: string; mock: string; checks: string[] }
export interface Check { when: string; code: string; first: string; heads: string; basis: string }
export interface SheetDay {
  no: number; date: string; subject: string;
  steps: { name: string; min: number }[];
  warm: string; talk: string; quote: string | null; pick: string[];
  questions: Question[]; rubrics: Rubric[]; refs: string[][] | null; checks: Check[]; line: string;
}
/** 볼 자료 — 100선 문항 · 핵심카드 · 보강 분야 번호와 법령 요약 기호 */
export interface Refs { items: number[]; cards: number[]; extra: number[]; laws: string[] }
export interface MapRow extends Refs {
  scope: string; topic: string; see: string; gap: string; blank: boolean;
}
export interface SubjectMap {
  subject: string; period: number; time: string; center: string; first: string; rows: MapRow[];
  /** 지도 그림 — 가운데 주제와 앞뒤 갈래. title 이 있으면 차례가 있는 단계 */
  figure: { before: Branch; center: string[]; after: Branch };
}
interface Branch { title: string | null; nodes: string[][] }
export interface Episode {
  ep: string; name: string; summary: boolean; script: boolean; date: string | null; items: number[];
  /** 음원의 구글 드라이브 주소(본인 계정으로만 열린다). 음원이 없으면 null */
  audio: string | null;
}
export interface EiaStudy {
  builtAt: string;
  plan: {
    exam: { round: string; date: string; rows: { item: string; when: string }[]; notes: string[]; url: string | null };
    span: { from: string; to: string; days: number; hours: number };
    phases: { no: number; name: string; from: string; to: string; hours: number; body: string[] }[];
    events: { days: string[]; phase: number; label: string; goal: string | null }[];
    laws: { date: string; week: boolean; what: string }[];
    audio: { date: string; ep: string }[];
    daily: { name: string; min: number }[];
    weekdays: string[];
  };
  weeks: { no: number; from: string; to: string; phase: number; plan: string; done: boolean; rate: string }[];
  sheet: SheetDay[];
  /** 채점표가 없는 날에 볼 것 */
  scoring: Scoring[];
  reviews: { due: string; step: number; from: string; subject: string; codes: string[] }[];
  reviewSteps: number[];
  maps: SubjectMap[];
  items: { no: number; title: string; ep: number }[];
  cards: { no: number; title: string }[];
  extra: { no: number; title: string }[];
  /** 200주제 카드 — 주제마다 한 장씩 늘어난다. no 는 '006', 'N01'. 예전 자료 묶음에는 없다 */
  topics?: { no: string; title: string; subject: string }[];
  /** 200주제 원장 문서가 있는지 */
  topicBook?: boolean;
  laws: Record<string, string>;
  /** 법·시행령·시행규칙의 조문. doc 은 문서 이름, at 은 문서 안 위치 */
  articles: { doc: string; no: string; title: string; at: string }[];
  /** 시작 기준 노트 — 시작 전에 볼 것과 날짜별 볼 자료 */
  start: {
    prep: ({ what: string; todo: string; min: string } & Refs)[];
    days: ({ date: string; subject: string } & Refs)[];
  };
  episodes: Episode[];
  /** 주간점검을 마친 일요일, 최근 것부터 */
  checks: string[];
}

/** 화면이 그리는 데 꼭 필요한 항목. 하나라도 없으면 자료 파일이 잘못된 것으로 본다 */
const LISTS = ['weeks', 'sheet', 'scoring', 'reviews', 'reviewSteps', 'maps', 'items', 'cards', 'extra', 'articles', 'episodes', 'checks'] as const;
const complete = (d: Partial<EiaStudy> | null) => !!d && !!d.builtAt && !!d.plan?.exam && !!d.plan.span && Array.isArray(d.plan.phases) && Array.isArray(d.plan.events)
  && Array.isArray(d.plan.daily) && !!d.start?.days && !!d.start.prep && !!d.laws && LISTS.every(k => Array.isArray(d[k])) && d.maps!.length > 0;

/** 과목은 어디서나 짧은 이름으로 쓴다. 정식 이름은 과목 지도와 오늘의 정보에 한 번씩 나온다 */
const SHORT: Record<string, string> = { 환경정책: '정책', 국토환경계획: '국토', 환경영향평가실무: '실무', 환경영향평가제도: '제도' };
export const shortSubject = (s: string) => SHORT[s] ?? s;

const DEV_BASE = `${import.meta.env.BASE_URL}__eia`;
const BUCKET = 'eia-study';

/** 자료를 열지 못한 까닭. 화면은 kind 로 다음에 할 일을 고른다 */
export class EiaFileError extends Error {
  constructor(readonly kind: 'missing' | 'network' | 'server' | 'auth' | 'broken') {
    super({
      missing: '없는 문서입니다. 자료 탭에서 다시 골라 주세요.',
      network: navigator.onLine
        ? '자료를 받는 중에 연결이 끊겼습니다. 「다시 시도」를 눌러 주세요.'
        : '인터넷이 끊겨 있습니다. 다시 연결되면 저절로 불러옵니다.',
      server: '자료 서버가 잠시 답하지 않습니다. 인터넷 연결은 괜찮으니 1~2분 뒤 다시 시도해 주세요.',
      broken: '자료 파일이 잘못되었습니다. 다시 시도해도 같으면 자료를 새로 올려야 합니다. 적어 둔 기록은 그대로 있습니다.',
      auth: '로그인 시간이 지났을 수 있습니다. 로그아웃한 뒤 다시 로그인해 주세요.',
    }[kind]);
  }
}

/** 저장소 오류를 가른다. 응답이 없으면(status 없음) 통신, 500 이상은 서버, 파일이 없으면 404, 나머지는 로그인 문제로 본다 */
function storageError(e: unknown): EiaFileError {
  const { status, statusCode } = (e ?? {}) as { status?: number; statusCode?: string };
  if (status === undefined) return new EiaFileError('network');
  if (status >= 500) return new EiaFileError('server');
  return new EiaFileError(status === 404 || statusCode === '404' ? 'missing' : 'auth');
}

/** 자료 파일 하나를 읽는다 — 개발 서버는 로컬 사본, 배포본은 비공개 버킷(읽기 권한은 RLS 가 판정). */
async function readFile(name: string, seconds = 20): Promise<string> {
  const stop = new AbortController();
  // 제한 시간이 지나면 받던 것과 남은 재시도를 함께 멈춘다. 화면에는 inTime 의 통신 오류만 간다
  return inTime(steady(() => download(name, stop.signal), stop.signal), seconds).finally(() => stop.abort());
}

/** 잠깐 끊긴 것은 알리지 않고 1초, 3초 뒤 다시 받는다. 인터넷이 끊겼으면 바로 알린다 */
async function steady<T>(work: () => Promise<T>, signal: AbortSignal): Promise<T> {
  for (const wait of [1000, 3000]) {
    try { return await work(); } catch (e) {
      const passing = e instanceof EiaFileError && (e.kind === 'network' || e.kind === 'server');
      if (!passing || !navigator.onLine) throw e;
      await new Promise(done => setTimeout(done, wait));
      if (signal.aborted) throw e;
    }
  }
  return work();
}

/** 연결은 됐는데 답이 오지 않는 망에서 끝없이 기다리지 않도록 통신 오류로 넘긴다 */
function inTime<T>(work: Promise<T>, seconds: number): Promise<T> {
  let timer = 0;
  const late = new Promise<never>((_, reject) => { timer = window.setTimeout(() => reject(new EiaFileError('network')), seconds * 1000); });
  return Promise.race([work, late]).finally(() => window.clearTimeout(timer));
}

async function download(name: string, signal: AbortSignal): Promise<string> {
  try {
    if (import.meta.env.DEV) {
      const res = await fetch(`${DEV_BASE}/${name}`, { signal });
      if (res.status >= 500) throw new EiaFileError('server');
      if (!res.ok) throw new EiaFileError('missing');
      return await res.text();
    }
    const { data, error } = await supabase.storage.from(BUCKET).download(name, {}, { signal });
    if (error || !data) throw storageError(error);
    return await data.text();
  } catch (e) {
    // 본문을 받다가 끊기면 TypeError 가 그대로 온다. 이것도 통신 오류다
    throw e instanceof EiaFileError ? e : new EiaFileError('network');
  }
}

export async function loadEiaStudy(): Promise<EiaStudy> {
  const text = await readFile('study.json').catch((e) => {
    if (!(e instanceof EiaFileError) || e.kind !== 'missing') throw e;
    // 이 파일은 늘 있다. 안 보이면 개발 서버는 사본을 안 만든 것이고, 배포본은 읽을 권한이 없는 것이다
    throw import.meta.env.DEV ? new Error('자료 사본이 없습니다. scripts/build_eia_study.py 를 먼저 실행해 주세요.') : new EiaFileError('auth');
  });
  let data: EiaStudy | null = null;
  try { data = JSON.parse(text) as EiaStudy; } catch { /* 아래에서 함께 알린다 */ }
  if (!data || !complete(data)) throw new EiaFileError('broken');
  return data;
}

/** 본문 찾기 자료의 한 토막 — open·at 은 docUrl() 에 그대로 넣는다 */
export interface FindRow { open: string; at: string; head: string; text: string }
let findRows: Promise<FindRow[]> | null = null;
/** 문서 본문. 찾기를 쓸 때 한 번만 읽고, 못 읽으면 다음에 다시 읽는다. */
export function loadFind(): Promise<FindRow[]> {
  findRows ??= readFile('find.json', 60).then(t => JSON.parse(t) as FindRow[]).catch((e) => { findRows = null; throw e; });
  return findRows;
}

// ── 문서 ── 새 탭의 주소가 곧 문서 주소라 새로고침·뒤로 가기·주소 공유가 된다(화면은 views/EiaDoc.vue).
const DOC = /^(doc|sum)\/\w+$/;
export const docUrl = (name: string, anchor?: string) => `#/eia-doc?open=${name}${anchor ? `&at=${anchor}` : ''}`;

/** 문서 — 이름은 scripts/build_eia_study.py 가 doc/ 에 만드는 파일 이름 */
export const docHref = (name: string, anchor?: string) => docUrl(`doc/${name}`, anchor);

/** 요약서. no 를 주면 그 문항 위치로 연다. */
export const summaryHref = (ep: string, no?: number) => docUrl(`sum/${ep}`, no ? `q${no}` : undefined);

/** 문서 HTML. 문서 속 'eia:' 링크(빌더의 link())는 이 앱의 주소로 바꾼다. */
export async function loadDoc(name: unknown): Promise<string> {
  if (typeof name !== 'string' || !DOC.test(name)) throw new EiaFileError('missing');
  const app = `${location.origin}${import.meta.env.BASE_URL}#`;
  return (await readFile(`${name}.html`))
    .split('href="eia:open=').join(`href="${app}/eia-doc?open=`)
    .split('href="eia:').join(`href="${app}/eia-study?`);
}

// ── 날짜('YYYY-MM-DD' 문자열) 계산 — 하루 경계는 이미 WIB 로 정해진 값이라 UTC 자정으로만 센다 ──
const toMs = (d: string) => Date.parse(`${d}T00:00:00Z`);

export const daysBetween = (from: string, to: string) => Math.round((toMs(to) - toMs(from)) / 86400000);

export function addDays(d: string, n: number): string {
  const t = new Date(toMs(d) + n * 86400000);
  const p = (v: number) => String(v).padStart(2, '0');
  return `${t.getUTCFullYear()}-${p(t.getUTCMonth() + 1)}-${p(t.getUTCDate())}`;
}

/** 0=월 … 6=일 */
export const weekdayIndex = (d: string) => (new Date(toMs(d)).getUTCDay() + 6) % 7;
export const weekdayName = (d: string) => '월화수목금토일'[weekdayIndex(d)];

/** '1/4(월)' */
export const shortDay = (d: string) => `${Number(d.slice(5, 7))}/${Number(d.slice(8))}(${weekdayName(d)})`;

/** 다음 평일 */
export function nextWeekday(d: string): string {
  let n = addDays(d, 1);
  while (weekdayIndex(n) > 4) n = addDays(n, 1);
  return n;
}

/** 문서 탭이 환평준비 화면이 아직 열려 있는지 묻는 통로 */
export const APP_CHANNEL = 'eia-app';
