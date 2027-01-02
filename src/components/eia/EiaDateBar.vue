<script setup lang="ts">
// 날짜 띠 — 날짜가 바뀌어도 다시 만들지 않아 누르던 버튼에 포커스가 남는다
import { computed, nextTick, ref, watch } from 'vue';
import { CalendarDays, ChevronLeft, ChevronRight, Timer } from 'lucide-vue-next';
import Button from '@/components/ui/Button.vue';
import Badge from '@/components/ui/Badge.vue';
import { CARD, SMALL_BTN, keyName } from '@/components/eia/ui';
import { daysBetween, shortDay, type EiaStudy } from '@/lib/eiaStudy';

const props = defineProps<{ data: EiaStudy; date: string; today: string; /** 오늘로 가는 버튼이 이미 위에 있다 */ held?: boolean; /** 다른 날에서 재고 있는 시간 */ timing?: { date: string; text: string; late: boolean } | null; /** 옮겨 갈 수 있는 첫날과 끝날 */ min: string; max: string }>();
const emit = defineEmits<{
  /** 화살표로 하루씩 */
  step: [1 | -1];
  /** 오늘로 · 날짜 고르기 */
  date: [string];
  /** 재고 있는 날의 그 단계로 */
  timed: [string];
}>();

const title = ref<HTMLElement>();
const exam = computed(() => props.data.plan.exam);
const dday = computed(() => daysBetween(props.today, exam.value.date));
const event = computed(() => props.data.plan.events.find(e => e.days.includes(props.date)));
const away = computed(() => daysBetween(props.today, props.date));

/** 전날 · 다음 날은 초점이 단추에 남으므로 바뀐 날짜를 따로 알린다 */
const said = ref('');
let pressed = false;
function step(n: 1 | -1) {
  pressed = true;
  emit('step', n);
}
watch(() => props.date, async (d) => { // 주소가 바뀐 뒤에야 날짜가 온다
  const mine = pressed;
  pressed = false;
  said.value = mine ? `${shortDay(d)}${away.value ? '' : ' 오늘'}` : '';
  if (!mine || (d > props.min && d < props.max)) return;
  await nextTick();
  focus(); // 첫날·끝날에 닿으면 누르던 단추가 꺼진다
});

const focus = () => title.value?.focus();
defineExpose({ focus });

async function moveTo(d: string) {
  emit('date', d);
  await nextTick();
  focus(); // 누른 버튼이 사라지거나 달력이 닫히므로 날짜로 옮긴다
}

// ── 날짜 고르기: 브라우저의 달력을 연다 ──
const picker = ref<HTMLInputElement>();
function openPicker() {
  try { picker.value?.showPicker(); } catch { picker.value?.focus(); picker.value?.click(); }
}
function onPick(e: Event) {
  const d = (e.target as HTMLInputElement).value;
  if (d && d !== props.date) void moveTo(d);
}
</script>

<template>
  <section :class="[CARD, 'flex flex-wrap items-center gap-x-4 gap-y-2 py-3 max-sm:gap-x-1 max-sm:px-3 max-sm:py-0.5 sm:py-3']" aria-label="날짜">
    <p class="sr-only" role="status">{{ said }}</p>
    <div class="flex min-w-0 max-w-full flex-wrap items-center sm:gap-1">
      <!-- 글자를 키워도 전날 · 날짜 · 다음 날은 한 줄에 남는다 -->
      <div class="flex min-w-0 max-w-full flex-wrap items-center sm:gap-1">
      <Button variant="ghost" size="icon" class="max-sm:w-[44px]! max-sm:min-w-[44px]! max-sm:px-0!" aria-label="전날" aria-keyshortcuts="Alt+[" :title="`전날 ${keyName('alt', '[')}`" :disabled="date <= min" @click="step(-1)"><ChevronLeft /></Button>
      <h2 ref="title" tabindex="-1" class="rounded-md text-center text-base font-bold tabular-nums sm:min-w-36 sm:px-1 sm:text-lg" :class="{ 'max-sm:leading-tight': !!away }">{{ shortDay(date) }}<span v-if="!away" class="ml-1 text-sm font-semibold text-primary sm:ml-1.5">오늘</span><span v-else class="text-sm font-normal text-muted-foreground max-sm:block max-sm:text-xs sm:ml-1.5">{{ away > 0 ? `${away}일 뒤` : `${-away}일 전` }}</span></h2>
      <Button variant="ghost" size="icon" class="max-sm:w-[44px]! max-sm:min-w-[44px]! max-sm:px-0!" aria-label="다음 날" aria-keyshortcuts="Alt+]" :title="`다음 날 ${keyName('alt', ']')}`" :disabled="date >= max" @click="step(1)"><ChevronRight /></Button>
      </div>
      <span class="relative">
        <Button variant="ghost" size="icon" aria-label="날짜 고르기" @click="openPicker"><CalendarDays /></Button>
        <input ref="picker" type="date" tabindex="-1" aria-label="옮겨 갈 날짜" :value="date" :min="min" :max="max" class="pointer-events-none absolute bottom-0 left-0 size-px opacity-0" @change="onPick">
      </span>
      <!-- 위의 띠에 같은 버튼이 있으면(자정을 넘긴 화면) 여기에는 두지 않는다 -->
      <button v-if="away && !held" type="button" :class="SMALL_BTN" class="max-sm:px-2" @click="moveTo(today)">오늘로</button>
    </div>
    <button v-if="timing" type="button" :class="[SMALL_BTN, timing.late && 'border-warning-border bg-warning-soft']" class="tabular-nums" @click="$emit('timed', timing.date)"><Timer aria-hidden="true" />{{ shortDay(timing.date) }} {{ timing.text }}</button>
    <p class="ml-auto text-right text-sm text-muted-foreground max-sm:leading-tight sm:order-last">
      <span class="max-sm:block max-sm:text-right max-sm:text-xs max-sm:leading-tight">필기 {{ shortDay(exam.date) }}</span>
      <b class="text-base tabular-nums text-foreground sm:ml-1 sm:text-lg">{{ dday > 0 ? `D-${dday}` : dday === 0 ? 'D-DAY' : '종료' }}</b>
    </p>
    <Badge v-if="event" variant="warning">모의 · {{ event.label }}</Badge>
  </section>
</template>
