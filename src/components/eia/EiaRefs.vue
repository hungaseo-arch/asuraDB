<script setup lang="ts">
// 볼 자료 목록 — 종류별로 묶는다. 한 줄을 누르면 그 카드·문항 위치가 새 탭에 바로 열린다
import { computed } from 'vue';
import EiaLink from '@/components/eia/EiaLink.vue';
import { refRows } from '@/components/eia/refs';
import type { EiaStudy, Refs } from '@/lib/eiaStudy';

const props = defineProps<{ data: EiaStudy; refs: Partial<Refs> }>();

const groups = computed(() => {
  const out: { kind: string; rows: ReturnType<typeof refRows> }[] = [];
  for (const r of refRows(props.data, props.refs)) {
    if (out.at(-1)?.kind !== r.kind) out.push({ kind: r.kind, rows: [] });
    out.at(-1)!.rows.push(r);
  }
  return out;
});
</script>

<template>
  <dl class="divide-y divide-border text-sm">
    <div v-for="g in groups" :key="g.kind" class="flex flex-wrap gap-x-3 py-2.5 pointer-coarse:py-1">
      <dt class="w-20 shrink-0 leading-6 text-muted-foreground pointer-coarse:leading-11">{{ g.kind }}</dt>
      <dd class="min-w-0 flex-1 basis-40">
        <ul class="space-y-1.5 pointer-coarse:space-y-0">
          <li v-for="r in g.rows" :key="r.key"><EiaLink :href="r.href">{{ r.text }}</EiaLink></li>
        </ul>
      </dd>
    </div>
  </dl>
</template>
