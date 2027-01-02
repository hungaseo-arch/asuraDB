<script setup lang="ts">
// 기록 — 적은 값으로 한 줄 문안을 만들어 복사한다. 원장에 쓰는 일은 환평 봇이 맡는다.
import { computed, nextTick, onUnmounted, ref, watch } from 'vue';
import { Check, Copy } from 'lucide-vue-next';
import Button from '@/components/ui/Button.vue';
import EiaFix from '@/components/eia/EiaFix.vue';
import EiaKey from '@/components/eia/EiaKey.vue';
import EiaRecall from '@/components/eia/EiaRecall.vue';
import EiaSaid from '@/components/eia/EiaSaid.vue';
import EiaStuck from '@/components/eia/EiaStuck.vue';
import { NOT_SENT, PIPE, SMALL_BTN, SOLID, chip } from '@/components/eia/ui';
import type { EiaDay, NumField } from '@/components/eia/useEiaDay';

const props = defineProps<{ day: EiaDay }>();
const emit = defineEmits<{ pick: []; chosen: []; /** 그 단계로 가서 채우기 */ step: [string]; today: []; move: [] }>();
// 단답·논술은 두 칸씩 나란히, 나머지는 한 줄
const pairs = computed(() => props.day.numbers.value.filter(f => f.store !== 'total'));
const total = computed(() => props.day.numbers.value.find(f => f.store === 'total')!);
const copyLabel = computed(() => (copyState.value === 'done' ? '복사됨' : holes.value ? `빈칸 ${holes.value}개인 채 복사` : copied.value ? '다시 복사' : '문안 복사'));
const fields = computed(() => [...pairs.value, total.value]);
/** 합계에 잰 시간과 목표 시간이 어떻게 섞였는지 */
const sumNote = computed(() => {
  const { measured, guessed } = props.day.doneMin.value;
  return !guessed ? '모두 잰 시간' : measured ? '재지 않은 단계는 목표 시간' : '재지 않아 목표 시간으로 더함';
});

// ── 칸은 이 단계를 열 때 비어 있던 것만 편다 ── 적는 동안 채워져도 접지 않고, 새로 비거나 잘못된 칸은 편다
/** 칸에 넣을 수 있는 합계. 목표 시간이 섞인 총 학습은 저절로 들어가지 않으므로 단추로만 */
const sumOf = (f: NumField) => f.sum || (f.store === 'total' && +props.day.doneMin.value.sum ? props.day.doneMin.value.sum : '');
const sumName = (f: NumField) => (f.store === 'total' ? '단계 시간 합계' : f.store === 'mins' ? '적은 시간의 합' : '채점표 합계');

const shown = ref<string[]>([]);
watch(() => [...props.day.blanks.value.map(b => b.id), ...fields.value.filter(f => props.day.errorOf(f)).map(f => f.id)], (ids) => {
  shown.value = [...new Set([...shown.value, ...ids])];
}, { immediate: true });
const unfolded = ref(false);
const isShown = (id: string) => unfolded.value || shown.value.includes(id);
const rows = computed(() => [pairs.value, [total.value]].map(r => r.filter(f => isShown(f.id))));
const cells = computed(() => [
  { id: 'eia-did', name: '한 일' }, ...fields.value.map(f => ({ id: f.id, name: f.label.replace(/^오늘 |\(분\)| ?\/\d+/g, '') })), { id: 'eia-stuck', name: '막힌 곳' },
  ...(props.day.episode ? [{ id: 'eia-audio', name: '음원' }] : []), ...(props.day.kind !== 'mock' ? [{ id: 'eia-recall', name: '자료 없이 말하기(인출)' }] : []),
]);
const folded = computed(() => cells.value.filter(c => !isShown(c.id)));
/** 총 학습을 직접 적지 않아 끝낸 단계의 합계가 들어간 것 */
const autoTotal = computed(() => props.day.draft.total === null && !!total.value.sum);
async function unfold() {
  const first = folded.value[0].id;
  unfolded.value = true;
  await nextTick();
  goTo(first); // 누른 단추가 사라진다
}

