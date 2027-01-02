<script setup lang="ts">
// 시간 재기 — 쓰기는 단답·논술(모의는 과목)마다 따로 재고 기록 단계의 시간 칸과 같은 값이다.
// lite 는 쓰기 말고 다른 단계 : 기록에 들어가지 않으므로 칸 없이 버튼과 잰 시간만 둔다. 흐르는 시간은 단계 머리에만 보인다.
import { computed } from 'vue';
import { Bell, BellOff, Square, Timer } from 'lucide-vue-next';
import { alarmOn, awake, readySound, toggleAlarm } from '@/components/eia/alarm';
import EiaFix from '@/components/eia/EiaFix.vue';
import EiaKey from '@/components/eia/EiaKey.vue';
import EiaSaid from '@/components/eia/EiaSaid.vue';
import { NOT_SENT, SMALL_BTN, TEXT_BTN } from '@/components/eia/ui';
import { TIME_MAX, type EiaDay, type NumField } from '@/components/eia/useEiaDay';

/** hot = 단축키가 다룰 칸 */
const props = defineProps<{ day: EiaDay; fields: NumField[]; hot?: string; lite?: boolean }>();
const running = (key: string) => props.day.draft.timing?.key === key;
const nameOf = (f: NumField) => f.label.replace('(분)', '');

const passed = props.day.passed;
const { aim, forgot, tooLong } = props.day;
const over = computed(() => props.day.over.value !== null);
/** 단답·논술을 나눈 목표가 없는 240분판에서 함께 쓸 시간 */
const shared = computed(() => (props.fields.every(f => props.day.goalOf(f.key) === null) ? props.day.writeMin.value : null));
/** 적는 법은 아직 아무 시간도 없을 때만 알린다 */
const empty = computed(() => props.fields.every(f => !props.day.rawOf(f)));
const hasGoal = computed(() => !!shared.value || props.fields.some(f => props.day.goalOf(f.key) !== null));

/** 한 줄: 잘못 → 재는 중 → 방금 잰 결과 → 목표 */
function note(f: NumField): string {
  const last = props.day.lastTimed.value;
  const plan = props.day.goalOf(f.key);
  if (props.day.errorOf(f)) return props.day.errorOf(f) + NOT_SENT;
  const far = tooLong(f.key);
  const goal = plan ? `목표 ${plan}분` : '';
  if (running(f.key)) {
    if (passed.value > TIME_MAX) return `${TIME_MAX}분을 넘긴 시간은 넣지 않습니다`;
    return shared.value ? `단답·논술 합쳐 ${shared.value}분` : goal;
  }
  const now = props.day.rawOf(f);
  if (last?.key === f.key) {
    if (last.how === 'short') return '1분이 안 되어 넣지 않음';
    if (last.how === 'long') return `${Math.round(last.ms / 60_000)}분이라 넣지 않음.${props.lite ? '' : ' 쓴 시간을 직접 적기'}`;
    if (last.how === 'cancel') return `재기 취소함, ${Math.floor(last.ms / 60_000)}분까지 쟀음`;
    if (now === String(Math.round(last.ms / 60_000))) {
      return `방금 잰 ${now}분${last.was && last.was !== now ? `으로 바꿈, 앞의 값 ${last.was}분` : '을 넣음'}${far ? `. ${far}` : goal && `, ${goal}`}`;
    }
  }
  return props.lite && now ? `잰 시간 ${now}분${far ? `. ${far}` : `, ${goal}`}` : far || goal;
}
/** 화면을 보지 않아도 알게 읽어 줄 것 — 목표에 닿음, 방금 끝난 재기의 결과 */
const spoken = computed(() => {
  if (passed.value > TIME_MAX) return `${TIME_MAX}분을 넘김`;
  if (over.value) return `${aim.value!.goal}분이 됨`;
  const last = props.fields.find(f => f.key === props.day.lastTimed.value?.key);
  return last && !running(last.key) ? `${nameOf(last)} ${note(last)}` : '';
});
/** 방금 끝낸 재기를 물리는 두 버튼 — 잘못 끝냈으면 이어서, 앞의 값을 덮었으면 그 값으로 */
const lastOf = (f: NumField) => {
  const last = props.day.lastTimed.value;
  return !running(f.key) && last?.key === f.key && last.how !== 'long' ? last : null;
};
const canResume = (f: NumField) => {
  const last = lastOf(f);
  return !!last && (last.how !== 'set' || props.day.rawOf(f) === String(Math.round(last.ms / 60_000)));
};
const backTo = (f: NumField) => {
  const last = lastOf(f);
  return last?.how === 'set' && last.was !== props.day.rawOf(f) ? last.was : '';
};
const alerts = computed(() => props.fields.flatMap(f => (props.day.errorOf(f) ? [`${nameOf(f)} 시간 : ${props.day.errorOf(f)}`] : [])));
function focusField(i: number) { document.getElementById(`eia-${props.lite ? 't' : 'w'}${i + 1}`)?.focus(); }
/** 목표 시간 넣기 — 끄는 것을 잊은 듯 오래 재고 있거나, 그런 시간이 들어갔거나, 너무 길어 넣지 못했을 때 */
const offerGoal = (f: NumField) => {
  const last = props.day.lastTimed.value;
  return props.day.goalOf(f.key) !== null && (running(f.key) ? forgot.value : !!tooLong(f.key) || (last?.key === f.key && last.how === 'long'));
};
function useGoal(f: NumField, i: number) { props.day.setGoalTime(f.key); focusField(i); }
function cancel(i: number) { props.day.cancelTimer(); focusField(i); }
function resume(i: number) {
  props.day.resumeTimer();
  focusField(i);
}
function restore(i: number) { props.day.restoreTime(); focusField(i); }
</script>

