<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { getSets, startImport, type AdminSet } from '../../adminApi'
import MoWindow from '../MoWindow.vue'

const emit = defineEmits<{ jobStarted: [jobId: string] }>()

const sets = ref<AdminSet[]>([])
const filter = ref('')
const error = ref('')
const loading = ref(true)
const startingCode = ref('')

onMounted(async () => {
  try {
    sets.value = await getSets()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
})

const filtered = computed(() => {
  const q = filter.value.trim().toLowerCase()
  const matches = q
    ? sets.value.filter(
        (s) => s.code.toLowerCase().includes(q) || s.name.toLowerCase().includes(q),
      )
    : sets.value
  return matches.slice(0, 60)
})

async function importSet(set: AdminSet) {
  startingCode.value = set.code
  error.value = ''
  try {
    const jobId = await startImport(set.code)
    emit('jobStarted', jobId)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    startingCode.value = ''
  }
}
</script>

<template>
  <MoWindow id="admin-sets" title="Sets" class="admin-window">
    <main class="panel">
      <input
        v-model="filter"
        type="search"
        class="admin-filter"
        placeholder="Filter sets by code or name…"
      />
      <div v-if="loading">Loading set list…</div>
      <div v-else class="admin-set-list">
        <div v-for="set in filtered" :key="set.code" class="admin-set-row">
          <div class="admin-set-info">
            <strong>{{ set.code }}</strong> {{ set.name }}
            <span class="admin-muted">
              {{ set.releaseDate }} · {{ set.type }} · {{ set.totalSetSize }} cards
            </span>
          </div>
          <button
            type="button"
            class="action-btn"
            :class="{ primary: !set.installed }"
            :disabled="startingCode !== ''"
            @click="importSet(set)"
          >
            {{ startingCode === set.code ? 'Starting…' : set.installed ? 'Update' : 'Import' }}
          </button>
        </div>
        <div v-if="!filtered.length" class="admin-muted">No sets match.</div>
      </div>
      <div v-if="error" class="error-message">{{ error }}</div>
    </main>
  </MoWindow>
</template>

<style scoped lang="scss">
.admin-filter {
  width: 100%;
  box-sizing: border-box;
  padding: 0.4rem 0.5rem;
  margin-bottom: 0.5rem;
  border: 1px solid var(--black);
  font: inherit;
  background: var(--white);
}

.admin-set-list {
  max-height: 20rem;
  overflow-y: auto;
  border: 1px solid var(--gray3);
  background: var(--white);
}

.admin-set-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  padding: 0.35rem 0.5rem;
  border-bottom: 1px solid var(--gray2);

  .admin-set-info {
    min-width: 0;
    overflow-wrap: anywhere;
  }

  .action-btn {
    flex: 0 0 auto;
    width: auto;
    min-width: 5.5rem;
    height: auto;
    min-height: 40px;
  }
}

.admin-muted {
  color: var(--gray4);
}

.admin-set-info .admin-muted {
  display: block;
}
</style>