const copyState = ref<'idle' | 'done' | 'fail'>('idle');
let timer: number | undefined;
onUnmounted(() => clearTimeout(timer));
function markCopied() {
  const line = props.day.line.value;
  clearTimeout(timer);
  copyState.value = 'done';
  const late = props.day.late.value;
  Object.assign(props.day.draft, { copied: line, copiedLate: late, line, ...(late ? {} : { early: line }) });
}
/** 「직접 복사했음」은 누르면 사라지므로 복사 버튼으로 옮긴다 */
function copiedByHand() {
  markCopied();
  document.querySelector<HTMLElement>('#eia-body-record [data-main]')?.focus();
}
/** 문안을 끌어서 직접 복사한 것도 복사로 친다. 일부만 고른 것은 빼고 */
function onCopy() {
  const plain = (s: string) => s.replace(/\s+/g, '');
  if (plain(getSelection()?.toString() ?? '').includes(plain(props.day.message.value))) markCopied();
}
const sentence = ref<HTMLElement>();
async function copyLine() {
  clearTimeout(timer);
  try {
    await navigator.clipboard.writeText(props.day.message.value);
    markCopied();
  } catch {
    // 브라우저가 막으면 문안을 골라 두고 옛 방법으로 한 번 더 해 본다. 그것도 안 되면 고른 채로 두어 바로 복사할 수 있게 한다
    if (sentence.value) getSelection()?.selectAllChildren(sentence.value);
    let ok = false;
    try { ok = document.execCommand('copy'); } catch { /* 아래에서 알린다 */ }
    if (ok) markCopied(); else copyState.value = 'fail';
  }
  timer = window.setTimeout(() => { if (copyState.value === 'done') copyState.value = 'idle'; }, 4000);
}
// 값을 고치면 '복사됨' 을 바로 거둔다
watch(props.day.line, () => { copyState.value = 'idle'; });
const holes = computed(() => props.day.blanks.value.length);
const copied = computed(() => props.day.draft.copied === props.day.line.value);
const changed = computed(() => !!props.day.draft.copied && !copied.value);
const status = computed(() => {
  const ahead = props.day.doubts.value.some(d => d.id === 'today');
  if (copyState.value === 'fail') return `복사하지 못해 위 문안을 골라 두었습니다. ${matchMedia('(pointer: coarse)').matches ? '고른 글을 길게 눌러' : '그대로 Ctrl+C(맥은 ⌘C)로'} 복사한 뒤 「직접 복사했음」을 눌러 주세요.`;
  if (changed.value) return '복사한 뒤 내용이 바뀌었습니다. 다시 복사해 주세요.';
  if (copied.value && holes.value) return `빈칸 ${holes.value}개인 채 복사했습니다. 빈칸을 채워 다시 복사하면 기록이 끝납니다.`;
  // 점검 전에 복사한 문안에는 정정 요청이 붙어 있지 않다
  if (props.day.late.value && copied.value && !props.day.draft.copiedLate) return '21:30(WIB) 전에 복사한 문안입니다. 그때 보냈으면 끝입니다. 아직 보내지 않았으면 다시 복사해 환평 봇에 붙여넣으세요.';
  if (props.day.late.value) return copied.value ? '복사됨. 환평 봇에 붙여넣으면 그날 기록을 고쳐 달라는 요청이 됩니다.' : '복사해서 환평 봇에 붙여넣으면 그날 기록을 고쳐 달라는 요청이 됩니다.';
  if (ahead) return copied.value ? '복사됨. 그날 공부를 마친 뒤 환평 봇에 붙여넣으세요.' : '그날 공부를 마친 뒤 복사해서 환평 봇에 붙여넣습니다.';
  return copied.value ? '복사됨. 21:30(WIB) 전에 환평 봇에 붙여넣으세요.' : '21:30(WIB) 전에 환평 봇에 붙여넣으면 학습 기록으로 남습니다.';
});

/** 새로 뜬 칸 오류와 다시 볼 것 */
const alerts = computed(() => [...fields.value.flatMap(f => (props.day.errorOf(f) ? [`${f.label} : ${props.day.errorOf(f)}`] : [])), ...props.day.doubts.value.map(d => d.text)]);

