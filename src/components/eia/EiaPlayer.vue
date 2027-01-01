<script setup lang="ts">
// 음원 재생 줄 — 화면 아래에 붙어 있어 탭을 옮겨도 이어진다. 듣던 곳은 이 기기에 남는다.
import { computed, nextTick, onUnmounted, ref, watch } from 'vue';
import { X } from 'lucide-vue-next';
import Button from '@/components/ui/Button.vue';
import { TEXT_BTN } from '@/components/eia/ui';
import { playing } from '@/components/eia/player';
import { fileUrl, type EiaStudy } from '@/lib/eiaStudy';
import { errMsg } from '@/lib/utils';

const props = defineProps<{ data: EiaStudy }>();
const KEY = 'eia_audio:';
const RATES = [0.8, 1, 1.25, 1.5, 2];

const audio = ref<HTMLAudioElement>();
const src = ref('');
const error = ref('');
const rate = ref(1);
const now = ref(0);
const resumed = ref(0);

const episode = computed(() => props.data.episodes.find(e => e.ep === playing.value?.ep));
const chapters = computed(() => (episode.value?.chapters ?? []).map(c => ({
  ...c, title: props.data.items.find(i => i.no === c.no)?.title ?? '',
})));
// 구간이 시작하기 전(여는 말)은 '' — 목록의 「처음」
const chapter = computed(() => [...chapters.value].reverse().find(c => c.at <= now.value)?.no ?? '');

const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
function readPos(ep: string): number {
  try { return Number(localStorage.getItem(KEY + ep)) || 0; } catch { return 0; }
}
function savePos(ep: string, s: number) {
  try { if (s) localStorage.setItem(KEY + ep, String(s)); else localStorage.removeItem(KEY + ep); } catch { /* 처음부터 들을 뿐이다 */ }
}

async function load() {
  const ep = playing.value!.ep;
  src.value = '';
  error.value = '';
  now.value = resumed.value = readPos(ep);
  try {
    const url = await fileUrl(`audio/${ep}.mp3`);
    if (playing.value?.ep === ep) src.value = url;
  } catch (e) {
    if (playing.value?.ep === ep) error.value = errMsg(e);
  }
}
// 브라우저가 자동 재생을 막으면 멈춘 채로 둔다 — 재생 단추가 그대로 보인다
const start = () => void audio.value?.play().catch(() => {});

watch(playing, (to, from) => {
  if (!to) return;
  if (to.ep === from?.ep && src.value) start(); else void load();
}, { immediate: true });

// 닫거나 다른 편으로 바꾸는 사이에 늦게 오는 신호는 audio 가 이미 없으므로 버린다
function onReady() {
  const el = audio.value;
  if (!el) return;
  el.currentTime = now.value;
  el.playbackRate = rate.value;
  if ('mediaSession' in navigator) navigator.mediaSession.metadata = new MediaMetadata({ title: `${episode.value!.ep} ${episode.value!.name}` });
  start();
}
function onTime() {
  const s = Math.floor(audio.value?.currentTime ?? now.value);
  if (s === now.value) return;
  now.value = s;
  savePos(episode.value!.ep, s);
}
function onEnded() {
  if (episode.value) savePos(episode.value.ep, 0);
  resumed.value = 0;
}
function jump(no: string) {
  audio.value!.currentTime = chapters.value.find(c => c.no === Number(no))?.at ?? 0;
  start();
}
watch(rate, (r) => { if (audio.value) audio.value.playbackRate = r; });

async function close() {
  const ep = playing.value!.ep;
  playing.value = null;
  await nextTick();
  (document.querySelector<HTMLElement>(`[data-listen="${ep}"]`) ?? document.querySelector<HTMLElement>('[role=tab][aria-selected=true]'))?.focus();
}
onUnmounted(() => { playing.value = null; });
</script>

<template>
  <section v-if="episode" class="sticky bottom-3 z-20 rounded-xl border border-border bg-card px-4 py-3 shadow-lg print:hidden" aria-label="음원 재생">
    <div class="flex items-center justify-between gap-3">
      <p class="min-w-0 text-sm"><b class="font-semibold">{{ episode.ep }}</b> {{ episode.name }}<span v-if="resumed && src" class="text-muted-foreground"> · {{ clock(resumed) }}부터 이어 듣기</span></p>
      <button type="button" :class="[TEXT_BTN, 'shrink-0']" @click="close"><X :size="16" aria-hidden="true" />닫기</button>
    </div>
    <div v-if="error" role="alert" class="mt-1 flex flex-wrap items-center gap-3 text-sm">
      <p>{{ error }}</p><Button variant="outline" size="sm" @click="load">다시 시도</Button>
    </div>
    <p v-else-if="!src" class="mt-1 text-sm text-muted-foreground" role="status">음원을 여는 중</p>
    <div v-else class="mt-2 grid items-center gap-x-3 gap-y-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,16rem)_auto]">
      <audio
        ref="audio" :src="src" controls preload="metadata" class="h-11 w-full max-sm:col-span-full"
        @loadedmetadata="onReady" @timeupdate="onTime" @ended="onEnded" @error="error = '음원을 재생하지 못했습니다. 연결을 확인해 주세요.'"
      />
      <div class="grid grid-cols-[minmax(0,1fr)_auto] gap-3 sm:contents">
        <div class="form-field min-w-0">
          <select aria-label="구간으로 이동" :value="chapter" @change="jump(($event.target as HTMLSelectElement).value)">
            <option value="">처음</option>
            <option v-for="c in chapters" :key="c.no" :value="c.no">{{ clock(c.at) }} {{ c.no }}번 {{ c.title }}</option>
          </select>
        </div>
        <div class="form-field"><select v-model.number="rate" aria-label="재생 속도"><option v-for="r in RATES" :key="r" :value="r">{{ r }}배</option></select></div>
      </div>
    </div>
  </section>
</template>
