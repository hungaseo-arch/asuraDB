<script setup lang="ts">
// 기록 — 적은 값으로 한 줄 문안을 만들어 복사한다. 원장에 쓰는 일은 환평 봇이 맡는다.
import { computed, onUnmounted, ref } from 'vue';
import { Check, Copy } from 'lucide-vue-next';
import Button from '@/components/ui/Button.vue';
import { TEXT_BTN, chip } from '@/components/eia/ui';
import type { EiaDay } from '@/components/eia/useEiaDay';

const props = defineProps<{ day: EiaDay }>();
const emit = defineEmits<{ copied: []; pick: [] }>();
// 단답·논술은 두 칸씩 나란히, 나머지는 한 줄
const pairs = computed(() => props.day.numbers.value.filter(f => f.store !== 'total'));
const total = computed(() => props.day.numbers.value.find(f => f.store === 'total')!);
const fields = computed(() => [...pairs.value, total.value]);

const copyState = ref<'idle' | 'done' | 'fail'>('idle');
let timer: number | undefined;
onUnmounted(() => clearTimeout(timer));
async function copyLine() {
  const text = props.day.line.value;
  clearTimeout(timer);
  try {
    await navigator.clipboard.writeText(text);
    copyState.value = 'done';
    props.day.draft.copied = text;
    emit('copied');
  } catch {
    copyState.value = 'fail';
  }
  timer = window.setTimeout(() => { if (copyState.value === 'done') copyState.value = 'idle'; }, 4000);
}
const copied = computed(() => props.day.draft.copied === props.day.line.value);
const changed = computed(() => !!props.day.draft.copied && !copied.value);
const status = computed(() => {
  const n = props.day.blanks.value.length;
  if (copyState.value === 'fail') return '복사하지 못했습니다. 위 문안을 길게 누르거나 끌어서 직접 복사해 주세요.';
  if (changed.value) return '복사한 뒤 내용이 바뀌었습니다. 다시 복사해 주세요.';
  if (copied.value) return n ? `복사됨 · 빈칸 ${n}개. 21:30(WIB) 전에 환평 봇에 붙여넣으세요.` : '복사됨. 21:30(WIB) 전에 환평 봇에 붙여넣으세요.';
  return '21:30(WIB) 전에 환평 봇에 붙여넣으면 원장에 남습니다.';
});

function goTo(id: string) {
  if (id === 'eia-pick') { emit('pick'); return; }
  const el = document.getElementById(id);
  (el?.matches('input') ? el : el?.querySelector('button'))?.focus();
}
</script>

