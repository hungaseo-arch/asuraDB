<script setup lang="ts">
// 과목 지도 그림 — 네이티브 <dialog> 라 Esc 로 닫히고, 닫으면 눌렀던 단추로 초점이 돌아간다.
// 제목이 있는 갈래는 차례가 있는 단계(실무·제도), 없는 갈래는 나란한 주제(정책·국토)다.
import { computed, ref } from 'vue';
import { ArrowRight, X } from 'lucide-vue-next';
import { H2, TEXT_BTN, chip } from '@/components/eia/ui';
import type { SubjectMap } from '@/lib/eiaStudy';

const props = defineProps<{ maps: SubjectMap[] }>();
const dialog = ref<HTMLDialogElement>();
const period = ref(1);
const map = computed(() => props.maps.find(m => m.period === period.value)!);
const sides = computed(() => [map.value.figure.before, map.value.figure.after]);

defineExpose({
  open(p = 1) {
    period.value = p;
    dialog.value?.showModal();
  },
});
</script>

<template>
  <dialog
    ref="dialog" aria-labelledby="eia-fig"
    class="m-auto max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-4xl overflow-y-auto overscroll-contain rounded-xl border border-border bg-card text-foreground shadow-2xl backdrop:bg-black/50"
    @click.self="dialog?.close()"
  >
    <div class="p-4 sm:p-6">
      <div class="flex items-center justify-between gap-3">
        <h2 id="eia-fig" :class="H2">과목 지도 그림 · {{ map.subject }}</h2>
        <button type="button" :class="[TEXT_BTN, '-mr-2 min-h-11 shrink-0']" @click="dialog?.close()"><X :size="16" aria-hidden="true" />닫기</button>
      </div>
      <div class="mt-2 flex flex-wrap gap-2" role="group" aria-label="과목">
        <button v-for="m in maps" :key="m.period" type="button" :aria-pressed="period === m.period" :class="chip(period === m.period)" @click="period = m.period">{{ m.subject }}</button>
      </div>

      <div class="mt-5 grid items-center gap-3 break-keep text-center text-sm md:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)_auto_minmax(0,1fr)]">
        <template v-for="(side, i) in sides" :key="i">
          <div :class="i ? 'md:order-last' : undefined">
            <h3 v-if="side.title" class="mb-2 font-semibold">{{ side.title }}</h3>
            <component :is="side.title ? 'ol' : 'ul'" :class="['grid gap-2', !side.title && 'max-md:grid-cols-2']">
              <li v-for="n in side.nodes" :key="n[0]" class="grid content-center rounded-lg bg-secondary px-3 py-2.5 text-secondary-foreground"><span v-for="l in n" :key="l">{{ l }}</span></li>
            </component>
          </div>
          <template v-if="!i">
            <div class="grid place-items-center text-primary" aria-hidden="true"><ArrowRight v-if="side.title" :size="20" class="max-md:rotate-90" /><span v-else class="h-5 w-0.5 bg-primary/40 md:h-0.5 md:w-6" /></div>
            <p class="grid rounded-lg bg-primary px-4 py-5 text-base font-semibold text-primary-foreground"><span v-for="l in map.figure.center" :key="l">{{ l }}</span></p>
            <div class="grid place-items-center text-primary" aria-hidden="true"><ArrowRight v-if="side.title" :size="20" class="max-md:rotate-90" /><span v-else class="h-5 w-0.5 bg-primary/40 md:h-0.5 md:w-6" /></div>
          </template>
        </template>
      </div>

      <dl class="mt-5 grid gap-x-4 gap-y-2 border-t border-border pt-4 text-sm sm:grid-cols-[6rem_minmax(0,1fr)]">
        <dt class="text-muted-foreground">중심 주제</dt><dd class="font-semibold">{{ map.center }}</dd>
        <dt class="text-muted-foreground">첫 문장</dt><dd class="max-w-[65ch]">{{ map.first }}</dd>
        <dt class="text-muted-foreground">시험 시간</dt><dd class="tabular-nums">{{ map.period }}교시 {{ map.time }}</dd>
      </dl>
      <p class="mt-3 text-xs text-muted-foreground">중심 주제와 첫 문장은 제안입니다.</p>
    </div>
  </dialog>
</template>
