<script setup lang="ts">
// 과목 지도 그림. 열린 과목은 주소(show=map-2)에 있다.
// 제목이 있는 갈래는 차례가 있는 단계(실무·제도), 없는 갈래는 나란한 주제(정책·국토)다.
import { computed } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ArrowRight } from 'lucide-vue-next';
import EiaDialog from '@/components/eia/EiaDialog.vue';
import { OWN, chip } from '@/components/eia/ui';
import { shortSubject, type SubjectMap } from '@/lib/eiaStudy';

const props = defineProps<{ maps: SubjectMap[] }>();
const route = useRoute();
const router = useRouter();
const shown = computed(() => Number(/^map-([1-4])$/.exec(String(route.query.show))?.[1] ?? 0));
const period = computed(() => shown.value || 1);
const map = computed(() => props.maps.find(m => m.period === period.value) ?? props.maps[0]);
const sides = computed(() => [map.value.figure.before, map.value.figure.after]);
const at = (p: number) => ({ query: { ...route.query, show: `map-${p}` } });
/** 과목을 바꾸는 것은 방문 기록에 남기지 않는다 — 뒤로 한 번이면 창이 닫힌다 */
const pick = (p: number) => void router.replace(at(p));

defineExpose({ open: (p = 1) => void router.push(at(p)) });
</script>

<template>
  <EiaDialog :on="!!shown" :label="`과목 지도 그림 · ${map.subject}`">
      <div class="mt-2 flex flex-wrap gap-2" role="group" aria-label="과목">
        <button v-for="m in maps" :key="m.period" type="button" :aria-pressed="period === m.period" :class="chip(period === m.period)" @click="pick(m.period)">{{ shortSubject(m.subject) }}</button>
      </div>

      <div class="mt-5 grid items-center gap-3 break-keep text-center text-sm md:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)_auto_minmax(0,1fr)]">
        <template v-for="(side, i) in sides" :key="i">
          <div :class="i ? 'md:order-last' : undefined">
            <h3 v-if="side.title" class="mb-2 font-semibold">{{ side.title }}</h3>
            <component :is="side.title ? 'ol' : 'ul'" :class="['grid gap-2', !side.title && 'max-md:grid-cols-[repeat(auto-fit,minmax(min(9rem,100%),1fr))]']">
              <li v-for="n in side.nodes" :key="n[0]" class="grid content-center rounded-lg border border-transparent bg-secondary px-3 py-2.5 text-secondary-foreground wrap-anywhere"><span v-for="l in n" :key="l">{{ l }}</span></li>
            </component>
          </div>
          <template v-if="!i">
            <div class="grid place-items-center text-primary" aria-hidden="true"><ArrowRight v-if="side.title" class="size-5 max-md:rotate-90" /><span v-else class="h-5 w-0.5 bg-primary/40 forced-colors:bg-[CanvasText] md:h-0.5 md:w-6" /></div>
            <p class="grid rounded-lg border border-transparent bg-primary px-4 py-5 text-base font-semibold text-primary-foreground"><span v-for="l in map.figure.center" :key="l">{{ l }}</span></p>
            <div class="grid place-items-center text-primary" aria-hidden="true"><ArrowRight v-if="side.title" class="size-5 max-md:rotate-90" /><span v-else class="h-5 w-0.5 bg-primary/40 forced-colors:bg-[CanvasText] md:h-0.5 md:w-6" /></div>
          </template>
        </template>
      </div>

      <dl class="mt-5 grid gap-x-4 gap-y-2 border-t border-border pt-4 text-sm sm:grid-cols-[6rem_minmax(0,1fr)]">
        <dt class="text-muted-foreground">중심 주제</dt><dd class="font-semibold">{{ map.center }}</dd>
        <dt class="text-muted-foreground">첫 문장</dt><dd class="max-w-[65ch]">{{ map.first }}</dd>
        <dt class="text-muted-foreground">시험 시간</dt><dd class="tabular-nums">{{ map.period }}교시 {{ map.time }}</dd>
      </dl>
      <p class="mt-3 text-xs text-muted-foreground">중심 주제와 첫 문장은 {{ OWN }}</p>
  </EiaDialog>
</template>