<template>
  <div class="space-y-4">
    <div class="form-grid max-w-xl">
      <div class="form-field">
        <label for="eia-did">한 일</label>
        <input id="eia-did" v-model="day.draft.did" type="text" autocomplete="off" :aria-describedby="day.defaultDid.value && !day.draft.did ? 'eia-did-h' : undefined" :placeholder="day.defaultDid.value || (day.kind === 'mock' ? '비우면 모의 이름과 과목이 들어감' : '예: 기출 3문항 목차 쓰기')">
        <p v-if="day.defaultDid.value && !day.draft.did" id="eia-did-h" class="pl-3 text-xs text-muted-foreground">비워 두면 흐린 글자 그대로 들어갑니다.</p>
      </div>
      <div class="grid grid-cols-2 gap-3 sm:grid-cols-5">
        <div v-for="f in fields" :key="f.id" class="form-field">
          <label :for="f.id">{{ f.label }}</label>
          <input
            :id="f.id" :value="day.rawOf(f)" type="text" inputmode="numeric" autocomplete="off"
            :aria-invalid="!!day.errorOf(f)" :aria-describedby="`${f.id}-h`"
            @input="day.setNumber(f, ($event.target as HTMLInputElement).value)"
          >
          <div :id="`${f.id}-h`" class="pl-3 text-xs empty:hidden">
            <p v-if="day.errorOf(f)" class="text-destructive">{{ day.errorOf(f) }}. 고칠 때까지 문안에 넣지 않습니다.</p>
            <p v-else-if="f.sum && day.rawOf(f) === f.sum" class="text-muted-foreground">채점표 합계</p>
            <button v-else-if="f.sum" type="button" :class="[TEXT_BTN, '-ml-2 text-xs']" @click="day.setNumber(f, f.sum)">채점표 합계 {{ f.sum }}점으로 바꾸기</button>
            <button v-else-if="f.store === 'total' && day.doneMin.value && day.rawOf(f) !== String(day.doneMin.value)" type="button" :class="[TEXT_BTN, '-ml-2 text-xs']" @click="day.setNumber(f, String(day.doneMin.value))">끝낸 단계 합계 {{ day.doneMin.value }}분 넣기</button>
          </div>
        </div>
      </div>
      <div class="form-field">
        <label for="eia-stuck">막힌 곳</label>
        <input id="eia-stuck" v-model="day.draft.stuck" type="text" autocomplete="off">
        <div v-if="!day.draft.stuck"><button type="button" :class="[TEXT_BTN, 'ml-1 text-xs']" @click="day.draft.stuck = '없음'">없었으면 「없음」 넣기</button></div>
      </div>
      <div class="flex flex-wrap gap-x-8 gap-y-3 pl-3">
        <div v-if="day.episode" id="eia-audio" role="group" aria-labelledby="eia-audio-l">
          <p id="eia-audio-l" class="mb-1 text-xs text-muted-foreground">음원 {{ day.episode.ep }}</p>
          <div class="flex gap-2"><button v-for="a in ['들음', '안 들음']" :key="a" type="button" :aria-pressed="day.draft.audio === a" :class="chip(day.draft.audio === a)" @click="day.draft.audio = a">{{ a }}</button></div>
        </div>
        <div v-if="day.kind !== 'mock'" id="eia-recall" role="group" aria-labelledby="eia-recall-l">
          <p id="eia-recall-l" class="mb-1 text-xs text-muted-foreground">인출(자료 없이 말하기)</p>
          <div class="flex gap-2"><button v-for="[v, name] in [['○', '성공'], ['×', '실패']]" :key="v" type="button" :aria-pressed="day.draft.recall === v" :class="chip(day.draft.recall === v)" @click="day.draft.recall = v">{{ v }} {{ name }}</button></div>
        </div>
      </div>
    </div>

    <div>
      <h4 class="text-sm font-semibold">보낼 문안</h4>
      <p class="mt-1 select-all break-words rounded-lg bg-secondary px-3 py-2 leading-relaxed text-secondary-foreground" data-testid="eia-line">{{ day.line.value }}</p>
      <div v-if="day.blanks.value.length" class="mt-2 flex flex-wrap items-center gap-x-1">
        <span class="text-muted-foreground max-sm:w-full">빈칸 {{ day.blanks.value.length }}개</span>
        <button v-for="b in day.blanks.value" :key="b.id" type="button" :class="TEXT_BTN" @click="goTo(b.id)">{{ b.label }}</button>
      </div>
      <p v-else class="mt-2 text-muted-foreground">빈칸 없음</p>
    </div>

    <div class="flex flex-wrap items-center gap-x-4 gap-y-2">
      <Button variant="solid" @click="copyLine">
        <component :is="copyState === 'done' ? Check : Copy" aria-hidden="true" />{{ copyState === 'done' ? '복사됨' : copied ? '다시 복사' : '문안 복사' }}
      </Button>
      <p class="min-w-0 flex-1 basis-60" role="status">{{ status }}</p>
    </div>
    <p class="text-xs text-muted-foreground">{{ day.saved.value ? '적은 값은 이 기기의 브라우저에만 남고, 14일이 지나면 지워집니다.' : '이 브라우저가 저장을 막고 있어 창을 닫으면 적은 값이 사라집니다.' }}</p>
  </div>
</template>