/** 누른 버튼이 사라지므로 값이 들어간 칸으로 옮긴다 */
function fill(f: NumField, v: string) {
  props.day.setNumber(f, v);
  document.getElementById(f.id)?.focus();
}
/** Enter 로 아래쪽 다음 빈칸, 없으면 위쪽 빈칸, 모두 찼으면 복사 단추로 */
async function nextBlank(e: KeyboardEvent) {
  if (e.isComposing || e.ctrlKey || e.metaKey || !(e.target instanceof HTMLInputElement)) return;
  e.preventDefault();
  const order = cells.value.map(c => c.id);
  const at = order.indexOf(e.target.id);
  await nextTick();
  const left = props.day.blanks.value.map(b => order.indexOf(b.id)).filter(i => i >= 0 && i !== at).sort((a, b) => a - b);
  const to = left.find(i => i > at) ?? left[0];
  if (to !== undefined) void goTo(order[to]);
  else document.querySelector<HTMLElement>('#eia-body-record [data-main]')?.focus();
}
async function goTo(id: string) {
  if (folded.value.some(c => c.id === id)) { shown.value = [...shown.value, id]; await nextTick(); }
  if (id === 'eia-pick') { emit('pick'); return; }
  if (id === 'eia-chosen') { emit('chosen'); return; }
  if (id === 'today') { emit('today'); return; }
  if (id.startsWith('eia-step-')) { emit('step', id.slice('eia-step-'.length)); return; }
  const el = document.getElementById(id);
  (el?.matches('input, button') ? el : el?.querySelector('button'))?.focus();
  // 잘못 적은 숫자를 고치러 왔으면 바로 새로 친다
  if (el instanceof HTMLInputElement && el.inputMode === 'decimal') el.select();
}
</script>

