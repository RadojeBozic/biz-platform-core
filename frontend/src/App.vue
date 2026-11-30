<script setup>
import { ref, computed, watch, onMounted } from 'vue'

const API_BASE = 'http://127.0.0.1:8000/api/v1'

const tenants = ref([])
const selectedTenantId = ref('')
const isGenerating = ref(false)
const errorMsg = ref('')

// Onboarding forma
const newCompany = ref({
  company_name: '',
  pib: '',
  activity_description: ''
})

// Dinamički podaci za aktivni entitet
const activeEntityIndex = ref(0)
const formValues = ref({})
const records = ref([])
const isSavingRecord = ref(false)

const currentTenant = computed(() =>
  tenants.value.find(t => t.tenant_id === selectedTenantId.value) || null
)

const currentEntity = computed(() => {
  if (!currentTenant.value?.blueprint?.custom_entities?.length) return null
  return currentTenant.value.blueprint.custom_entities[activeEntityIndex.value] || currentTenant.value.blueprint.custom_entities[0]
})

async function fetchTenants() {
  try {
    const res = await fetch(API_BASE + '/tenants')
    tenants.value = await res.json()
    if (tenants.value.length && !selectedTenantId.value) {
      selectedTenantId.value = tenants.value[0].tenant_id
    }
  } catch (e) {
    errorMsg.value = 'Greška pri povezivanju sa backend API-jem (proveri da li radi uvicorn na portu 8000).'
  }
}

async function generateTenant() {
  if (!newCompany.value.company_name || !newCompany.value.activity_description) return
  isGenerating.value = true
  errorMsg.value = ''
  try {
    const res = await fetch(API_BASE + '/onboarding/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(newCompany.value)
    })
    if (!res.ok) throw new Error('Generisanje nije uspelo')
    const created = await res.json()
    tenants.value.unshift(created)
    selectedTenantId.value = created.tenant_id
    newCompany.value = { company_name: '', pib: '', activity_description: '' }
  } catch (e) {
    errorMsg.value = e.message
  } finally {
    isGenerating.value = false
  }
}

async function fetchRecords() {
  if (!currentTenant.value || !currentEntity.value) return
  const res = await fetch(API_BASE + '/records/' + currentEntity.value.entity_name, {
    headers: { 'X-Tenant-ID': currentTenant.value.tenant_id }
  })
  if (res.ok) {
    records.value = await res.json()
  }
}

