<script setup lang="ts">
// 환평준비 — 본인 계정 전용 학습 관리 화면(오늘 · 계획 · 자료).
// 화면은 노트 사본을 보여 주기만 한다. 기록은 한 줄 문안으로 만들어 기존 경로(봇)로 보낸다.
import { computed, onMounted, onUnmounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import PageHeader from '@/components/PageHeader.vue';
import DataState from '@/components/ui/DataState.vue';
import EiaToday from '@/components/eia/EiaToday.vue';
import EiaPlan from '@/components/eia/EiaPlan.vue';
import EiaMaterials from '@/components/eia/EiaMaterials.vue';
import { loadEiaStudy, openFromLink, type EiaStudy } from '@/lib/eiaStudy';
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

function setQuery(next: { tab?: TabKey; d?: string }) {
  const t = next.tab ?? tab.value;
  const d = next.d ?? date.value;
  void router.replace({ query: { ...(t !== 'today' && { tab: t }), ...(d !== today.value && { d }) } });
}

async function load() {
  loading.value = true;
  error.value = null;
  today.value = wibDate();
  try {
    if (await openFromLink(route.query.open, route.query.at)) return;
    data.value = await loadEiaStudy();
  } catch (e) {
    data.value = null;
    error.value = errMsg(e);
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  void load();
  window.addEventListener('asura:refresh', load);
});
onUnmounted(() => window.removeEventListener('asura:refresh', load));
</script>

<template>
  <div class="mx-auto max-w-6xl space-y-4 p-4 sm:p-6">
    <PageHeader title="환평준비">
      <template #subtitle>
        <p v-if="data" class="text-xs text-muted-foreground">노트 사본 {{ formatWibShort(data.builtAt) }} 기준</p>
      </template>
      <template #controls>
        <div class="flex gap-1 rounded-lg border border-border bg-card p-1" role="tablist" aria-label="환평준비 화면">
          <button
            v-for="t in TABS" :key="t.key" type="button" role="tab" :aria-selected="tab === t.key"
            :class="cn('rounded-md px-4 py-1.5 text-sm font-medium transition-colors',
                       tab === t.key ? 'bg-primary-soft font-semibold text-primary' : 'text-foreground/80 hover:bg-secondary')"
            @click="setQuery({ tab: t.key })"
          >{{ t.label }}</button>
        </div>
      </template>
    </PageHeader>

    <DataState :loading="loading && !data" :error="error" skeleton-class="h-64" @retry="load">
      <template v-if="data">
        <EiaToday v-if="tab === 'today'" :key="date" :data="data" :date="date" :today="today" @date="d => setQuery({ d })" @materials="setQuery({ tab: 'materials' })" />
        <EiaPlan v-else-if="tab === 'plan'" :data="data" :today="today" />
        <EiaMaterials v-else :data="data" />
      </template>
    </DataState>
  </div>
</template>
