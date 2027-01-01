<script setup lang="ts">
// 오늘 순서의 한 단계 — 머리를 누르면 펼쳐지고 그 안에 할 일이 모두 들어 있다
import { Check, ChevronDown } from 'lucide-vue-next';
import Badge from '@/components/ui/Badge.vue';
import { cn } from '@/lib/utils';
import type { Step } from '@/components/eia/useEiaDay';

defineProps<{ step: Step; no: number; open: boolean; done: boolean; now: boolean }>();
defineEmits<{ toggle: [] }>();
</script>

<template>
  <li>
    <h3>
      <button
        :id="`eia-step-${step.key}`" type="button" :aria-expanded="open" :aria-controls="open ? `eia-body-${step.key}` : undefined"
        class="flex w-full items-center gap-3 rounded-lg px-4 py-3 text-left transition-colors hover:bg-secondary focus-visible:outline-offset-[-2px] sm:px-5"
        @click="$emit('toggle')"
      >
        <span
          :class="cn('grid size-7 shrink-0 place-items-center rounded-full text-sm font-bold tabular-nums',
                     done ? 'bg-primary-soft text-primary' : now ? 'bg-primary text-primary-foreground' : 'bg-secondary text-secondary-foreground')"
        ><Check v-if="done" :size="16" aria-hidden="true" /><template v-else>{{ no }}</template></span>
        <span class="flex min-w-0 flex-1 flex-wrap items-baseline gap-x-3">
          <span :class="cn('text-sm font-semibold', done && 'font-medium text-muted-foreground')">{{ step.name }}</span>
          <span v-if="step.min" class="text-sm tabular-nums text-muted-foreground">{{ step.min }}분</span>
          <span v-if="done" class="text-sm text-muted-foreground">끝냄</span>
          <span v-else class="w-full text-sm font-normal text-muted-foreground sm:w-auto">{{ step.hint }}</span>
        </span>
        <Badge v-if="now" variant="info" class="shrink-0">지금</Badge>
        <ChevronDown :size="16" :class="cn('shrink-0 text-muted-foreground transition-transform', open && 'rotate-180')" aria-hidden="true" />
      </button>
    </h3>
    <div v-if="open" :id="`eia-body-${step.key}`" class="space-y-4 px-4 pb-5 pt-1 text-sm sm:pl-15 sm:pr-5"><slot /></div>
  </li>
</template>
