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
  /** 음원 구간(문항 번호와 시작 초). 음원이 없으면 null */
  chapters: { no: number; at: number }[] | null;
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
  reviews: { due: string; step: number; from: string; subject: string; codes: string[] }[];
  reviewSteps: number[];
  maps: SubjectMap[];
  items: { no: number; title: string; ep: number }[];
  cards: { no: number; title: string }[];
  extra: { no: number; title: string }[];
  laws: Record<string, string>;
  /** 시작 기준 노트 — 시작 전에 볼 것과 날짜별 볼 자료 */
  start: {
    prep: ({ what: string; todo: string; min: string } & Refs)[];
    days: ({ date: string; subject: string } & Refs)[];
  };
  episodes: Episode[];
  /** 주간점검을 마친 일요일, 최근 것부터 */
  checks: string[];
}

const DEV_BASE = `${import.meta.env.BASE_URL}__eia`;
const BUCKET = 'eia-study';

/** 자료 파일 하나를 읽는다 — 개발 서버는 로컬 사본, 배포본은 비공개 버킷(읽기 권한은 RLS 가 판정). */
async function readFile(name: string): Promise<string> {
  if (import.meta.env.DEV) {
    const res = await fetch(`${DEV_BASE}/${name}`);
    if (res.status === 404) throw new Error('자료 사본이 없습니다. scripts/build_eia_study.py 를 먼저 실행해 주세요.');
    if (!res.ok) throw new Error(`자료 사본을 읽지 못했습니다. (${res.status})`);
    return res.text();
  }
  const { data, error } = await supabase.storage.from(BUCKET).download(name);
  if (error || !data) throw new Error('자료를 읽지 못했습니다. 로그아웃한 뒤 다시 로그인해 주세요.');
  return data.text();
}

export async function loadEiaStudy(): Promise<EiaStudy> {
  return JSON.parse(await readFile('study.json')) as EiaStudy;
}

/** 음원·PDF 처럼 브라우저가 바로 여는 파일의 주소. 배포본은 6시간 동안만 쓸 수 있는 서명 주소다. */
export async function fileUrl(name: string): Promise<string> {
  if (import.meta.env.DEV) return `${DEV_BASE}/${name}`;
  const { data, error } = await supabase.storage.from(BUCKET).createSignedUrl(name, 6 * 3600);
  if (error || !data) throw new Error('파일을 열지 못했습니다. 로그아웃한 뒤 다시 로그인해 주세요.');
  return data.signedUrl;
}

// ── 문서 ── 새 탭의 주소가 곧 문서 주소라 새로고침·뒤로 가기·주소 공유가 된다(화면은 views/EiaDoc.vue).
const DOC = /^(doc|sum)\/\w+$/;
export const docUrl = (name: string, anchor?: string) => `#/eia-doc?open=${name}${anchor ? `&at=${anchor}` : ''}`;

/** 문서 — 이름은 scripts/build_eia_study.py 가 doc/ 에 만드는 파일 이름 */
export const docHref = (name: string, anchor?: string) => docUrl(`doc/${name}`, anchor);

/** 요약서. no 를 주면 그 문항 위치로 연다. */
export const summaryHref = (ep: string, no?: number) => docUrl(`sum/${ep}`, no ? `q${no}` : undefined);

export const isPdf = (name: unknown): boolean => typeof name === 'string' && /^pdf\/\w+$/.test(name);

/** 문서 HTML. 문서 속 'eia:' 링크(빌더의 link())는 이 앱의 주소로 바꾼다. */
export async function loadDoc(name: unknown): Promise<string> {
  if (typeof name !== 'string' || !DOC.test(name)) throw new Error('없는 문서 주소입니다. 환평준비 화면에서 다시 열어 주세요.');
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
