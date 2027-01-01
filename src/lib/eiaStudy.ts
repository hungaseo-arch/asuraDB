import type { Session } from '@supabase/supabase-js';
import { supabase } from '@/lib/supabase';
import { errMsg } from '@/lib/utils';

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
  subject: string; period: number; time: string; center: string; first: string; path: string; rows: MapRow[];
}
export interface Episode {
  ep: string; name: string; summary: boolean; audio: string | null; date: string | null; items: number[];
}
export interface EiaStudy {
  builtAt: string;
  vault: string;
  paths: Record<'plan' | 'weeks' | 'sheet' | 'items' | 'cards' | 'extra' | 'exams', string>;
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

/** 자료를 받아 Blob 주소로 만든다. 문서 속 'eia:' 링크(빌더의 link())는 이 탭의 주소로 바꾼다. */
async function pageUrl(name: string, anchor?: string): Promise<string> {
  const app = `${location.origin}${import.meta.env.BASE_URL}#/eia-study?`;
  const html = (await readFile(`${name}.html`)).split('href="eia:').join(`href="${app}`);
  const url = URL.createObjectURL(new Blob([html], { type: 'text/html;charset=utf-8' }));
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
  return anchor ? `${url}#${anchor}` : url;
}

/** 문서 속 링크(?open=doc/cards&at=c5)로 들어온 탭을 그 자료로 바꾼다. 링크 형식이 아니면 false. */
export async function openFromLink(open: unknown, at: unknown): Promise<boolean> {
  if (typeof open !== 'string' || !/^(doc|sum)\/\w+$/.test(open)) return false;
  location.replace(await pageUrl(open, typeof at === 'string' && /^\w+$/.test(at) ? at : undefined));
  return true;
}

/** 비공개 파일을 새 탭에 연다. 주소로 바로 열 수 없어 내용을 받아 Blob 으로 띄우고, anchor 가 있으면 그 위치로 간다. */
async function openPage(name: string, title: string, anchor?: string): Promise<void> {
  // 팝업 차단을 피하려고 클릭 직후 빈 탭부터 연다
  const tab = window.open('', '_blank');
  if (!tab) return;
  tab.opener = null;
  tab.document.title = title;
  tab.document.body.textContent = '불러오는 중…';
  try {
    tab.location.replace(await pageUrl(name, anchor));
  } catch (e) {
    tab.document.body.textContent = errMsg(e);
  }
}

/** 요약서. no 를 주면 그 문항 위치로 연다. */
export const openSummary = (ep: string, no?: number) => openPage(`sum/${ep}`, `${ep} 요약서`, no ? `q${no}` : undefined);

/** 문서 — start(시작 기준) · answer(답안작성기준) · cards · extra · items · exams · plan · sheet · law* */
export const openDoc = (name: string, anchor?: string) => openPage(`doc/${name}`, '환평준비', anchor);

export const obsidianUrl = (vault: string, path: string) =>
  `obsidian://open?vault=${encodeURIComponent(vault)}&file=${encodeURIComponent(path.replace(/\.md$/, ''))}`;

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