<template>
  <div role="group" :aria-labelledby="lite ? undefined : 'eia-times'" :aria-label="lite ? '시간 재기' : undefined">
    <h4 v-if="!lite" id="eia-times" class="font-semibold">쓴 시간</h4>
    <div :class="lite || 'mt-2'" class="flex flex-wrap gap-x-8 gap-y-3">
      <div v-for="(f, i) in fields" :key="f.key" class="min-w-0 max-w-full">
        <div class="flex flex-wrap items-end gap-2">
          <div v-if="!lite" class="form-field w-24">
            <label :for="`eia-w${i + 1}`">{{ f.label }}</label>
            <input
              :id="`eia-w${i + 1}`" :value="day.rawOf(f)" type="text" inputmode="decimal" autocomplete="off"
              :aria-invalid="!!day.errorOf(f)" :aria-describedby="`eia-w${i + 1}-h`"
              @input="day.setNumber(f, ($event.target as HTMLInputElement).value)"
            >
          </div>
          <button :id="`eia-t${i + 1}`" type="button" :class="[SMALL_BTN, 'min-h-9']" :aria-describedby="lite ? `eia-w${i + 1}-h` : undefined" :aria-keyshortcuts="hot === f.key ? 'Alt+T' : undefined" @click="running(f.key) ? day.stopTimer() : (readySound(), day.startTimer(f.key))">
            <component :is="running(f.key) ? Square : Timer" class="size-4" aria-hidden="true" />{{ nameOf(f) }} {{ running(f.key) ? '재기 끝' : '재기 시작' }}<EiaKey v-if="hot === f.key" mod="alt" name="T" />
          </button>
          <button v-if="running(f.key)" type="button" :class="[SMALL_BTN, 'min-h-9']" @click="cancel(i)">재기 취소</button>
          <template v-else>
            <button v-if="canResume(f)" type="button" :class="[SMALL_BTN, 'min-h-9']" @click="resume(i)">이어서 재기</button>
            <button v-if="backTo(f)" type="button" :class="[SMALL_BTN, 'min-h-9']" @click="restore(i)">{{ backTo(f) }}분으로 되돌리기</button>
          </template>
          <button v-if="offerGoal(f)" type="button" :class="[SMALL_BTN, 'min-h-9']" @click="useGoal(f, i)">목표 {{ day.goalOf(f.key) }}분 넣기</button>
        </div>
        <!-- 한 줄 높이를 늘 잡아 두어 두 칸이 어긋나지 않게 한다 -->
        <p :id="`eia-w${i + 1}-h`" class="mt-1 min-h-4 text-xs tabular-nums" :class="[lite || 'pl-3', day.errorOf(f) ? 'text-destructive' : running(f.key) || tooLong(f.key) ? 'font-semibold text-foreground' : 'text-muted-foreground']">{{ note(f) }}</p>
        <div v-if="!lite && day.errorOf(f)"><EiaFix :value="day.rawOf(f)" :max="f.max" :unit="f.unit" :to="`eia-w${i + 1}`" @fix="v => day.setNumber(f, v)" /></div>
      </div>
    </div>
    <p class="sr-only" role="status">{{ spoken }}</p>
    <EiaSaid v-if="!lite" :list="alerts" />
    <p v-if="!lite" class="mt-1 text-xs text-muted-foreground empty:hidden">{{ shared ? `단답과 논술을 합쳐 ${shared}분 안에 씁니다.` : '' }}{{ empty ? ' 「재기 끝」을 누르면 걸린 분이 들어가고, 기록 단계에도 같은 값이 보입니다.' : '' }}{{ awake ? ' 재는 동안 화면이 꺼지지 않습니다.' : '' }}</p>
    <button v-if="hasGoal && !lite" type="button" :class="[TEXT_BTN, '-ml-2 mt-1 [&_svg]:size-4']" :aria-pressed="alarmOn" @click="toggleAlarm">
      <component :is="alarmOn ? Bell : BellOff" aria-hidden="true" />목표 시간에 소리·진동<span aria-hidden="true">{{ alarmOn ? ' 켜짐' : ' 꺼짐' }}</span>
    </button>
  </div>
</template>
