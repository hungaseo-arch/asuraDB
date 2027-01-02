// 화면에 나오는 말의 뜻 — 도움말 창과 펼친 단계 안에서 같이 쓴다
/** see = 이름 그대로가 아닐 때 화면에서 알아볼 글자 */
export interface Word { term: string; what: string; see?: RegExp }
export const WORDS: Word[] = [
  { term: '예열', what: '쓰기 전에 문제나 중심 주제를 읽고 떠올리기만 하기' },
  { term: '중심 주제', what: '과목 지도 한가운데에 놓은 주제. 공부용으로 정한 것이라 출제 예고가 아님' },
  { term: '인출', what: '자료를 덮고 기억에서 꺼내 말하기. 말했으면 ○, 못 했으면 ×' },
  { term: '백지 복기', what: '빈 종이에 첫 문장, 대제목, 근거를 떠올려 쓰기' },
  { term: '누적 복기', what: '1일·3일·7일처럼 날을 벌려 앞서 쓴 답안을 다시 떠올리기' },
  { term: '첨삭', what: '쓴 답안을 채점표와 견주어 빠진 것을 고치기' },
  { term: '막힌 곳', what: '떠오르지 않았거나 틀린 것 한 가지. 누적 복기와 금요일 과목 고르기에서 다시 보임' },
  { term: '100선', what: '자주 나오는 주제 100문항. 요약서에 문항마다 답안 뼈대가 있음' },
  { term: 'ep01~ep10', what: '음원·대본·요약서의 편 번호. 100선을 열 편으로 나눔', see: /ep\d\d/ },
  { term: '핵심카드', what: '답안 뼈대를 한 장에 모은 카드 20장' },
  { term: '보강 분야', what: '100선에 없어 따로 정리한 주제 5개' },
  { term: '실행지', what: '날짜별 문제와 채점표를 모은 인쇄용 문서' },
  { term: '기출 출제지도', what: '지난 시험 문제를 과목과 주제로 나눈 표' },
  { term: '60분판·240분판', what: '하루 분량 두 가지. 60분판은 시작하는 첫 주용, 240분판은 그다음 주부터의 본 계획. 하루에 하나만 함', see: /60분판|240분판/ },
  { term: '환평 봇', what: '복사한 문안을 받아 학습 기록으로 남기는 대화 봇' },
  { term: '원장 정정 요청', what: '21:30(WIB)이 지나 보내는 문안 앞에 붙는 말. 환평 봇이 그날 기록을 고쳐 적음' },
  { term: '일일 진도원장', what: '환평 봇이 날마다 학습 기록을 적는 표. 여기서는 읽기만 함' },
];

/** 그 자리에 지금 나온 말만 고른다. 다음 단계 이름이 적힌 끝냄 버튼과 이 낱말 뜻은 보지 않는다 */
export function wordsIn(at: Element | null | undefined): Word[] {
  if (!at) return [];
  const copy = at.cloneNode(true) as Element;
  copy.querySelectorAll('[data-main], [data-words]').forEach(e => e.remove());
  const text = copy.textContent ?? '';
  return WORDS.filter(w => (w.see ? w.see.test(text) : text.includes(w.term)));
}
