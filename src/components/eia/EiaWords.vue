<script setup lang="ts">
// 펼친 단계에 나오는 말의 뜻 — 도움말 창까지 가지 않고 그 자리에서 연다.
// 날마다 나오는 것이 달라 단계 이름으로 정하지 않고 실제로 나온 글을 본다.
import { onMounted, onUnmounted, ref } from 'vue';
import { ChevronDown } from 'lucide-vue-next';
import { wordsIn, type Word } from '@/components/eia/words';

const root = ref<HTMLElement>();
const list = ref<Word[]>([]);
const look = () => {
  const now = wordsIn(root.value?.closest('li'));
  if (now.map(w => w.term).join() !== list.value.map(w => w.term).join()) list.value = now;
};
const watcher = new MutationObserver(look);
onMounted(() => {
  look();
  watcher.observe(root.value!.parentElement!, { childList: true, subtree: true });
});
onUnmounted(() => watcher.disconnect());
</script>

<template>
  <div ref="root" data-words class="empty:hidden">
    <details v-if="list.length" class="group max-w-[65ch]">
      <summary class="inline-flex min-h-6 cursor-pointer list-none items-center gap-1 rounded-sm text-xs text-muted-foreground hover:text-foreground pointer-coarse:min-h-11 [&::-webkit-details-marker]:hidden">
        낱말 뜻 {{ list.length }}개<ChevronDown class="size-3.5 shrink-0 transition-transform group-open:rotate-180" aria-hidden="true" />
      </summary>
      <dl class="mt-1 divide-y divide-border rounded-lg bg-secondary px-3 text-secondary-foreground">
        <div v-for="w in list" :key="w.term" class="py-2"><dt class="font-medium">{{ w.term }}</dt><dd>{{ w.what }}</dd></div>
      </dl>
    </details>
  </div>
</template>
