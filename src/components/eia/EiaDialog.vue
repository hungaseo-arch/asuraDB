<script setup lang="ts">
// 환평준비의 창 — 네이티브 <dialog> 라 Esc 로 닫히고, 닫으면 눌렀던 단추로 초점이 돌아간다.
// 열린 창을 주소(show=)에 두어 뒤로 가기로 닫히고, 앞으로 가기와 새로고침에는 다시 열린다.
import { ref, useId, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { X } from 'lucide-vue-next';
import { H2, SMALL_BTN } from '@/components/eia/ui';

const props = defineProps<{ on: boolean; label: string }>();
const route = useRoute();
const router = useRouter();
const dialog = ref<HTMLDialogElement>();
const titleId = useId(); // 도움말과 지도 창이 한 화면에 같이 있다

watch([() => props.on, dialog], ([on, el]) => {
  if (!el || on === el.open) return;
  if (on) el.showModal(); else el.close();
}, { flush: 'post', immediate: true });

/** 단추 · Esc · 바깥을 눌러 닫혔을 때 주소도 맞춘다. 창을 열며 남긴 방문 기록이 있으면 그것을 거둔다 */
function onClose() {
  if (!props.on) return;
  const back = history.state?.back;
  if (typeof back === 'string' && !back.includes('show=')) { router.back(); return; }
  void router.replace({ query: { ...route.query, show: undefined } });
}
</script>

<template>
  <dialog
    ref="dialog" :aria-labelledby="titleId"
    class="m-auto max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-4xl overflow-y-auto overscroll-contain rounded-xl border border-border bg-card text-foreground shadow-2xl backdrop:bg-foreground/50"
    @click.self="dialog?.close()" @close="onClose"
  >
    <div class="p-4 break-keep sm:p-6">
      <div class="flex items-start justify-between gap-3">
        <h2 :id="titleId" :class="[H2, 'min-w-0 flex-1 self-center']">{{ label }}</h2>
        <button type="button" :class="[SMALL_BTN, 'shrink-0']" @click="dialog?.close()"><X class="size-4" aria-hidden="true" />닫기</button>
      </div>
      <slot />
    </div>
  </dialog>
</template>
