<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { getOverview, logout, runValidation, type AdminOverview, type ValidationResult } from '../../adminApi'
import MoWindow from '../MoWindow.vue'

const emit = defineEmits<{ loggedOut: [] }>()

const overview = ref<AdminOverview | null>(null)
const validation = ref<ValidationResult | null>(null)
const validating = ref(false)
const error = ref('')

async function refresh() {
  try {
    overview.value = await getOverview()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
}

async function validate() {
  validating.value = true
  error.value = ''
  try {
    validation.value = await runValidation()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    validating.value = false
  }
}

async function doLogout() {
  await logout().catch(() => undefined)
  emit('loggedOut')
}

onMounted(refresh)
defineExpose({ refresh })
</script>

<template>
  <MoWindow id="admin-overview" title="Library" class="admin-window">
    <main class="panel">
      <div v-if="!overview">Loading…</div>
      <template v-else>
        <div class="admin-stats">
          <div v-for="(count, type) in overview.cardsByType" :key="type" class="admin-stat">
            <span class="admin-stat-label">{{ type }}</span>
            <span class="admin-stat-value">{{ count }}</span>
          </div>
          <div class="admin-stat">
            <span class="admin-stat-label">tokens</span>
            <span class="admin-stat-value">{{ overview.totalTokens }}</span>
          </div>
        </div>

        <div class="admin-installed">
          <strong>Imported sets ({{ Object.keys(overview.installedSets).length }}):</strong>
          <span v-if="!Object.keys(overview.installedSets).length"> none recorded yet</span>
          <div
            v-for="(set, code) in overview.installedSets"
            :key="code"
            class="admin-installed-set"
          >
            {{ code }} — {{ set.name }}
            <span class="admin-muted">({{ set.importedAt?.slice(0, 10) }})</span>
          </div>
        </div>

        <div class="card-actions">
          <button type="button" class="action-btn" :disabled="validating" @click="validate">
            {{ validating ? 'Checking…' : 'Validate library' }}
          </button>
          <button type="button" class="action-btn" @click="doLogout">Log out</button>
        </div>

        <div v-if="validation" class="card-rules-text">
          {{ validation.totalEntries }} entries, {{ validation.missingImages }} without an image.
          <template v-if="validation.sample.length">
            First missing: {{ validation.sample.slice(0, 5).join('; ') }}
          </template>
        </div>
      </template>
      <div v-if="error" class="error-message">{{ error }}</div>
    </main>
  </MoWindow>
</template>

<style scoped lang="scss">
.admin-stats {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(7rem, 1fr));
  gap: 0.25rem;
  margin-bottom: 0.75rem;

  .admin-stat {
    display: flex;
    justify-content: space-between;
    border: 1px solid var(--gray3);
    padding: 0.25rem 0.5rem;
    background: var(--white);
  }

  .admin-stat-label {
    text-transform: capitalize;
    color: var(--gray4);
  }
}

.admin-installed {
  margin-bottom: 0.75rem;

  .admin-installed-set {
    padding: 0.1rem 0;
  }
}

.admin-muted {
  color: var(--gray4);
}
</style>
