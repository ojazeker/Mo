<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { getJobLog, getJobs, startImport, type JobRecord } from '../../adminApi'
import MoWindow from '../MoWindow.vue'

/**
 * Import job history with live status: while a job is running, the list and
 * the selected job's log are polled every 2 s. Failed or interrupted jobs
 * can be retried (imports are incremental, so a retry resumes safely).
 */

const props = defineProps<{ refreshToken: number }>()
const emit = defineEmits<{ jobFinished: [] }>()

const jobsList = ref<JobRecord[]>([])
const jobRunning = ref(false)
const selectedId = ref('')
const logText = ref('')
const error = ref('')
const retrying = ref(false)

let timer: ReturnType<typeof setInterval> | undefined
let wasRunning = false

async function refresh() {
  try {
    const data = await getJobs()
    jobsList.value = data.jobs
    jobRunning.value = data.jobRunning
    if (wasRunning && !data.jobRunning) emit('jobFinished')
    wasRunning = data.jobRunning
    if (!selectedId.value && data.jobs.length) selectedId.value = data.jobs[0].id
    if (selectedId.value) {
      logText.value = await getJobLog(selectedId.value)
    }
    error.value = ''
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
  schedule()
}

function schedule() {
  clearInterval(timer)
  if (jobRunning.value) {
    timer = setInterval(refresh, 2000)
  }
}

async function select(job: JobRecord) {
  selectedId.value = job.id
  logText.value = await getJobLog(job.id).catch(() => '')
}

function selectedJob(): JobRecord | undefined {
  return jobsList.value.find((j) => j.id === selectedId.value)
}

async function retry(job: JobRecord) {
  retrying.value = true
  error.value = ''
  try {
    await startImport(job.setCode)
    await refresh()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    retrying.value = false
  }
}

watch(() => props.refreshToken, refresh)
onMounted(refresh)
onBeforeUnmount(() => clearInterval(timer))
</script>

<template>
  <MoWindow id="admin-jobs" title="Import Jobs" class="admin-window">
    <main class="panel">
      <div v-if="!jobsList.length" class="admin-muted">No import jobs yet.</div>
      <div v-else class="admin-job-list">
        <button
          v-for="job in jobsList.slice(0, 10)"
          :key="job.id"
          type="button"
          class="admin-job-row"
          :class="{ selected: job.id === selectedId }"
          @click="select(job)"
        >
          <span>{{ job.setCode }} <span class="admin-muted">{{ job.createdAt?.slice(0, 16).replace('T', ' ') }}</span></span>
          <span class="admin-job-status" :data-status="job.status">{{ job.status }}</span>
        </button>
      </div>

      <template v-if="selectedJob()">
        <div v-if="selectedJob()!.summary?.setName" class="card-rules-text">
          {{ selectedJob()!.summary.setName }}: {{ selectedJob()!.summary.imagesAdded }} image(s),
          {{ selectedJob()!.summary.indexEntriesAdded }} card entrie(s),
          {{ selectedJob()!.summary.tokensAdded }} token(s) added;
          {{ selectedJob()!.summary.skipped }} already present;
          {{ (selectedJob()!.summary.failedCards ?? []).length + (selectedJob()!.summary.failedTokens ?? []).length }} failed.
        </div>
        <div v-if="selectedJob()!.error" class="error-message">{{ selectedJob()!.error }}</div>
        <div
          v-if="['failed', 'interrupted'].includes(selectedJob()!.status)"
          class="card-actions"
        >
          <button type="button" class="action-btn primary" :disabled="retrying || jobRunning" @click="retry(selectedJob()!)">
            {{ retrying ? 'Retrying…' : 'Retry import' }}
          </button>
        </div>
        <pre v-if="logText" class="admin-log">{{ logText }}</pre>
      </template>

      <div v-if="error" class="error-message">{{ error }}</div>
    </main>
  </MoWindow>
</template>

<style scoped lang="scss">
.admin-job-list {
  border: 1px solid var(--gray3);
  background: var(--white);
  margin-bottom: 0.5rem;
}

.admin-job-row {
  display: flex;
  width: 100%;
  justify-content: space-between;
  gap: 0.5rem;
  padding: 0.35rem 0.5rem;
  border: 0;
  border-bottom: 1px solid var(--gray2);
  background: transparent;
  font: inherit;
  text-align: left;
  cursor: pointer;

  &.selected {
    background: var(--gray2);
  }
}

.admin-job-status {
  &[data-status='completed'] { color: #006400; }
  &[data-status='failed'],
  &[data-status='interrupted'] { color: #b00020; }
  &[data-status='running'] { font-weight: bold; }
}

.admin-log {
  max-height: 16rem;
  overflow-y: auto;
  margin: 0.5rem 0 0;
  padding: 0.5rem;
  border: 1px solid var(--gray3);
  background: var(--white);
  font-size: 0.75rem;
  white-space: pre-wrap;
  word-break: break-word;
}

.admin-muted {
  color: var(--gray4);
}
</style>
