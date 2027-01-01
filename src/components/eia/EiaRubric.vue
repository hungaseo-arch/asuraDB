<script setup lang="ts">
// 채점표 — 칸을 모두 채우면 합계가 기록 단계의 점수로 들어간다
import { computed } from 'vue';
import { numberError } from '@/lib/eiaDraft';
import type { EiaDay } from '@/components/eia/useEiaDay';

const props = defineProps<{ day: EiaDay }>();
const list = computed(() => props.day.questions.value.map(q => ({ ...q, rubric: props.day.rubricOf(q.code) })));
const errorAt = (code: string, i: number, max: number) => numberError(props.day.draft.marks[`${code}:${i}`], max, '점');
</script>

<template>
  <div class="space-y-5">
    <section v-for="q in list" :key="q.code">
      <h4 class="flex flex-wrap items-baseline gap-x-3 text-sm font-semibold">
        {{ day.codeName(q.code) }}
        <span class="font-normal text-muted-foreground">훈련용 배점 {{ q.points }}점<template v-if="q.rubric?.basis"> · {{ q.rubric.basis }}</template></span>
      </h4>
      <ul class="mt-1 divide-y divide-border">
        <li v-for="(r, i) in q.rubric?.rows" :key="i" class="flex flex-wrap items-center justify-end gap-x-3 gap-y-1 py-1.5">
          <label :for="`eia-mark-${q.code}-${i}`" class="min-w-0 flex-1 basis-48">{{ r.what }}<span class="sr-only">, {{ r.points }}점까지</span></label>
          <span class="flex shrink-0 items-center gap-1.5 tabular-nums">
            <input
              :id="`eia-mark-${q.code}-${i}`" v-model="day.draft.marks[`${q.code}:${i}`]" type="text" inputmode="numeric" autocomplete="off"
              :aria-invalid="!!errorAt(q.code, i, r.points)" :aria-describedby="errorAt(q.code, i, r.points) ? `eia-mark-e-${q.code}-${i}` : undefined"
              class="h-9 w-14 rounded-md border border-transparent bg-secondary px-2 text-right text-sm text-secondary-foreground hover:bg-[#F0F0F0] focus:bg-card focus:outline-2 focus:outline-ring aria-invalid:border-destructive pointer-coarse:h-11 pointer-coarse:text-base"
            >/ {{ r.points }}
          </span>
          <p v-if="errorAt(q.code, i, r.points)" :id="`eia-mark-e-${q.code}-${i}`" class="w-full text-right text-xs text-destructive">{{ errorAt(q.code, i, r.points) }}</p>
        </li>
      </ul>
      <p class="mt-1 text-right font-semibold tabular-nums">합계 {{ day.markSum(day.draft, q.code) || '–' }} / {{ q.points }}</p>
    </section>
    <p class="text-muted-foreground">칸을 모두 채우면 합계가 기록 단계의 점수로 들어갑니다.</p>

    <section v-if="day.sheet?.refs && list.some(q => q.code[0] === '제')">
      <h4 class="text-sm font-semibold">기한·요건 대조</h4>
      <dl class="mt-1 divide-y divide-border">
        <div v-for="r in day.sheet.refs" :key="r[0]" class="grid gap-x-4 py-2 sm:grid-cols-[10rem_minmax(0,1fr)]">
          <dt class="font-medium">{{ r[0] }}</dt>
          <dd>{{ r[1] }} <span class="text-muted-foreground">({{ r[2] }})</span></dd>
        </div>
      </dl>
    </section>
  </div>
</template>
