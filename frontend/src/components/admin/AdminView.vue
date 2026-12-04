<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { getSession, login } from '../../adminApi'
import MoWindow from '../MoWindow.vue'
import AdminJobsWindow from './AdminJobsWindow.vue'
import AdminOverviewWindow from './AdminOverviewWindow.vue'
import AdminSetsWindow from './AdminSetsWindow.vue'
import AdminWifiWindow from './AdminWifiWindow.vue'

/** Mo Admin: owner-facing library management (served at /v2/admin). */

const checked = ref(false)
const authenticated = ref(false)
const passwordConfigured = ref(true)
const password = ref('')
const loginError = ref('')
const loggingIn = ref(false)
const jobsRefreshToken = ref(0)
const overviewRef = ref<InstanceType<typeof AdminOverviewWindow> | null>(null)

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
      <a href="../">← back to Mo</a>
    </header>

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
  padding: 0.25rem 0.25rem 0.5rem;

  h1 {
    margin: 0;
    font-size: 1.3rem;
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