<template>
  <div class="space-y-4">
    <EiaSaid :list="alerts" data-testid="eia-said" />
    <div v-if="folded.length < cells.length" class="form-grid max-w-xl" @keydown.enter="nextBlank">
      <div v-if="isShown('eia-did')" class="form-field">
        <label for="eia-did">한 일</label>
        <input id="eia-did" v-model="day.draft.did" type="text" autocomplete="off" :aria-describedby="day.draft.did ? undefined : 'eia-did-h'" :placeholder="day.defaultDid.value || '예: 기출 3문항 목차 쓰기'">
        <p v-if="day.draft.did.includes('|')" class="pl-3 text-xs text-muted-foreground">{{ PIPE }}</p>
        <p v-if="!day.defaultDid.value && !day.draft.did" id="eia-did-h" class="pl-3 text-xs text-muted-foreground">「끝냄」을 누른 단계가 여기에 저절로 들어옵니다.</p>
        <p v-if="day.defaultDid.value && !day.draft.did" id="eia-did-h" class="pl-3 text-xs text-muted-foreground">비워 두면 흐린 글자 그대로 들어갑니다.</p>
      </div>
      <!-- 총 학습은 합계를 넣는 단추와 설명이 길어 따로 한 줄에 둔다 -->
      <div v-for="(row, n) in rows" :key="n" :class="n ? '' : 'grid grid-cols-[repeat(auto-fit,minmax(min(100%,7.5rem),1fr))] gap-3 sm:grid-cols-4'">
        <div v-for="f in row" :key="f.id" :class="n ? 'flex flex-wrap items-end gap-x-3 gap-y-1' : ''">
          <div :class="['form-field', n && 'w-32']">
            <label :for="f.id">{{ f.label }}</label>
            <input
              :id="f.id" :value="day.rawOf(f)" type="text" inputmode="decimal" autocomplete="off"
              :aria-invalid="!!day.errorOf(f)" :aria-describedby="`${f.id}-h`"
              @input="day.setNumber(f, ($event.target as HTMLInputElement).value)"
            >
          </div>
          <div :id="`${f.id}-h`" :class="['text-xs empty:hidden', n ? 'flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 pb-1' : 'mt-1']">
            <p v-if="day.errorOf(f)" :class="['text-destructive', n || 'pl-3']">{{ day.errorOf(f) }}{{ NOT_SENT }}</p>
            <p v-else-if="sumOf(f) && day.rawOf(f) === sumOf(f)" :class="['text-muted-foreground', n || 'pl-3']">{{ f.store === 'total' ? `단계 시간 합계(${sumNote}, 휴식 제외)` : f.store === 'mins' ? '과목별로 적은 시간의 합' : '채점표 합계' }}</p>
            <template v-else-if="sumOf(f)">
              <button type="button" :class="[SMALL_BTN, 'text-xs', n || 'mt-1']" @click="fill(f, sumOf(f))">{{ sumName(f) }} {{ sumOf(f) }}{{ f.unit }}{{ day.rawOf(f) ? '으로 바꾸기' : ' 넣기' }}</button>
              <p v-if="f.store === 'total'" class="text-muted-foreground">{{ sumNote }}, 휴식 제외</p>
            </template>
            <EiaFix v-if="day.errorOf(f)" :value="day.rawOf(f)" :max="f.max" :unit="f.unit" :to="f.id" @fix="v => day.setNumber(f, v)" />
          </div>
        </div>
      </div>
      <EiaStuck v-if="isShown('eia-stuck')" id="eia-stuck" :day="day" />
      <div class="flex flex-wrap gap-x-8 gap-y-3 empty:hidden">
        <div v-if="day.episode && isShown('eia-audio')" id="eia-audio" role="group" aria-labelledby="eia-audio-l">
          <p id="eia-audio-l" class="mb-1 text-xs text-muted-foreground">음원 {{ day.episode.ep }}</p>
          <div class="flex flex-wrap gap-2"><button v-for="a in ['들음', '안 들음']" :key="a" type="button" :aria-pressed="day.draft.audio === a" :class="chip(day.draft.audio === a)" @click="day.draft.audio = day.draft.audio === a ? '' : a">{{ a }}</button></div>
        </div>
        <EiaRecall v-if="day.kind !== 'mock' && isShown('eia-recall')" id="eia-recall" :day="day" />
      </div>
    </div>
    <div v-if="folded.length" class="flex flex-wrap items-center gap-x-3 gap-y-1">
      <p class="max-w-[65ch] text-muted-foreground">이미 채운 칸 {{ folded.length }}개는 접어 두었습니다.<template v-if="autoTotal && !isShown('eia-total')"> 총 학습 {{ total.sum }}분은 단계 시간 합계입니다(휴식 제외).</template></p>
      <button type="button" :class="SMALL_BTN" @click="unfold">채운 칸 고치기</button>
    </div>

    <div>
      <h4 class="text-sm font-semibold">보낼 문안</h4>
      <p v-if="day.revised.value" class="mt-1 max-w-[65ch]">21:30(WIB) 전에 복사한 문안과 값이 달라졌습니다. 이미 보낸 기록을 고치도록 문안 앞에 「원장 정정 요청」을 붙였습니다.</p>
      <p v-else-if="day.late.value" class="mt-1 max-w-[65ch]">21:30(WIB) 점검이 지나 그날 기록이 「미확인」으로 남았을 수 있습니다. 그래서 문안 앞에 「원장 정정 요청」을 붙였습니다.</p>
      <p ref="sentence" class="mt-1 select-all break-words rounded-lg bg-secondary px-3 py-2 leading-relaxed text-secondary-foreground" data-testid="eia-line" @copy="onCopy">{{ day.message.value }}</p>
      <div v-if="day.blanks.value.length" class="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1">
        <p class="text-muted-foreground">빈칸 {{ day.blanks.value.length }}개 : {{ day.blanks.value.map(b => b.label).join(', ') }}</p>
        <button type="button" :class="SMALL_BTN" @click="goTo(day.blanks.value[0].id)">첫 빈칸 채우기</button>
        <p class="text-xs text-muted-foreground pointer-coarse:hidden">칸에서 Enter를 누르면 다음 빈칸으로 갑니다.</p>
      </div>
      <p v-else class="mt-2 text-muted-foreground">빈칸 없음</p>
      <div v-for="d in day.doubts.value" :key="d.id" class="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border border-warning-border bg-warning-soft px-3 py-2 text-foreground">
        <p>{{ d.text }}</p><button type="button" :class="SMALL_BTN" @click="goTo(d.id)">{{ d.go }}</button>
        <button v-if="d.id === 'today' && day.movable.value" type="button" :class="SMALL_BTN" @click="$emit('move')">적은 값을 오늘 기록으로 옮기기</button>
      </div>
    </div>

    <div class="flex flex-wrap items-center gap-x-4 gap-y-2">
      <Button variant="solid" size="wrap" :class="SOLID" data-main aria-keyshortcuts="Control+Enter Meta+Enter" @click="copyLine">
        <component :is="copyState === 'done' ? Check : Copy" aria-hidden="true" />{{ copyLabel }}<EiaKey mod="ctrl" name="Enter" />
      </Button>
      <Button v-if="copyState === 'fail'" variant="outline" size="wrap" @click="copiedByHand">직접 복사했음</Button>
      <p class="min-w-0 flex-1 basis-60" role="status">{{ status }}</p>
    </div>
    <p class="text-xs text-muted-foreground">{{ day.saved.value ? '적은 값은 이 기기의 브라우저에만 남고, 14일이 지나면 지워집니다.' : '이 브라우저가 저장을 막고 있어 창을 닫으면 적은 값이 사라집니다.' }}</p>
  </div>
</template>
