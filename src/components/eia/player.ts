import { shallowRef } from 'vue';

/** 듣고 있는 음원 한 편 — 어느 탭에서 눌러도 화면 아래의 재생 줄(EiaPlayer) 하나가 받는다 */
export const playing = shallowRef<{ ep: string } | null>(null);
export const play = (ep: string) => { playing.value = { ep }; };