async function saveRecord() {
  if (!currentTenant.value || !currentEntity.value) return
  isSavingRecord.value = true
  try {
    const res = await fetch(API_BASE + '/records/' + currentEntity.value.entity_name, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Tenant-ID': currentTenant.value.tenant_id
      },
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

watch([selectedTenantId, activeEntityIndex], () => {
  formValues.value = {}
  fetchRecords()
})

onMounted(fetchTenants)
</script>

<template>
  <div class="min-h-screen bg-slate-950 text-slate-100 font-sans">
    <!-- Gornja navigacija -->
    <header class="border-b border-slate-800 bg-slate-900/80 backdrop-blur px-6 py-4 flex flex-wrap items-center justify-between gap-4">
      <div class="flex items-center gap-3">
        <div class="w-9 h-9 rounded-lg bg-indigo-600 flex items-center justify-center font-bold text-white">B</div>
        <div>
          <h1 class="text-lg font-semibold tracking-tight">Biz Platform Core</h1>
          <p class="text-xs text-slate-400">AI Meta-Generator poslovnih aplikacija</p>
        </div>
      </div>

      <div class="flex items-center gap-3" v-if="tenants.length">
        <span class="text-xs text-slate-400 uppercase tracking-wider">Aktivna firma:</span>
        <select
          v-model="selectedTenantId"
          class="bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-indigo-500"
        >
          <option v-for="t in tenants" :key="t.tenant_id" :value="t.tenant_id">
            {{ t.company_name }} ({{ t.blueprint.company_type }})
          </option>
        </select>
      </div>
    </header>

    <main class="max-w-7xl mx-auto p-6 grid grid-cols-1 lg:grid-cols-12 gap-6">
      <!-- Leva kolona: AI Generator nove firme -->
      <section class="lg:col-span-4 space-y-6">
        <div class="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-lg">
          <h2 class="text-base font-semibold text-white mb-1">Kreiraj novu poslovnu aplikaciju</h2>
          <p class="text-xs text-slate-400 mb-4">Opiši delatnost, a Architect Agent automatski sklapa module, bazu i AI agente.</p>

          <form @submit.prevent="generateTenant" class="space-y-3">
            <div>
              <label class="block text-xs text-slate-300 mb-1">Naziv firme</label>
              <input
                v-model="newCompany.company_name"
                type="text"
                placeholder="npr. Kvadrat Nekretnine DOO"
                class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                required
              />
            </div>

            <div>
              <label class="block text-xs text-slate-300 mb-1">PIB (opciono)</label>
              <input
                v-model="newCompany.pib"
                type="text"
                placeholder="112233445"
                class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>

            <div>
              <label class="block text-xs text-slate-300 mb-1">Opis delatnosti i procesa</label>
              <textarea
                v-model="newCompany.activity_description"
                rows="4"
                placeholder="npr. Otvaramo agenciju za nekretnine u Beogradu, radimo posredovanje sa 2% provizije i izdajemo SEF e-fakture..."
                class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                required
              ></textarea>
            </div>

            <button
              type="submit"
              :disabled="isGenerating"
              class="w-full bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white font-medium py-2.5 rounded-lg text-sm transition cursor-pointer"
            >
              {{ isGenerating ? 'Architect Agent sklapa sistem...' : 'Generiši aplikaciju' }}
            </button>
          </form>

          <p v-if="errorMsg" class="mt-3 text-xs text-rose-400 bg-rose-950/50 border border-rose-800 rounded p-2">
            {{ errorMsg }}
          </p>
        </div>

        <!-- Aktivni moduli i AI agenti za izabranu firmu -->
        <div v-if="currentTenant" class="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
          <div>
            <h3 class="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">Uključeni moduli</h3>
            <div class="flex flex-wrap gap-1.5">
              <span
                v-for="mod in currentTenant.blueprint.active_modules"
                :key="mod"
                class="text-xs bg-emerald-500/10 text-emerald-300 border border-emerald-500/30 px-2.5 py-1 rounded-md"
              >
                {{ mod }}
              </span>
            </div>
          </div>

          <div>
            <h3 class="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">Konfigurisani AI Agenti</h3>
            <div class="space-y-2">
              <div
                v-for="ag in currentTenant.blueprint.enabled_agents"
                :key="ag.agent_code"
                class="bg-slate-950 border border-slate-800 rounded-lg p-3"
              >
                <div class="text-xs font-semibold text-indigo-400">{{ ag.display_name }}</div>
                <p class="text-xs text-slate-400 mt-1 leading-relaxed">{{ ag.system_instruction }}</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- Desna kolona: Dinamički generisan radni prostor -->
      <section class="lg:col-span-8" v-if="currentTenant && currentEntity">
        <div class="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-lg">
          <div class="flex items-center justify-between border-b border-slate-800 pb-4 mb-5">
            <div>
              <span class="text-xs text-indigo-400 font-medium">{{ currentTenant.company_name }}</span>
              <h2 class="text-xl font-bold text-white">{{ currentEntity.plural_label }}</h2>
            </div>

            <div class="flex gap-2" v-if="currentTenant.blueprint.custom_entities.length > 1">
              <button
                v-for="(ent, idx) in currentTenant.blueprint.custom_entities"
                :key="ent.entity_name"
                @click="activeEntityIndex = idx"
                :class="idx === activeEntityIndex ? 'bg-indigo-600 text-white' : 'bg-slate-800 text-slate-300'"
                class="px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
              >
                {{ ent.plural_label }}
              </button>
            </div>
          </div>

          <!-- Dinamička forma generisana iz JSONBlueprint-a -->
          <form @submit.prevent="saveRecord" class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8 bg-slate-950/60 p-4 rounded-xl border border-slate-800/80">
            <div v-for="field in currentEntity.fields" :key="field.name">
              <label class="block text-xs text-slate-300 mb-1">
                {{ field.label }} <span v-if="field.required" class="text-rose-400">*</span>
              </label>

              <select
                v-if="field.field_type === 'select'"
                v-model="formValues[field.name]"
                :required="field.required"
                class="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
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
                class="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
              />

              <input
                v-else-if="field.field_type === 'date'"
                v-model="formValues[field.name]"
                type="date"
                :required="field.required"
                class="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
              />

              <input
                v-else
                v-model="formValues[field.name]"
                type="text"
                :required="field.required"
                class="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white"
              />
            </div>

            <div class="md:col-span-2 flex justify-end pt-2">
              <button
                type="submit"
                :disabled="isSavingRecord"
                class="bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-medium px-5 py-2 rounded-lg cursor-pointer"
              >
                {{ isSavingRecord ? 'Čuvanje...' : '+ Dodaj u ' + currentEntity.plural_label }}
              </button>
            </div>
          </form>

          <!-- Dinamička tabela zapisa iz PostgreSQL baze -->
          <div>
            <h3 class="text-sm font-semibold text-slate-300 mb-3">Sačuvani zapisi ({{ records.length }})</h3>
            <div v-if="!records.length" class="text-xs text-slate-500 border border-dashed border-slate-800 rounded-lg p-6 text-center">
              Još uvek nema unetih zapisa za {{ currentEntity.plural_label }}. Popuni formu iznad da dodaš prvi.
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
        </div>
      </section>
    </main>
  </div>
</template>
