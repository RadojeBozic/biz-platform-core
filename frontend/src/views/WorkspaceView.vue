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

// Super-Agent Komandni Centar
const supervisorPrompt = ref('')
const isSupervisorBusy = ref(false)
const supervisorReply = ref('')

// Rezultat Sub-Agenata (Provizija + SEF + Vaučer)
const activeWorkflowResult = ref(null)
const installmentAuditResult = ref(null)
const commissionRate = ref(12)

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

async function runAgentsOnRecord(recordId) {
  const res = await fetch(API_BASE + '/agents/execute-record', {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({
      record_id: recordId,
      commission_rate: Number(commissionRate.value) || 12
    })
  })
  if (res.ok) {
    activeWorkflowResult.value = await res.json()
  }
}

async function downloadExportFile(endpointPath, filename) {
  const token = localStorage.getItem('biz_token')
  const res = await fetch(API_BASE + endpointPath, {
    headers: { 'Authorization': 'Bearer ' + token }
  })
  if (!res.ok) return
  const blob = await res.blob()
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(url)
}

async function runInstallmentAudit() {
  const res = await fetch(API_BASE + '/agents/audit-installments', {
    headers: authHeaders()
  })
  if (res.ok) {
    installmentAuditResult.value = await res.json()
  }
}

async function sendToSupervisor() {
  if (!supervisorPrompt.value.trim()) return
  isSupervisorBusy.value = true
  supervisorReply.value = ''
  try {
    const res = await fetch(API_BASE + '/agents/supervisor', {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify({ message: supervisorPrompt.value })
    })
    if (res.ok) {
      const data = await res.json()
      supervisorReply.value = data.reply
      if (data.updated_blueprint) {
        workspace.value.blueprint = data.updated_blueprint
      }
      if (data.workflow_output) {
        activeWorkflowResult.value = data.workflow_output
      }
      if (data.installment_audit) {
        installmentAuditResult.value = data.installment_audit
      }
      supervisorPrompt.value = ''
    }
  } finally {
    isSupervisorBusy.value = false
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
    <!-- Levi meni -->
    <aside class="w-72 border-r border-slate-800 bg-slate-900/70 flex flex-col justify-between p-5 shrink-0">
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
          <div class="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-2">Brze AI Revizije</div>
          <button
            @click="runInstallmentAudit"
            class="w-full bg-amber-500/15 hover:bg-amber-500/25 text-amber-300 border border-amber-500/40 px-3 py-2 rounded-lg text-xs font-semibold text-left transition cursor-pointer"
          >
            Kontrola rata i dugovanja putnika
          </button>
        </div>

        <div>
          <div class="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-2">
            Tvoji AI Sub-Agenti ({{ workspace.blueprint.enabled_agents.length }})
          </div>
          <div class="space-y-2 max-h-64 overflow-y-auto pr-1">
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
    <main class="flex-1 p-8 max-w-6xl space-y-6" v-if="currentEntity">
      <!-- SUPER-AGENT KOMANDNI CENTAR -->
      <section class="bg-gradient-to-r from-indigo-950/60 via-slate-900 to-slate-900 border border-indigo-500/30 rounded-2xl p-5 shadow-lg">
        <div class="flex items-center justify-between mb-2">
          <div class="flex items-center gap-2">
            <span class="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse"></span>
            <h2 class="text-sm font-bold text-white">Super-Agent Orkestrator ({{ workspace.company_name }})</h2>
          </div>
          <div class="flex items-center gap-2 text-xs text-slate-400">
            <span>Podrazumevana provizija (%):</span>
            <input
              v-model.number="commissionRate"
              type="number"
              step="0.5"
              class="w-16 bg-slate-950 border border-slate-700 rounded px-2 py-1 text-white text-xs"
            />
          </div>
        </div>
        <p class="text-xs text-slate-400 mb-3">
          Zadaj komandu za obračun provizije, proveru rata putnika (npr. „Proveri ko duguje za rate”) ili kreiranje novog sub-agenta.
        </p>

        <form @submit.prevent="sendToSupervisor" class="flex gap-3">
          <input
            v-model="supervisorPrompt"
            type="text"
            placeholder="Unesi zadatak za Super-Agenta..."
            class="flex-1 bg-slate-950 border border-slate-700 rounded-xl px-4 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
          />
          <button
            type="submit"
            :disabled="isSupervisorBusy"
            class="bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-sm font-semibold px-5 py-2.5 rounded-xl cursor-pointer shrink-0"
          >
            {{ isSupervisorBusy ? 'Orkestriranje...' : 'Izvrši komandu' }}
          </button>
        </form>

        <div v-if="supervisorReply" class="mt-3 bg-slate-950/90 border border-indigo-500/30 rounded-xl p-3.5 text-xs text-slate-200 leading-relaxed">
          <span class="font-semibold text-indigo-400">Super-Agent: </span>{{ supervisorReply }}
        </div>
      </section>

      <!-- IZVEŠTAJ KONTROLE RATA I DUGOVANJA PUTNIKA -->
      <section v-if="installmentAuditResult" class="bg-slate-900 border border-amber-500/40 rounded-2xl p-6 space-y-4">
        <div class="flex items-center justify-between border-b border-slate-800 pb-3">
          <div>
            <h3 class="text-base font-bold text-amber-400">Revizija Rata i Dugovanja Putnika</h3>
            <p class="text-xs text-slate-400 mt-0.5">
              Ukupno putnika: <strong class="text-white">{{ installmentAuditResult.ukupno_putnika }}</strong> |
              Kritičnih uplata: <strong class="text-rose-400">{{ installmentAuditResult.kriticnih_uplata }}</strong> |
              Ukupan preostali dug: <strong class="text-amber-300">{{ installmentAuditResult.ukupan_preostali_dug }} EUR</strong>
            </p>
          </div>
          <button @click="installmentAuditResult = null" class="text-xs text-slate-400 hover:text-white cursor-pointer">Zatvori &times;</button>
        </div>

        <div v-if="!installmentAuditResult.stavke.length" class="text-xs text-slate-400">
          Nema unetih putnika u evidenciji „Putnici i rate”.
        </div>
        <div v-else class="overflow-x-auto border border-slate-800 rounded-xl">
          <table class="w-full text-left text-xs">
            <thead class="bg-slate-950 text-slate-400 border-b border-slate-800">
              <tr>
                <th class="px-4 py-2.5">Putnik</th>
                <th class="px-4 py-2.5">Aranžman</th>
                <th class="px-4 py-2.5">Ukupno</th>
                <th class="px-4 py-2.5">Avans</th>
                <th class="px-4 py-2.5">Preostali dug</th>
                <th class="px-4 py-2.5">Rok uplate</th>
                <th class="px-4 py-2.5">Status</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-800">
              <tr v-for="(s, i) in installmentAuditResult.stavke" :key="i">
                <td class="px-4 py-2.5 font-medium text-white">{{ s.ime_prezime }}</td>
                <td class="px-4 py-2.5 text-slate-300">{{ s.aranzman }}</td>
                <td class="px-4 py-2.5 text-slate-300">{{ s.ukupna_cena }} EUR</td>
                <td class="px-4 py-2.5 text-emerald-400">{{ s.uplaceni_avans }} EUR</td>
                <td class="px-4 py-2.5 font-bold text-amber-300">{{ s.preostali_dug }} EUR</td>
                <td class="px-4 py-2.5 text-slate-300">{{ s.rok_uplate }}</td>
                <td class="px-4 py-2.5">
                  <span
                    :class="s.status.includes('KASNI') || s.status.includes('USKORO') ? 'bg-rose-500/20 text-rose-300 border-rose-500/40' : 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'"
                    class="px-2 py-0.5 rounded border text-[11px] font-medium"
                  >
                    {{ s.status }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- REZULTAT SUB-AGENATA + DOWNLOAD DUGMAD (PDF Vaučer & SEF UBL XML) -->
      <section v-if="activeWorkflowResult" class="bg-slate-900 border border-emerald-500/40 rounded-2xl p-6 space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
          <h3 class="text-base font-bold text-emerald-400">Izveštaj Sub-Agenata za izabrani zapis</h3>
          <div class="flex items-center gap-2" v-if="activeWorkflowResult.record_id">
            <button
              @click="downloadExportFile('/export/voucher-pdf/' + activeWorkflowResult.record_id, 'putnicki-vaucer.pdf')"
              class="bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold px-3.5 py-1.5 rounded-lg cursor-pointer transition"
            >
              Preuzmi PDF Vaučer
            </button>
            <button
              @click="downloadExportFile('/export/sef-xml/' + activeWorkflowResult.record_id + '?commission_rate=' + commissionRate, 'sef-efaktura.xml')"
              class="bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold px-3.5 py-1.5 rounded-lg cursor-pointer transition"
            >
              Preuzmi SEF XML (UBL 2.1)
            </button>
            <button @click="activeWorkflowResult = null" class="text-xs text-slate-400 hover:text-white ml-2 cursor-pointer">Zatvori &times;</button>
          </div>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div class="bg-slate-950 border border-slate-800 rounded-xl p-4 text-xs space-y-1.5">
            <div class="font-bold text-indigo-400 uppercase tracking-wider mb-2">1. Obračun Subagentske Provizije</div>
            <div>Bruto cena aranžmana: <span class="font-semibold text-white">{{ activeWorkflowResult.commission_report.bruto_cena_aranzmana }} EUR</span></div>
            <div>Stopa provizije: <span class="font-semibold text-white">{{ activeWorkflowResult.commission_report.stopa_provizije_procenat }}%</span></div>
            <div>Zarada agencije: <span class="font-bold text-emerald-400">{{ activeWorkflowResult.commission_report.zarada_subagenta }} EUR</span></div>
            <div>Neto uplata turoperatoru: <span class="font-semibold text-white">{{ activeWorkflowResult.commission_report.neto_uplata_turoperatoru }} EUR</span></div>
            <p class="text-[11px] text-slate-500 pt-1">{{ activeWorkflowResult.commission_report.poreska_napomena }}</p>
          </div>

          <div class="bg-slate-950 border border-slate-800 rounded-xl p-4 text-xs space-y-1.5">
            <div class="font-bold text-indigo-400 uppercase tracking-wider mb-2">2. Nacrt SEF e-Fakture</div>
            <div>Broj fakture: <span class="font-semibold text-white">{{ activeWorkflowResult.sef_invoice_draft.broj_fakture }}</span></div>
            <div>Stavka: <span class="text-slate-300">{{ activeWorkflowResult.sef_invoice_draft.stavka }}</span></div>
            <div>Iznos za fakturisanje: <span class="font-bold text-emerald-400">{{ activeWorkflowResult.sef_invoice_draft.iznos_za_naplatu }} EUR</span></div>
            <div>Status: <span class="bg-emerald-500/10 text-emerald-300 px-2 py-0.5 rounded">{{ activeWorkflowResult.sef_invoice_draft.status }}</span></div>
          </div>
        </div>

        <div class="bg-slate-950 border border-slate-800 rounded-xl p-4 text-xs">
          <div class="font-bold text-indigo-400 uppercase tracking-wider mb-2">3. Putnički Vaučer / Potvrda o putovanju</div>
          <pre class="whitespace-pre-wrap font-mono text-slate-300 text-xs leading-relaxed">{{ activeWorkflowResult.travel_voucher_text }}</pre>
        </div>
      </section>

      <!-- FORMA ZA UNOS -->
      <div>
        <h2 class="text-xl font-bold text-white mb-4">{{ currentEntity.plural_label }}</h2>

        <form @submit.prevent="saveRecord" class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6 bg-slate-900 p-5 rounded-xl border border-slate-800">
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

        <!-- TABELA SA AI AKCIJOM PO REDU -->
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
                  <th class="px-4 py-3 font-medium text-right">AI Akcije</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-800">
                <tr v-for="rec in records" :key="rec.id" class="hover:bg-slate-800/40">
                  <td v-for="field in currentEntity.fields" :key="field.name" class="px-4 py-3 text-slate-200">
                    {{ rec.data[field.name] ?? '-' }}
                  </td>
                  <td class="px-4 py-3 text-right">
                    <button
                      @click="runAgentsOnRecord(rec.id)"
                      class="bg-indigo-600/20 hover:bg-indigo-600 text-indigo-300 hover:text-white border border-indigo-500/40 px-3 py-1.5 rounded-lg text-xs font-medium transition cursor-pointer"
                    >
                      Obradi (Provizija + SEF + Vaučer)
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </main>
  </div>
</template>
