// 쓰기 시간 재기를 돕는 것 — 재는 동안 화면을 켜 두고, 켜 놓았으면 목표 시간에 소리와 진동으로 알린다.
import { onUnmounted, ref, watch } from 'vue';

const KEY = 'eia_alarm';
/** 목표 시간 알림을 켰는지. 도서관에서 갑자기 울리지 않게 처음에는 꺼 둔다 */
export const alarmOn = ref((() => { try { return localStorage.getItem(KEY) === '1'; } catch { return false; } })());
/** 지금 화면이 꺼지지 않게 잡고 있는지 */
export const awake = ref(false);

let audio: AudioContext | undefined;
/** 브라우저는 누른 적이 있어야 소리를 허락한다 — 단추를 누른 그 자리에서 미리 준비한다 */
export function readySound() {
  if (!alarmOn.value) return;
  try { audio ??= new AudioContext(); void audio.resume().catch(() => {}); } catch { /* 소리를 못 내면 화면 표시만 남는다 */ }
}
export function ring() {
  if (!alarmOn.value) return;
  navigator.vibrate?.([300, 150, 300]);
  if (audio?.state !== 'running') return;
  for (const after of [0, 0.35]) {
    const tone = audio.createOscillator();
    const gain = audio.createGain();
    const at = audio.currentTime + after;
    tone.frequency.value = 880;
    gain.gain.setValueAtTime(0.2, at);
    gain.gain.exponentialRampToValueAtTime(0.001, at + 0.3);
    tone.connect(gain).connect(audio.destination);
    tone.start(at);
    tone.stop(at + 0.3);
  }
}
/** 켤 때 한 번 울려 어떤 소리인지 들려준다 */
export async function toggleAlarm() {
  alarmOn.value = !alarmOn.value;
  try { localStorage.setItem(KEY, alarmOn.value ? '1' : '0'); } catch { /* 이번 화면에서만 남는다 */ }
  readySound();
  await audio?.resume().catch(() => {});
  ring();
}

/** on 인 동안 화면을 켜 둔다. 다른 창에 다녀오면 브라우저가 풀어 버리므로 다시 잡는다 */
export function useAwake(on: () => boolean) {
  let lock: WakeLockSentinel | null = null;
  let gone = false;
  async function sync() {
    const want = on() && !gone && document.visibilityState === 'visible';
    if (!want) { const old = lock; lock = null; awake.value = false; await old?.release().catch(() => {}); return; }
    if (lock || !('wakeLock' in navigator)) return;
    try {
      const got = await navigator.wakeLock.request('screen');
      if (!on() || gone || lock) { await got.release(); return; } // 기다리는 사이 재기가 끝났다
      lock = got;
      awake.value = true;
      got.addEventListener('release', () => { if (lock === got) { lock = null; awake.value = false; } });
    } catch { /* 배터리 절약 등으로 막히면 평소처럼 꺼진다 */ }
  }
  watch(on, () => void sync(), { immediate: true });
  const again = () => void sync();
  document.addEventListener('visibilitychange', again);
  onUnmounted(() => { gone = true; document.removeEventListener('visibilitychange', again); void sync(); });
}
