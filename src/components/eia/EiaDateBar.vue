<script setup lang="ts">
// 날짜 띠 — 날짜가 바뀌어도 다시 만들지 않아 누르던 버튼에 포커스가 남는다
import { computed, nextTick, ref } from 'vue';
import { ChevronLeft, ChevronRight } from 'lucide-vue-next';
import Button from '@/components/ui/Button.vue';
import Badge from '@/components/ui/Badge.vue';
import { CARD } from '@/components/eia/ui';
import { addDays, daysBetween, shortDay, type EiaStudy } from '@/lib/eiaStudy';

const props = defineProps<{ data: EiaStudy; date: string; today: string }>();
const emit = defineEmits<{ date: [string] }>();

const title = ref<HTMLElement>();
const exam = computed(() => props.data.plan.exam);
const dday = computed(() => daysBetween(props.today, exam.value.date));
const event = computed(() => props.data.plan.events.find(e => e.days.includes(props.date)));
const away = computed(() => daysBetween(props.today, props.date));

async function toToday() {
  emit('date', props.today);
  await nextTick();
  title.value?.focus(); // 누른 버튼이 사라지므로 날짜로 옮긴다
}
</script>

<template>
  <section :class="[CARD, 'flex flex-wrap items-center gap-x-4 gap-y-2 py-3 sm:py-3']" aria-label="날짜">
    <div class="flex flex-wrap items-center gap-1">
      <Button variant="ghost" size="icon" aria-label="전날" @click="emit('date', addDays(date, -1))"><ChevronLeft /></Button>
      <h2 ref="title" tabindex="-1" aria-live="polite" class="min-w-24 rounded-md px-1 text-center text-lg font-bold tabular-nums sm:min-w-36">{{ shortDay(date) }}<span v-if="!away" class="ml-1.5 text-sm font-semibold text-primary">오늘</span></h2>
      <Button variant="ghost" size="icon" aria-label="다음 날" @click="emit('date', addDays(date, 1))"><ChevronRight /></Button>
    </div>
    <!-- 폰에서는 날짜와 같은 줄에 붙여 띠의 높이를 줄인다 -->
    <p class="ml-auto text-sm text-muted-foreground sm:order-last">
      필기 <span class="max-sm:sr-only">{{ shortDay(exam.date) }}</span>
      <b class="ml-1 text-lg tabular-nums text-foreground">{{ dday > 0 ? `D-${dday}` : dday === 0 ? 'D-DAY' : '종료' }}</b>
    </p>
    <div v-if="away" class="flex flex-wrap items-center gap-x-3 gap-y-1">
      <p class="text-sm text-muted-foreground">{{ away > 0 ? `${away}일 뒤 화면 미리 보기` : `${-away}일 전 화면` }}</p>
      <Button variant="outline" size="sm" @click="toToday">오늘로</Button>
    </div>
    <Badge v-if="event" variant="warning">모의 · {{ event.label }}</Badge>
  </section>
</template>
