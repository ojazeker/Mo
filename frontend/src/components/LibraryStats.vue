<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { fetchStats, type Stats } from '../api'

const stats = ref<Stats | null>(null)
const error = ref('')

onMounted(async () => {
  try {
    stats.value = await fetchStats()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
})
</script>

<template>
  <section class="library-stats">
    <h2>Library</h2>
    <p v-if="error" class="error">Could not reach the Mo API: {{ error }}</p>
    <p v-else-if="!stats">Loading…</p>
    <dl v-else>
      <div v-for="(count, type) in stats.cards_by_type" :key="type">
        <dt>{{ type }}</dt>
        <dd>{{ count }}</dd>
      </div>
      <div>
        <dt>tokens</dt>
        <dd>{{ stats.total_tokens }}</dd>
      </div>
    </dl>
  </section>
</template>

<style scoped lang="scss">
.library-stats {
  h2 {
    font-size: 1.1rem;
  }

  dl {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(8rem, 1fr));
    gap: 0.5rem;
    margin: 0;

    div {
      border: 1px solid #ccc;
      padding: 0.5rem;
    }

    dt {
      font-size: 0.8rem;
      text-transform: capitalize;
      color: #555;
    }

    dd {
      margin: 0;
      font-size: 1.25rem;
      font-weight: 600;
    }
  }

  .error {
    color: #b00020;
  }
}
</style>
