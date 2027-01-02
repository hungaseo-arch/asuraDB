// 고정한 자료 — 자료 탭에서 고르고 오늘 탭의 정보에도 보인다. 이 브라우저에만 남는다
import { ref } from 'vue';
import { readPins, savePins, type Pin } from '@/lib/eiaDraft';

export const pins = ref<Pin[]>(readPins());
export const isPinned = (href: string) => pins.value.some(p => p.href === href);
export function togglePin(pin: Pin) {
  const now = readPins(); // 다른 탭에서 고정한 것도 남긴다
  pins.value = now.some(p => p.href === pin.href) ? now.filter(p => p.href !== pin.href) : [...now, { href: pin.href, text: pin.text }];
  savePins(pins.value);
}
