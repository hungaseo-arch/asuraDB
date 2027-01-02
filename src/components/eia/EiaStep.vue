<script setup lang="ts">
// 오늘 순서의 한 단계 — 머리를 누르면 펼쳐지고 그 안에 할 일이 모두 들어 있다
import { Check, ChevronDown } from 'lucide-vue-next';
import Badge from '@/components/ui/Badge.vue';
import { cn } from '@/lib/utils';
import type { Step } from '@/components/eia/useEiaDay';

defineProps<{ step: Step; no: number; open: boolean; done: boolean; now: boolean; /** 재는 중인 시간. 화면에서 흐르는 시간은 여기 한 곳에만 보인다 */ clock?: { text: string; late: boolean }; /** 끝낸 단계에 남길 한 줄 — 잰 시간 · 점수 · 빈칸 */ result?: string }>();
defineEmits<{ toggle: [] }>();
</script>

<template>
  <li>
    <!-- 재는 동안은 아래로 내려가도 시간이 보이게 머리를 위에 붙여 둔다 -->
    <h3 :class="clock && open && 'z-10 bg-card [@media(min-height:30rem)]:sticky [@media(min-height:30rem)]:top-0'">
      <button
        :id="`eia-step-${step.key}`" type="button" :aria-expanded="open" :aria-controls="open ? `eia-body-${step.key}` : undefined"
        class="relative flex w-full flex-wrap items-center gap-x-3 gap-y-1 rounded-lg py-3 pl-4 pr-11 text-left transition-colors hover:bg-secondary focus-visible:outline-offset-[-2px] sm:pl-5 sm:pr-12"
        @click="$emit('toggle')"
      >
        <span
          :class="cn('grid size-7 shrink-0 place-items-center rounded-full text-sm font-bold tabular-nums',
                     done ? 'bg-primary-soft text-primary' : now ? 'bg-primary text-primary-foreground' : 'bg-secondary text-secondary-foreground')"
        ><Check v-if="done" class="size-4" aria-hidden="true" /><template v-else>{{ no }}</template></span>
        <!-- 글자를 키워 자리가 모자라면 글이 세로로 쪼개지지 않고 다음 줄로 내려간다 -->
        <span :class="cn('flex min-w-0 max-w-full flex-1 basis-32 flex-wrap items-baseline gap-x-3', clock && open && 'basis-20')">
          <span :class="cn('text-sm font-semibold', done && 'font-medium text-muted-foreground')">{{ step.name }}</span>
          <span v-if="step.min && !done" class="text-sm tabular-nums text-muted-foreground">{{ step.min }}분</span>
          <span v-if="done" class="text-sm tabular-nums text-muted-foreground">{{ result || '끝냄' }}</span>
          <span v-else :class="cn('w-full text-sm font-normal text-muted-foreground sm:w-auto', clock && open && 'hidden sm:inline')">{{ step.hint }}</span>
        </span>
        <Badge v-if="clock" :variant="clock.late ? 'warning' : 'info'" class="max-w-full text-sm tabular-nums">{{ clock.text }}</Badge>
        <Badge v-else-if="now" variant="info" class="shrink-0">지금</Badge>
        <ChevronDown :class="cn('absolute right-4 top-1/2 size-4 -translate-y-1/2 text-muted-foreground transition-transform sm:right-5', open && 'rotate-180')" aria-hidden="true" />
      </button>
    </h3>
    <div v-if="open" :id="`eia-body-${step.key}`" :class="['space-y-4 px-4 pb-5 pt-1 text-sm sm:pl-15 sm:pr-5', clock && '[&_:is(a,button,input,textarea,summary)]:scroll-mt-24']"><slot /></div>
  </li>
</template>
