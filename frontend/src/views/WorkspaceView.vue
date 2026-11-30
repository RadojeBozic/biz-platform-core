<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()
const API_BASE = 'http://127.0.0.1:8000/api/v1'

const workspace = ref(null)
const activeEntityIndex = ref(0)
const formValues = ref({})
const records = ref([])
const isSavingRecord = ref(false)

const currentEntity = computed(() => {
  if (!workspace.value?.blueprint?.custom_entities?.length) return null
  return workspace.value.blueprint.custom_entities[activeEntityIndex.value] || workspace.value.blueprint.custom_entities[0]
})

function authHeaders() {
  const token = localStorage.getItem('biz_token')
  return {
    'Content-Type': 'application/json',
    'Authorization': 'Bearer ' + token
  }
}

function logout() {
  localStorage.removeItem('biz_token')
  router.push('/login')
}

async function loadWorkspace() {
  const token = localStorage.getItem('biz_token')
  if (!token) {
    router.push('/login')
    return
  }
  const res = await fetch(API_BASE + '/workspace/me', { headers: authHeaders() })
  if (!res.ok) {
    logout()
    return
  }
  workspace.value = await res.json()
  await fetchRecords()
}

async function fetchRecords() {
  if (!currentEntity.value) return
  const res = await fetch(API_BASE + '/records/' + currentEntity.value.entity_name, {
    headers: authHeaders()
  })
  if (res.ok) {
    records.value = await res.json()
  }
}

async function saveRecord() {
  if (!currentEntity.value) return
  isSavingRecord.value = true
  try {
    const res = await fetch(API_BASE + '/records/' + currentEntity.value.entity_name, {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify({ data: { ...formValues.value } })
    })
    if (res.ok) {
      formValues.value = {}
      await fetchRecords()
    }
  } finally {
    isSavingRecord.value = false
  }
}

watch(activeEntityIndex, () => {
  formValues.value = {}
  fetchRecords()
})

onMounted(loadWorkspace)
</script>

<template>
  <div v-if="workspace" class="min-h-screen bg-slate-950 text-slate-100 flex">
    <!-- Levi meni: Navigacija isključivo za ovu firmu -->
    <aside class="w-68 border-r border-slate-800 bg-slate-900/70 flex flex-col justify-between p-5">
      <div class="space-y-6">
        <div class="border-b border-slate-800 pb-4">
          <div class="text-xs font-medium text-indigo-400 uppercase tracking-wider">
            {{ workspace.blueprint.company_type }}
          </div>
          <h1 class="text-lg font-bold text-white mt-0.5 truncate">{{ workspace.company_name }}</h1>
          <p v-if="workspace.pib" class="text-xs text-slate-500 mt-0.5">PIB: {{ workspace.pib }}</p>
        </div>

        <div>
          <div class="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-2">Evidencije</div>
          <nav class="space-y-1">
            <button
              v-for="(ent, idx) in workspace.blueprint.custom_entities"
              :key="ent.entity_name"
              @click="activeEntityIndex = idx"
              :class="idx === activeEntityIndex ? 'bg-indigo-600 text-white' : 'text-slate-300 hover:bg-slate-800'"
              class="w-full text-left px-3 py-2 rounded-lg text-sm font-medium transition cursor-pointer"
            >
              {{ ent.plural_label }}
            </button>
          </nav>
        </div>

        <div>
          <div class="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-2">Aktivni moduli</div>
          <div class="flex flex-wrap gap-1.5">
            <span
              v-for="mod in workspace.blueprint.active_modules"
              :key="mod"
              class="text-[11px] bg-slate-800 text-slate-300 border border-slate-700 px-2 py-0.5 rounded"
            >
              {{ mod }}
            </span>
          </div>
        </div>

        <div>
          <div class="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-2">Tvoji AI Asistenti</div>
          <div class="space-y-2">
            <div
              v-for="ag in workspace.blueprint.enabled_agents"
              :key="ag.agent_code"
              class="bg-slate-950/80 border border-slate-800 rounded-lg p-2.5"
            >
              <div class="text-xs font-semibold text-emerald-400">{{ ag.display_name }}</div>
              <p class="text-[11px] text-slate-400 mt-1 leading-snug">{{ ag.system_instruction }}</p>
            </div>
          </div>
        </div>
      </div>

      <button
        @click="logout"
        class="mt-6 w-full border border-slate-700 hover:bg-slate-800 text-slate-300 text-xs font-medium py-2 rounded-lg transition cursor-pointer"
      >
        Odjavi se
      </button>
    </aside>

    <!-- Glavni radni prostor firme -->
    <main class="flex-1 p-8 max-w-6xl" v-if="currentEntity">
      <div class="mb-6">
        <h2 class="text-2xl font-bold text-white">{{ currentEntity.plural_label }}</h2>
        <p class="text-xs text-slate-400 mt-1">Upravljanje podacima i evidencijom za {{ workspace.company_name }}</p>
      </div>

      <form @submit.prevent="saveRecord" class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8 bg-slate-900 p-5 rounded-xl border border-slate-800">
        <div v-for="field in currentEntity.fields" :key="field.name">
          <label class="block text-xs text-slate-300 mb-1">
            {{ field.label }} <span v-if="field.required" class="text-rose-400">*</span>
          </label>

          <select
            v-if="field.field_type === 'select'"
            v-model="formValues[field.name]"
            :required="field.required"
            class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
          >
            <option value="" disabled>Izaberi...</option>
            <option v-for="opt in field.options" :key="opt" :value="opt">{{ opt }}</option>
          </select>

          <input
            v-else-if="field.field_type === 'number' || field.field_type === 'currency'"
            v-model.number="formValues[field.name]"
            type="number"
            step="any"
            :required="field.required"
            class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
          />

          <input
            v-else-if="field.field_type === 'date'"
            v-model="formValues[field.name]"
            type="date"
            :required="field.required"
            class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
          />

          <input
            v-else
            v-model="formValues[field.name]"
            type="text"
            :required="field.required"
            class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
          />
        </div>

        <div class="md:col-span-2 flex justify-end pt-2">
          <button
            type="submit"
            :disabled="isSavingRecord"
            class="bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-medium px-5 py-2.5 rounded-lg cursor-pointer"
          >
            {{ isSavingRecord ? 'Čuvanje...' : '+ Dodaj u ' + currentEntity.plural_label }}
          </button>
        </div>
      </form>

      <div class="bg-slate-900 border border-slate-800 rounded-xl p-5">
        <h3 class="text-sm font-semibold text-slate-300 mb-3">Sačuvani zapisi ({{ records.length }})</h3>
        <div v-if="!records.length" class="text-xs text-slate-500 border border-dashed border-slate-800 rounded-lg p-6 text-center">
          Još uvek nema unetih zapisa za {{ currentEntity.plural_label }}.
        </div>
        <div v-else class="overflow-x-auto border border-slate-800 rounded-lg">
          <table class="w-full text-left text-xs">
            <thead class="bg-slate-950 text-slate-400 border-b border-slate-800">
              <tr>
                <th v-for="field in currentEntity.fields" :key="field.name" class="px-4 py-3 font-medium">
                  {{ field.label }}
                </th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-800">
              <tr v-for="rec in records" :key="rec.id" class="hover:bg-slate-800/40">
                <td v-for="field in currentEntity.fields" :key="field.name" class="px-4 py-3 text-slate-200">
                  {{ rec.data[field.name] ?? '-' }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </main>
  </div>
</template>
