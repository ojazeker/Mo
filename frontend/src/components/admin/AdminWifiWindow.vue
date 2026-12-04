<script setup lang="ts">
import { ref } from 'vue'
import { saveWifi, scanWifi, type WifiNetwork } from '../../adminApi'
import MoWindow from '../MoWindow.vue'

const networks = ref<WifiNetwork[]>([])
const ssid = ref('')
const password = ref('')
const security = ref('wpa-psk')
const scanning = ref(false)
const saving = ref(false)
const message = ref('')
const error = ref('')

async function scan() {
  scanning.value = true
  error.value = ''
  message.value = ''
  try {
    networks.value = await scanWifi()
    if (!networks.value.length) message.value = 'No networks found. Enter the network name below.'
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    scanning.value = false
  }
}

function supported(network: WifiNetwork) {
  const security = network.security.toUpperCase()
  return !security || security === '--' || (security.includes('WPA') && !security.includes('802.1X') && !security.includes('EAP') && (security.includes('WPA1') || security.includes('WPA2')))
}

function selectNetwork(event: Event) {
  const selected = (event.target as HTMLSelectElement).value
  const network = networks.value.find((item) => item.ssid === selected)
  if (network) {
    ssid.value = network.ssid
    security.value = network.security === '--' || !network.security ? 'open' : 'wpa-psk'
  }
}

async function save() {
  saving.value = true
  error.value = ''
  message.value = ''
  try {
    await saveWifi(ssid.value, security.value, security.value === 'open' ? '' : password.value)
    password.value = ''
    message.value = 'Saved. Switch to home Wi-Fi mode and restart the Pi to connect. If connection fails, the hotspot will return.'
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <MoWindow id="admin-wifi" title="Wi-Fi setup" class="admin-window">
    <main class="panel">
      <p>Save a home network for downloads. Scanning may briefly interrupt the hotspot.</p>
      <p>Passwords are sent over an unencrypted connection. Use a trusted network.</p>
      <button type="button" class="action-btn scan-btn" :disabled="scanning" @click="scan">
        {{ scanning ? 'Scanning…' : 'Scan for networks' }}
      </button>
      <form class="wifi-form" @submit.prevent="save">
        <label v-if="networks.length">
          Nearby networks
          <select @change="selectNetwork">
            <option value="">Select a network</option>
            <option v-for="network in networks" :key="network.ssid" :value="network.ssid" :disabled="!supported(network)">
              {{ network.ssid }} ({{ network.security || 'open' }}{{ supported(network) ? '' : ', unsupported' }})
            </option>
          </select>
        </label>
        <label>
          Network name
          <input v-model="ssid" required maxlength="32" autocomplete="off" />
        </label>
        <label>
          Security
          <select v-model="security">
            <option value="wpa-psk">WPA/WPA2 personal</option>
            <option value="open">Open network</option>
          </select>
        </label>
        <label v-if="security === 'wpa-psk'">
          Wi-Fi password
          <input v-model="password" type="password" required autocomplete="new-password" />
        </label>
        <p>WPA3-only and enterprise networks are not supported.</p>
        <button type="submit" class="action-btn primary" :disabled="saving || !ssid">
          {{ saving ? 'Saving…' : 'Save Wi-Fi' }}
        </button>
      </form>
      <p v-if="message">{{ message }}</p>
      <p v-if="error" class="error-message">{{ error }}</p>
    </main>
  </MoWindow>
</template>

<style scoped lang="scss">
.scan-btn {
  padding-inline: 0.75rem;
}

.wifi-form {
  display: grid;
  gap: 0.5rem;
  margin-top: 0.75rem;

  label {
    display: grid;
    gap: 0.2rem;
  }

  input, select {
    box-sizing: border-box;
    width: 100%;
    padding: 0.4rem 0.5rem;
    border: 1px solid var(--black);
    font: inherit;
    background: var(--white);
  }

  p {
    margin: 0;
  }
}
</style>
