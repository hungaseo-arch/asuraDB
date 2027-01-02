// 환평준비 화면 세 탭이 같이 쓰는 모양
import { cn } from '@/lib/utils';

export const CARD = 'rounded-xl border border-border bg-card p-4 sm:p-5';
export const H2 = 'text-base font-bold text-foreground';
export const TH = 'py-1.5 pr-3 text-left text-xs font-medium text-muted-foreground';

/** 고르는 버튼 — 화면 전환 · 과목 · ○× */
export const chip = (on: boolean) => cn(
  'inline-flex min-h-9 items-center justify-center rounded-md border px-3 py-1.5 text-sm transition-colors pointer-coarse:min-h-11 pointer-coarse:min-w-11 disabled:cursor-not-allowed disabled:border-dashed disabled:bg-card disabled:text-muted-foreground',
  on ? 'border-primary bg-primary-soft font-semibold text-primary forced-colors:border-[Highlight] forced-colors:outline-2 forced-colors:outline-[Highlight]' : 'border-border bg-card text-foreground hover:bg-secondary',
);

/** 단축키 이름 — 맥은 기호, 그 밖은 글자 */
const mac = /Mac|iPhone|iPad/.test(navigator.platform);
const KEYS = mac ? { alt: '⌥', ctrl: '⌘' } : { alt: 'Alt', ctrl: 'Ctrl' };
export const keyName = (mod: 'alt' | 'ctrl', name: string) => `${KEYS[mod]} ${name}`;

/** 숫자 칸의 잘못 뒤에 붙는 말 — 쓰기 단계와 기록 단계가 같다 */
export const NOT_SENT = '. 고칠 때까지 문안에 넣지 않습니다.';
/** 문안은 | 로 칸을 나누므로 적은 글 안의 | 는 빼고 보낸다 */
export const PIPE = '「|」는 문안에서 빈칸으로 바뀝니다.';

/** 값을 넣거나 자리를 옮기는 작은 버튼 — 테두리가 있어 밑줄 있는 링크(EiaLink)와 구분된다 */
export const SMALL_BTN = 'inline-flex min-h-8 items-center gap-1.5 rounded-md border border-border bg-card px-2.5 py-1 text-left text-sm font-medium text-foreground transition-colors hover:bg-secondary pointer-coarse:min-h-11 pointer-coarse:min-w-11 [&_svg]:size-4 [&_svg]:shrink-0';

/** 중심 주제와 첫 문장 옆에 붙는 말 — 세 화면이 같다 */
export const OWN = '공부용으로 정한 것. 출제 예고가 아님';

/** 목록의 한 줄 전체가 버튼일 때와 창 닫기 */
export const TEXT_BTN = 'inline-flex min-h-8 items-center gap-1 rounded-md px-2 text-sm font-medium text-primary hover:bg-secondary pointer-coarse:min-h-11 pointer-coarse:min-w-11';

/** 글처럼 보이는 링크 — 새 탭으로 여는 EiaLink 와 이 화면 안에서 여는 버튼이 같다 */
export const LINK = 'inline-flex min-h-6 items-center gap-1 rounded-sm text-sm text-primary underline decoration-primary/70 underline-offset-4 hover:decoration-primary pointer-coarse:min-h-11 pointer-coarse:min-w-11';

/** 화면의 대표 실행 버튼(solid) — 올렸을 때 흐려지지 않고 짙어져 글자와 단축키가 잘 읽힌다 */
export const SOLID = 'hover:bg-primary-soft-foreground';

/** 채점표의 작은 점수 칸 — 글자가 옆에 있어 .form-field 를 쓰지 않는다 */
export const MARK = 'h-9 w-14 rounded-md border border-transparent bg-secondary px-2 text-right text-sm text-secondary-foreground hover:bg-background focus:bg-card focus:outline-2 focus:outline-ring aria-invalid:border-destructive pointer-coarse:h-11 pointer-coarse:text-base';

/** 가운뎃점을 앞 낱말에 붙여 줄 첫머리에 오지 않게 한다 */
export const tie = (s: string) => s.replace(/ · /g, '\u00a0· ').replace(/(\S)·/g, '$1\u2060·');

/** 화면 위쪽의 알림 띠 */
export const NOTICE = 'flex flex-wrap items-center justify-between gap-3 rounded-xl border border-warning-border bg-warning-soft px-4 py-3 text-sm text-foreground sm:px-5';

/** 번호와 이름이 줄 끝에서 갈라지지 않게 — '3. 현황조사' */
export const flow = (s: string) => tie(s).replace(/(\d+\.) +/g, '$1\u00a0');
