<script setup lang="ts">
// 채점표가 없는 날(240분판 · 모의)의 채점 — 볼 것을 읽고 바로 점수를 적는다. 기록 단계의 점수 칸과 같은 값이다.
import { computed } from 'vue';
import EiaFix from '@/components/eia/EiaFix.vue';
import EiaSaid from '@/components/eia/EiaSaid.vue';
import { NOT_SENT } from '@/components/eia/ui';
import type { EiaDay } from '@/components/eia/useEiaDay';
import type { Scoring } from '@/lib/eiaStudy';

const props = defineProps<{ day: EiaDay; scoring: Scoring[] }>();
const mock = props.day.kind === 'mock';
const list = computed(() => props.scoring.map(s => ({ ...s, field: mock ? undefined : props.day.scoreFields.value.find(f => f.label.startsWith(s.name)) })));
const alone = computed(() => (mock ? props.day.scoreFields.value : []));
const alerts = computed(() => [...list.value.flatMap(s => s.field ?? []), ...alone.value].flatMap(f => (props.day.errorOf(f) ? [`${f.label} : ${props.day.errorOf(f)}`] : [])));
</script>

<template>
  <div class="space-y-4">
    <EiaSaid :list="alerts" />
    <section v-for="s in list" :key="s.name">
      <h4 class="font-semibold">{{ s.name }} <span class="font-normal text-muted-foreground">{{ mock ? s.mock : s.field?.label.split(' ').at(-1)?.replace('/', '') + '점 만점' }}</span></h4>
      <ul class="mt-1 max-w-[65ch] list-disc space-y-0.5 pl-5"><li v-for="c in s.checks" :key="c">{{ c }}</li></ul>
      <div v-if="s.field" class="form-field mt-2 w-32 max-w-full">
        <label :for="`eia-g-${s.field.id}`">{{ s.field.label }}</label>
        <input
          :id="`eia-g-${s.field.id}`" :value="day.rawOf(s.field)" type="text" inputmode="decimal" autocomplete="off"
          :aria-invalid="!!day.errorOf(s.field)" :aria-describedby="`eia-g-${s.field.id}-h`"
          @input="day.setNumber(s.field, ($event.target as HTMLInputElement).value)"
        >
      </div>
      <p v-if="s.field" :id="`eia-g-${s.field.id}-h`" class="mt-1 pl-3 text-xs text-destructive empty:hidden">{{ day.errorOf(s.field) ? day.errorOf(s.field) + NOT_SENT : '' }}</p>
      <div v-if="s.field && day.errorOf(s.field)" class="pl-3"><EiaFix :value="day.rawOf(s.field)" :max="s.field.max" :unit="s.field.unit" :to="`eia-g-${s.field.id}`" @fix="v => day.setNumber(s.field!, v)" /></div>
    </section>
    <div v-if="alone.length" class="flex flex-wrap gap-x-8 gap-y-3">
      <div v-for="f in alone" :key="f.id" class="min-w-0">
        <div class="form-field w-40 max-w-full">
          <label :for="`eia-g-${f.id}`">{{ f.label }}</label>
          <input
            :id="`eia-g-${f.id}`" :value="day.rawOf(f)" type="text" inputmode="decimal" autocomplete="off"
            :aria-invalid="!!day.errorOf(f)" :aria-describedby="`eia-g-${f.id}-h`"
            @input="day.setNumber(f, ($event.target as HTMLInputElement).value)"
          >
        </div>
        <p :id="`eia-g-${f.id}-h`" class="mt-1 pl-3 text-xs text-destructive empty:hidden">{{ day.errorOf(f) ? day.errorOf(f) + NOT_SENT : '' }}</p>
        <div v-if="day.errorOf(f)" class="pl-3"><EiaFix :value="day.rawOf(f)" :max="f.max" :unit="f.unit" :to="`eia-g-${f.id}`" @fix="v => day.setNumber(f, v)" /></div>
      </div>
    </div>
    <p class="text-muted-foreground">여기 적은 점수는 기록 단계에 그대로 들어갑니다.</p>
  </div>
</template>
