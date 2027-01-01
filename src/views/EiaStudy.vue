<script setup lang="ts">
// 환평준비 — 본인 계정 전용 학습 관리 화면(오늘 · 계획 · 자료).
// 화면은 노트 사본을 보여 주기만 한다. 기록은 한 줄 문안으로 만들어 기존 경로(봇)로 보낸다.
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import PageHeader from '@/components/PageHeader.vue';
import Button from '@/components/ui/Button.vue';
import DataState from '@/components/ui/DataState.vue';
import EiaDateBar from '@/components/eia/EiaDateBar.vue';
import EiaToday from '@/components/eia/EiaToday.vue';
import EiaPlan from '@/components/eia/EiaPlan.vue';
import EiaMaterials from '@/components/eia/EiaMaterials.vue';
import EiaPlayer from '@/components/eia/EiaPlayer.vue';
import { isUnsent, pruneDrafts } from '@/lib/eiaDraft';
import { loadEiaStudy, shortDay, type EiaStudy } from '@/lib/eiaStudy';
import { formatWibShort, wibDate } from '@/lib/datetime';
import { cn, errMsg } from '@/lib/utils';

const TABS = [
  { key: 'today', label: '오늘' },
  { key: 'plan', label: '계획' },
  { key: 'materials', label: '자료' },
] as const;
type TabKey = typeof TABS[number]['key'];

const route = useRoute();
const router = useRouter();

const data = ref<EiaStudy | null>(null);
const loading = ref(true);
const error = ref<string | null>(null);
const today = ref(wibDate());

const tab = computed<TabKey>(() => TABS.find(t => t.key === route.query.tab)?.key ?? 'today');
const date = computed(() => {
  const d = route.query.d;
  return typeof d === 'string' && /^\d{4}-\d\d-\d\d$/.test(d) && !Number.isNaN(Date.parse(d)) ? d : today.value;
});

/** 탭 이동은 방문 기록에 남겨 뒤로 가기로 돌아오고, 날짜를 하루씩 넘기는 것은 남기지 않는다 */
function go(next: { tab?: TabKey; d?: string }) {
  const t = next.tab ?? tab.value;
  const d = next.d ?? date.value;
  const query = { ...(t !== 'today' && { tab: t }), ...(d !== today.value && { d }) };
  return t === tab.value ? router.replace({ query }) : router.push({ query });
}

// ── 탭: 화살표 · Home · End 로 옮긴다 ──
async function onTabKey(e: KeyboardEvent) {
  const i = TABS.findIndex(t => t.key === tab.value);
  const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: TABS.length - 1 }[e.key];
  if (to === undefined) return;
  e.preventDefault();
  const key = TABS[(to + TABS.length) % TABS.length].key;
  await go({ tab: key });
  await nextTick();
  document.getElementById(`eia-tab-${key}`)?.focus();
}

// ── 화면을 켜 둔 채 자정을 넘기면 오늘을 바꾼다. 보내지 않은 기록이 있으면 그 날짜에 머문다 ──
const held = ref('');
async function checkDay() {
  const now = wibDate();
  if (now === today.value) return;
  const before = today.value;
  const stay = date.value === before && isUnsent(before);
  held.value = stay ? before : '';
  // 주소에 날짜를 먼저 박아 둔다. 오늘부터 바꾸면 화면이 새 날로 갔다가 돌아오며 펼친 단계와 쓰던 칸을 잃는다
  if (stay) await router.replace({ query: { ...route.query, d: before } });
  today.value = now;
  if (!stay && route.query.d === now) void go({ d: now });
}

async function load() {
  loading.value = true;
  error.value = null;
  void checkDay();
  try {
    data.value = await loadEiaStudy();
  } catch (e) {
    data.value = null;
    error.value = errMsg(e);
  } finally {
    loading.value = false;
  }
}

let timer = 0;
onMounted(() => {
  pruneDrafts(today.value);
  void load();
  timer = window.setInterval(checkDay, 60_000);
  window.addEventListener('focus', checkDay);
  document.addEventListener('visibilitychange', checkDay);
  window.addEventListener('asura:refresh', load);
});
onUnmounted(() => {
  window.clearInterval(timer);
  window.removeEventListener('focus', checkDay);
  document.removeEventListener('visibilitychange', checkDay);
  window.removeEventListener('asura:refresh', load);
});
</script>

<template>
  <div class="mx-auto max-w-6xl space-y-4 p-4 break-keep wrap-break-word sm:p-6">
    <PageHeader title="환평준비">
      <template #subtitle>
        <p v-if="data" class="text-xs text-muted-foreground">노트 사본 {{ formatWibShort(data.builtAt) }} 기준</p>
      </template>
      <template #controls>
        <div class="flex gap-1 rounded-lg border border-border bg-card p-1" role="tablist" aria-label="환평준비 화면" @keydown="onTabKey">
          <button
            v-for="t in TABS" :id="`eia-tab-${t.key}`" :key="t.key" type="button" role="tab" aria-controls="eia-panel"
            :aria-selected="tab === t.key" :tabindex="tab === t.key ? 0 : -1"
            :class="cn('min-h-9 rounded-md px-4 py-1.5 text-sm font-medium transition-colors pointer-coarse:min-h-11',
                       tab === t.key ? 'bg-primary-soft font-semibold text-primary' : 'text-foreground hover:bg-secondary')"
            @click="go({ tab: t.key })"
          >{{ t.label }}</button>
        </div>
      </template>
    </PageHeader>

    <div id="eia-panel" role="tabpanel" :aria-labelledby="`eia-tab-${tab}`">
      <DataState :loading="loading && !data" :error="error" skeleton-class="h-64" @retry="load">
        <template v-if="data">
          <div v-if="tab === 'today'" class="space-y-4">
            <div v-if="held && held === date" role="status" class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-warning-border bg-warning-soft px-4 py-3 text-sm text-foreground sm:px-5">
              <p>{{ shortDay(today) }}이 되었습니다. {{ shortDay(held) }} 기록을 아직 복사하지 않아 이 화면을 그대로 두었습니다.</p>
              <Button variant="outline" size="sm" @click="go({ d: today })">{{ shortDay(today) }} 화면으로</Button>
            </div>
            <EiaDateBar :data="data" :date="date" :today="today" @date="d => go({ d })" />
            <EiaToday
              :key="date + data.builtAt" :data="data" :date="date" :today="today"
              @date="d => go({ d })" @materials="go({ tab: 'materials' })" @plan="go({ tab: 'plan' })"
            />
          </div>
          <EiaPlan v-else-if="tab === 'plan'" :data="data" :today="today" @date="d => go({ tab: 'today', d })" />
          <EiaMaterials v-else :data="data" />
        </template>
      </DataState>
    </div>
    <EiaPlayer v-if="data" :data="data" />
  </div>
</template>
