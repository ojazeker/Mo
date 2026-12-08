<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { getInternetStatus, getSession, login, type InternetStatus } from '../../adminApi'
import MoWindow from '../MoWindow.vue'
import AdminJobsWindow from './AdminJobsWindow.vue'
import AdminOverviewWindow from './AdminOverviewWindow.vue'
import AdminSetsWindow from './AdminSetsWindow.vue'
import AdminTextWindow from './AdminTextWindow.vue'
import AdminWifiWindow from './AdminWifiWindow.vue'

/** Mo Admin: owner-facing library management (served at /admin). */

const checked = ref(false)
const authenticated = ref(false)
const passwordConfigured = ref(true)
const password = ref('')
const loginError = ref('')
const loggingIn = ref(false)
const jobsRefreshToken = ref(0)
const overviewRef = ref<InstanceType<typeof AdminOverviewWindow> | null>(null)
const internet = ref<InternetStatus | null>(null)
const checkingInternet = ref(false)
const internetError = ref('')

async function checkInternet() {
  if (checkingInternet.value) return
  checkingInternet.value = true
  internetError.value = ''
  internet.value = null
  try {
    internet.value = await getInternetStatus()
  } catch (e) {
    internetError.value = e instanceof Error ? e.message : String(e)
  } finally {
    checkingInternet.value = false
  }
}

watch(authenticated, (value) => {
  if (value) void checkInternet()
})

onMounted(async () => {
  try {
    const session = await getSession()
    authenticated.value = session.authenticated
    passwordConfigured.value = session.passwordConfigured
  } catch {
    // leave unauthenticated
  } finally {
    checked.value = true
  }
})

async function doLogin() {
  loggingIn.value = true
  loginError.value = ''
  try {
    await login(password.value)
    authenticated.value = true
    password.value = ''
  } catch (e) {
    loginError.value = e instanceof Error ? e.message : String(e)
  } finally {
    loggingIn.value = false
  }
}

function onJobStarted() {
  jobsRefreshToken.value++
}

function onJobFinished() {
  overviewRef.value?.refresh()
}
</script>

<template>
  <div class="container admin-container">
    <header class="admin-header">
      <h1>Mo Admin</h1>
      <button
        v-if="authenticated"
        type="button"
        class="internet-status"
        :class="{ online: internet?.online, offline: internet && !internet.online }"
        :disabled="checkingInternet"
        :title="`${internetError || internet?.message || 'Checking internet access from this device.'} Click to recheck.`"
        @click="checkInternet"
      >
        <span class="status-dot" aria-hidden="true" />
        <span role="status">
          Internet: {{ checkingInternet ? 'checking...' : internet?.online ? 'online' : internet ? 'unreachable' : 'unknown' }}
        </span>
      </button>
      <a href="/">← back to Mo</a>
    </header>
    <p v-if="authenticated && internetError" class="error-message">{{ internetError }}</p>

    <template v-if="!checked" />

    <MoWindow v-else-if="!authenticated" id="admin-login" title="Mo Admin" class="admin-window">
      <main class="panel">
        <p v-if="!passwordConfigured" class="error-message">
          No admin password set. On the device, run:<br />
          <code>python3 -m app.importer.cli set-admin-password</code>
        </p>
        <form v-else class="admin-login-form" @submit.prevent="doLogin">
          <input
            v-model="password"
            type="password"
            class="admin-password"
            placeholder="Admin password"
            autocomplete="current-password"
          />
          <button type="submit" class="action-btn primary" :disabled="loggingIn || !password">
            {{ loggingIn ? 'Checking…' : 'Log in' }}
          </button>
          <div v-if="loginError" class="error-message">{{ loginError }}</div>
        </form>
      </main>
    </MoWindow>

    <template v-else>
      <AdminOverviewWindow ref="overviewRef" @logged-out="authenticated = false" />
      <AdminTextWindow />
      <AdminWifiWindow />
      <AdminSetsWindow @job-started="onJobStarted" />
      <AdminJobsWindow :refresh-token="jobsRefreshToken" @job-finished="onJobFinished" />
    </template>
  </div>
</template>

<style scoped lang="scss">
.admin-header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 0.5rem;
  padding: 0.25rem 0.25rem 0.5rem;

  h1 {
    margin: 0;
    font-size: 1.3rem;
  }
}

.internet-status {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  width: auto;
  padding: 0.2rem 0.4rem;
  font: inherit;
  font-size: 0.75rem;
  color: var(--black);
  background: var(--white);
  border: 1px solid var(--gray3);
  cursor: pointer;

  .status-dot {
    width: 0.5rem;
    height: 0.5rem;
    border-radius: 50%;
    background: var(--gray4);
  }

  &.online .status-dot {
    background: #227a36;
  }

  &.offline .status-dot {
    background: #b3261e;
  }
}

.admin-login-form {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  max-width: 18rem;
  margin: 0 auto;
}

.admin-password {
  padding: 0.4rem 0.5rem;
  border: 1px solid var(--black);
  font: inherit;
  background: var(--white);
}
</style>
