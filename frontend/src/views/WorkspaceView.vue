<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()
const API_BASE = 'http://127.0.0.1:8000/api/v1'

const workspace = ref(null)
const activeTab = ref('entity')
const activeEntityIndex = ref(0)
const formValues = ref({})
const editingRecordId = ref(null)
const records = ref([])
const availableArrangements = ref([])
const isSavingRecord = ref(false)
const isUploadingFile = ref(false)
const isUserMenuOpen = ref(false)

// Super-Agent Komandni Centar
const supervisorPrompt = ref('')
const isSupervisorBusy = ref(false)
const supervisorReply = ref('')

// Web Sajt Studio
const webPrompt = ref('')
const isWebDesignerBusy = ref(false)
const webDesignerReply = ref('')
const webQuickReplies = ref([
  'Dodaj FAQ sekciju',
  'Dodaj donju navigaciju (Footer)',
  'Uključi First i Last minute',
  'Boja: Smaragdna'
])

// Rezultat Sub-Agenata
const activeWorkflowResult = ref(null)
const installmentAuditResult = ref(null)
const commissionRate = ref(12)

const currentEntity = computed(() => {
  if (!workspace.value?.blueprint?.custom_entities?.length) return null
  return workspace.value.blueprint.custom_entities[activeEntityIndex.value] || workspace.value.blueprint.custom_entities[0]
})

const primaryArrangementEntityName = computed(() => {
  const ents = workspace.value?.blueprint?.custom_entities || []
  const aranzmanEnt = ents.find(e => e.entity_name.toLowerCase().includes('aranzman'))
  return aranzmanEnt ? aranzmanEnt.entity_name : (ents[0]?.entity_name || 'Aranzman')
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
  router.push('/')
}

function selectEntity(idx) {
  activeTab.value = 'entity'
  activeEntityIndex.value = idx
}

function isArrangementLookupField(field) {
  if (!currentEntity.value) return false
  return currentEntity.value.entity_name === 'Putnik' && field.name === 'aranzman' && availableArrangements.value.length > 0
}

function onSelectArrangementForPassenger(selectedValue) {
  formValues.value.aranzman = selectedValue
  const match = availableArrangements.value.find(
    a => (a.data?.destinacija || '') === selectedValue
  )
  if (match && match.data) {
    if (match.data.datum_polaska) {
      formValues.value.datum_polaska = match.data.datum_polaska
    }
    const price = match.data.cena_aranzmana ?? match.data.cena
    if (price !== undefined && price !== null) {
      formValues.value.ukupna_cena = Number(price)
    }
  }
}

function startEditRecord(rec) {
  editingRecordId.value = rec.id
  formValues.value = { ...rec.data }
  window.scrollTo({ top: 180, behavior: 'smooth' })
}

function cancelEditRecord() {
  editingRecordId.value = null
  formValues.value = {}
}

async function loadWorkspace() {
  const token = localStorage.getItem('biz_token')
  if (!token) {
    router.push('/')
    return
  }
  const res = await fetch(API_BASE + '/workspace/me', { headers: authHeaders() })
  if (!res.ok) {
    logout()
    return
  }
  workspace.value = await res.json()
  await Promise.all([fetchRecords(), fetchArrangementsLookup()])
}

async function fetchArrangementsLookup() {
  const res = await fetch(API_BASE + '/records/' + primaryArrangementEntityName.value, {
    headers: authHeaders()
  })
  if (res.ok) {
    availableArrangements.value = await res.json()
  }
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

async function handleFileUpload(event, targetKey) {
  const file = event.target.files?.[0]
  if (!file) return
  isUploadingFile.value = true
  try {
    const fd = new FormData()
    fd.append('file', file)
    const token = localStorage.getItem('biz_token')
    const res = await fetch(API_BASE + '/upload', {
      method: 'POST',
      headers: { 'Authorization': 'Bearer ' + token },
      body: fd
    })
    if (res.ok) {
      const data = await res.json()
      formValues.value[targetKey] = data.url
      formValues.value[targetKey + '_name'] = data.filename
    } else {
      alert('Greška pri otpremanju fajla. Dozvoljeni formati: JPG, PNG, WEBP, PDF, DOCX.')
    }
  } finally {
    isUploadingFile.value = false
    event.target.value = ''
  }
}

async function saveRecord() {
  if (!currentEntity.value) return
  isSavingRecord.value = true
  try {
    const isEditing = Boolean(editingRecordId.value)
    const url = isEditing
      ? `${API_BASE}/records/item/${editingRecordId.value}`
      : `${API_BASE}/records/${currentEntity.value.entity_name}`

    const res = await fetch(url, {
      method: isEditing ? 'PUT' : 'POST',
      headers: authHeaders(),
      body: JSON.stringify({ data: { ...formValues.value } })
    })
    if (res.ok) {
      editingRecordId.value = null
      formValues.value = {}
      await Promise.all([fetchRecords(), fetchArrangementsLookup()])
    }
  } finally {
    isSavingRecord.value = false
  }
}

async function deleteRecord(recordId) {
  if (!confirm('Da li sigurno želiš da obrišeš ovaj zapis?')) return
  const res = await fetch(API_BASE + '/records/item/' + recordId, {
    method: 'DELETE',
    headers: authHeaders()
  })
  if (res.ok) {
    if (editingRecordId.value === recordId) {
      cancelEditRecord()
    }
    await Promise.all([fetchRecords(), fetchArrangementsLookup()])
  }
}

async function deleteSubAgent(agentCode) {
  if (!confirm('Ukloniti ovog AI sub-agenta?')) return
  const res = await fetch(API_BASE + '/agents/' + agentCode, {
    method: 'DELETE',
    headers: authHeaders()
  })
  if (res.ok) {
    const data = await res.json()
    if (data.updated_blueprint) {
      workspace.value.blueprint = data.updated_blueprint
    }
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
        if (activeEntityIndex.value >= workspace.value.blueprint.custom_entities.length) {
          activeEntityIndex.value = 0
        }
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

async function sendToWebDesigner(customMessage = null) {
  const textToSend = customMessage || webPrompt.value
  if (!textToSend.trim()) return
  isWebDesignerBusy.value = true
  try {
    const res = await fetch(API_BASE + '/agents/web-designer', {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify({ message: textToSend })
    })
    if (res.ok) {
      const data = await res.json()
      webDesignerReply.value = data.reply
      if (data.suggested_quick_replies?.length) {
        webQuickReplies.value = data.suggested_quick_replies
      }
      if (data.website_json) {
        workspace.value.website_json = data.website_json
      }
      if (!customMessage) {
        webPrompt.value = ''
      }
    }
  } finally {
    isWebDesignerBusy.value = false
  }
}

watch(activeEntityIndex, async () => {
  editingRecordId.value = null
  formValues.value = {}
  await Promise.all([fetchRecords(), fetchArrangementsLookup()])
})

onMounted(loadWorkspace)
</script>

<template>
  <div v-if="workspace" class="min-h-screen bg-slate-950 text-slate-100 flex">
    <!-- Levi meni -->
    <aside class="w-72 border-r border-slate-800 bg-slate-900/70 flex flex-col justify-between p-5 shrink-0">
      <div class="space-y-5">
        <div class="border-b border-slate-800 pb-4">
          <div class="text-xs font-medium text-indigo-400 uppercase tracking-wider">
            {{ workspace.blueprint.company_type }}
          </div>
          <h1 class="text-lg font-bold text-white mt-0.5 truncate">{{ workspace.company_name }}</h1>
          <p v-if="workspace.pib" class="text-xs text-slate-500 mt-0.5">PIB: {{ workspace.pib }}</p>

          <a
            :href="'/p/' + workspace.slug"
            target="_blank"
            class="mt-3 inline-flex items-center justify-center w-full bg-sky-600/20 hover:bg-sky-600 text-sky-300 hover:text-white border border-sky-500/40 px-3 py-1.5 rounded-lg text-xs font-semibold transition"
          >
            Otvori javni sajt agencije &nearr;
          </a>
        </div>

        <div>
          <div class="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-2">Evidencije</div>
          <nav class="space-y-1">
            <button
              v-for="(ent, idx) in workspace.blueprint.custom_entities"
              :key="ent.entity_name"
              @click="selectEntity(idx)"
              :class="activeTab === 'entity' && idx === activeEntityIndex ? 'bg-indigo-600 text-white' : 'text-slate-300 hover:bg-slate-800'"
              class="w-full text-left px-3 py-2 rounded-lg text-sm font-medium transition cursor-pointer"
            >
              {{ ent.plural_label }}
            </button>
          </nav>
        </div>

        <div>
          <div class="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-2">Javni Portal & AI Alati</div>
          <div class="space-y-1.5">
            <button
              @click="activeTab = 'web_studio'"
              :class="activeTab === 'web_studio' ? 'bg-sky-600 text-white' : 'bg-sky-500/10 hover:bg-sky-500/20 text-sky-300 border border-sky-500/30'"
              class="w-full px-3 py-2 rounded-lg text-xs font-semibold text-left transition cursor-pointer"
            >
              Web Sajt Studio (UI Dizajner)
            </button>
            <button
              @click="runInstallmentAudit"
              class="w-full bg-amber-500/15 hover:bg-amber-500/25 text-amber-300 border border-amber-500/40 px-3 py-2 rounded-lg text-xs font-semibold text-left transition cursor-pointer"
            >
              Kontrola rata i dugovanja putnika
            </button>
          </div>
        </div>

        <div>
          <div class="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-2">
            Tvoji AI Sub-Agenti ({{ workspace.blueprint.enabled_agents.length }})
          </div>
          <div class="space-y-2 max-h-56 overflow-y-auto pr-1">
            <div
              v-for="ag in workspace.blueprint.enabled_agents"
              :key="ag.agent_code"
              class="bg-slate-950/80 border border-slate-800 rounded-lg p-2.5 flex items-start justify-between gap-2"
            >
              <div>
                <div class="text-xs font-semibold text-emerald-400">{{ ag.display_name }}</div>
                <p class="text-[11px] text-slate-400 mt-1 leading-snug">{{ ag.system_instruction }}</p>
              </div>
              <button
                @click="deleteSubAgent(ag.agent_code)"
                title="Ukloni sub-agenta"
                class="text-slate-500 hover:text-rose-400 text-xs px-1 cursor-pointer"
              >
                &times;
              </button>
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
    <main class="flex-1 p-8 max-w-6xl space-y-6">
      <div class="flex items-center justify-between border-b border-slate-800/80 pb-4">
        <div class="text-xs text-slate-400">
          Express-Web Poslovna Platforma &bull; <span class="text-slate-200 font-medium">{{ workspace.company_name }}</span>
        </div>

        <div class="relative">
          <button
            @click="isUserMenuOpen = !isUserMenuOpen"
            class="flex items-center gap-2.5 bg-slate-900 hover:bg-slate-800 border border-slate-700 px-3.5 py-2 rounded-xl text-xs font-semibold text-white cursor-pointer transition"
          >
            <span class="w-6 h-6 rounded-full bg-indigo-600 flex items-center justify-center text-[11px] font-bold">
              {{ workspace.company_name.charAt(0) }}
            </span>
            <span>{{ workspace.company_name }}</span>
            <span class="text-slate-400">&#9662;</span>
          </button>

          <div
            v-if="isUserMenuOpen"
            class="absolute right-0 mt-2 w-60 bg-slate-900 border border-slate-700 rounded-xl shadow-2xl py-1.5 z-50 text-xs"
          >
            <router-link
              to="/"
              @click="isUserMenuOpen = false"
              class="block px-4 py-2.5 text-slate-200 hover:bg-slate-800 transition"
            >
              &larr; Povratak na javnu stranicu
            </router-link>
            <a
              :href="'/p/' + workspace.slug"
              target="_blank"
              @click="isUserMenuOpen = false"
              class="block px-4 py-2.5 text-sky-300 hover:bg-slate-800 transition"
            >
              Javni sajt agencije &nearr;
            </a>

            <div class="border-t border-slate-800 my-1"></div>
            <button
              @click="logout"
              class="w-full text-left px-4 py-2.5 text-rose-400 hover:bg-slate-800 font-medium cursor-pointer transition"
            >
              Odjavi se
            </button>
          </div>
        </div>
      </div>
      <!-- KARTICA: WEB SAJT STUDIO -->
      <section v-if="activeTab === 'web_studio'" class="space-y-6">
        <div class="bg-gradient-to-r from-sky-950/70 via-slate-900 to-slate-900 border border-sky-500/40 rounded-2xl p-6 shadow-xl space-y-4">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <span class="text-xs font-bold uppercase tracking-wider text-sky-400">Web UI Architect Sub-Agent</span>
              <h2 class="text-xl font-bold text-white mt-0.5">Web Sajt Studio — {{ workspace.company_name }}</h2>
              <p class="text-xs text-slate-400 mt-1">
                Opiši kakav sajt želiš ili klikni na brze predloge ispod. Javna adresa: <code class="text-sky-300">/p/{{ workspace.slug }}</code>
              </p>
            </div>
            <a
              :href="'/p/' + workspace.slug"
              target="_blank"
              class="bg-sky-600 hover:bg-sky-500 text-white text-xs font-bold px-4 py-2.5 rounded-xl transition"
            >
              Pregledaj živi sajt &nearr;
            </a>
          </div>

          <div class="flex flex-wrap gap-2">
            <button
              v-for="qr in webQuickReplies"
              :key="qr"
              @click="sendToWebDesigner(qr)"
              :disabled="isWebDesignerBusy"
              class="bg-slate-800 hover:bg-sky-600/30 text-sky-300 border border-sky-500/30 px-3 py-1.5 rounded-full text-xs font-medium transition cursor-pointer"
            >
              + {{ qr }}
            </button>
          </div>

          <form @submit.prevent="sendToWebDesigner()" class="flex gap-3">
            <input
              v-model="webPrompt"
              type="text"
              placeholder="npr. Želim navigaciju: O nama, Naša ponuda, First i Last minute, Kontakt..."
              class="flex-1 bg-slate-950 border border-slate-700 rounded-xl px-4 py-2.5 text-sm text-white focus:border-sky-500 focus:outline-none"
            />
            <button
              type="submit"
              :disabled="isWebDesignerBusy"
              class="bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-white text-sm font-semibold px-5 py-2.5 rounded-xl cursor-pointer shrink-0"
            >
              {{ isWebDesignerBusy ? 'Dizajniranje...' : 'Primeni na sajt' }}
            </button>
          </form>

          <div v-if="webDesignerReply" class="bg-slate-950/90 border border-sky-500/30 rounded-xl p-4 text-xs text-slate-200 leading-relaxed">
            <span class="font-bold text-sky-400">Web UI Dizajner: </span>{{ webDesignerReply }}
          </div>
        </div>
      </section>

      <!-- KARTICA: INTERNI RADNI PROSTOR -->
      <template v-else-if="currentEntity">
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
            Dodaj ili obriši polja/evidencije kroz razgovor (npr. „Obriši evidenciju Turoperatori” ili „Obriši polje Broj ugovora”).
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

        <!-- IZVEŠTAJ KONTROLE RATA -->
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
          <div v-if="installmentAuditResult.stavke.length" class="overflow-x-auto border border-slate-800 rounded-xl">
            <table class="w-full text-left text-xs">
              <thead class="bg-slate-950 text-slate-400 border-b border-slate-800">
                <tr>
                  <th class="px-4 py-2.5">Putnik</th>
                  <th class="px-4 py-2.5">Aranžman</th>
                  <th class="px-4 py-2.5">Ukupno</th>
                  <th class="px-4 py-2.5">Avans</th>
                  <th class="px-4 py-2.5">Preostali dug</th>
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
                  <td class="px-4 py-2.5 text-amber-200">{{ s.status }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <!-- REZULTAT SUB-AGENATA -->
        <section v-if="activeWorkflowResult" class="bg-slate-900 border border-emerald-500/40 rounded-2xl p-6 space-y-4">
          <div class="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
            <h3 class="text-base font-bold text-emerald-400">Izveštaj Sub-Agenata za izabrani zapis</h3>
            <div class="flex items-center gap-2" v-if="activeWorkflowResult.record_id">
              <button
                @click="downloadExportFile('/export/voucher-pdf/' + activeWorkflowResult.record_id, 'putnicki-vaucer.pdf')"
                class="bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold px-3.5 py-1.5 rounded-lg cursor-pointer"
              >
                Preuzmi PDF Vaučer
              </button>
              <button
                @click="downloadExportFile('/export/sef-xml/' + activeWorkflowResult.record_id + '?commission_rate=' + commissionRate, 'sef-efaktura.xml')"
                class="bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold px-3.5 py-1.5 rounded-lg cursor-pointer"
              >
                Preuzmi SEF XML (UBL 2.1)
              </button>
              <button @click="activeWorkflowResult = null" class="text-xs text-slate-400 hover:text-white ml-2 cursor-pointer">Zatvori &times;</button>
            </div>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div class="bg-slate-950 border border-slate-800 rounded-xl p-4 text-xs space-y-1.5">
              <div class="font-bold text-indigo-400 uppercase tracking-wider mb-2">1. Obračun Subagentske Provizije</div>
              <div>Bruto cena: <span class="font-semibold text-white">{{ activeWorkflowResult.commission_report.bruto_cena_aranzmana }} EUR</span></div>
              <div>Zarada agencije: <span class="font-bold text-emerald-400">{{ activeWorkflowResult.commission_report.zarada_subagenta }} EUR</span></div>
              <div>Neto turoperatoru: <span class="font-semibold text-white">{{ activeWorkflowResult.commission_report.neto_uplata_turoperatoru }} EUR</span></div>
            </div>
            <div class="bg-slate-950 border border-slate-800 rounded-xl p-4 text-xs space-y-1.5">
              <div class="font-bold text-indigo-400 uppercase tracking-wider mb-2">2. Nacrt SEF e-Fakture</div>
              <div>Broj fakture: <span class="font-semibold text-white">{{ activeWorkflowResult.sef_invoice_draft.broj_fakture }}</span></div>
              <div>Iznos: <span class="font-bold text-emerald-400">{{ activeWorkflowResult.sef_invoice_draft.iznos_za_naplatu }} EUR</span></div>
            </div>
          </div>
          <div class="bg-slate-950 border border-slate-800 rounded-xl p-4 text-xs">
            <pre class="whitespace-pre-wrap font-mono text-slate-300 text-xs">{{ activeWorkflowResult.travel_voucher_text }}</pre>
          </div>
        </section>

        <!-- FORMA ZA UNOS I IZMENU (SA RELACIJSKIM POVEZIVANJEM ARANŽMANA) -->
        <div>
          <div class="flex items-center justify-between mb-4">
            <h2 class="text-xl font-bold text-white">{{ currentEntity.plural_label }}</h2>
            <span v-if="editingRecordId" class="bg-amber-500/20 text-amber-300 border border-amber-500/40 px-3 py-1 rounded-full text-xs font-semibold">
              Režim izmene zapisa
            </span>
          </div>

          <form
            @submit.prevent="saveRecord"
            :class="editingRecordId ? 'border-amber-500/60' : 'border-slate-800'"
            class="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6 bg-slate-900 p-5 rounded-xl border transition"
          >
            <div v-for="field in currentEntity.fields" :key="field.name">
              <label class="block text-xs text-slate-300 mb-1">
                {{ field.label }} <span v-if="field.required" class="text-rose-400">*</span>
                <span v-if="isArrangementLookupField(field)" class="text-[11px] text-sky-400 ml-1">(auto-popunjava cenu i polazak)</span>
              </label>

              <!-- Relacijski padajući meni za izbor postojećeg aranžmana kod unosa putnika -->
              <select
                v-if="isArrangementLookupField(field)"
                :value="formValues[field.name] || ''"
                @change="onSelectArrangementForPassenger($event.target.value)"
                :required="field.required"
                class="w-full bg-slate-950 border border-sky-500/50 rounded-lg px-3 py-2 text-sm text-white"
              >
                <option value="" disabled>Izaberi postojeći aranžman iz baze...</option>
                <option
                  v-for="ar in availableArrangements"
                  :key="ar.id"
                  :value="ar.data.destinacija"
                >
                  {{ ar.data.destinacija }} — {{ ar.data.cena_aranzmana || 0 }} EUR (polazak: {{ ar.data.datum_polaska || '-' }})
                </option>
              </select>

              <select
                v-else-if="field.field_type === 'select'"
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

            <!-- UPLOAD FOTOGRAFIJE I DOKUMENTA -->
            <div class="bg-slate-950/70 border border-dashed border-slate-700 rounded-lg p-3">
              <label class="block text-xs text-sky-300 font-medium mb-1">Naslovna fotografija (za javni sajt)</label>
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp"
                @change="handleFileUpload($event, 'cover_image_url')"
                class="text-xs text-slate-400 file:mr-3 file:py-1.5 file:px-3 file:rounded-md file:border-0 file:text-xs file:font-semibold file:bg-sky-600/20 file:text-sky-300 hover:file:bg-sky-600/30"
              />
              <div v-if="formValues.cover_image_url" class="text-[11px] text-emerald-400 mt-1 flex items-center justify-between">
                <span>Slika aktivna: {{ formValues.cover_image_url_name || 'otpremljeno' }}</span>
                <button type="button" @click="delete formValues.cover_image_url" class="text-rose-400 underline cursor-pointer">Ukloni</button>
              </div>
            </div>

            <div class="bg-slate-950/70 border border-dashed border-slate-700 rounded-lg p-3">
              <label class="block text-xs text-indigo-300 font-medium mb-1">Prateći dokument / Program putovanja (PDF)</label>
              <input
                type="file"
                accept=".pdf,.doc,.docx"
                @change="handleFileUpload($event, 'attachment_url')"
                class="text-xs text-slate-400 file:mr-3 file:py-1.5 file:px-3 file:rounded-md file:border-0 file:text-xs file:font-semibold file:bg-indigo-600/20 file:text-indigo-300 hover:file:bg-indigo-600/30"
              />
              <div v-if="formValues.attachment_url" class="text-[11px] text-emerald-400 mt-1 flex items-center justify-between">
                <span>Dokument aktivan: {{ formValues.attachment_url_name || 'otpremljeno' }}</span>
                <button type="button" @click="delete formValues.attachment_url" class="text-rose-400 underline cursor-pointer">Ukloni</button>
              </div>
            </div>

            <div class="md:col-span-2 flex justify-end gap-3 pt-2">
              <button
                v-if="editingRecordId"
                type="button"
                @click="cancelEditRecord"
                class="border border-slate-700 hover:bg-slate-800 text-slate-300 text-sm font-medium px-4 py-2.5 rounded-lg cursor-pointer"
              >
                Otkaži izmenu
              </button>
              <button
                type="submit"
                :disabled="isSavingRecord || isUploadingFile"
                :class="editingRecordId ? 'bg-amber-600 hover:bg-amber-500' : 'bg-emerald-600 hover:bg-emerald-500'"
                class="disabled:opacity-50 text-white text-sm font-medium px-5 py-2.5 rounded-lg cursor-pointer"
              >
                {{ isUploadingFile ? 'Otpremanje fajla...' : (isSavingRecord ? 'Čuvanje...' : (editingRecordId ? 'Sačuvaj izmene' : '+ Dodaj u ' + currentEntity.plural_label)) }}
              </button>
            </div>
          </form>

          <!-- TABELA SA PRILOZIMA, AI OBRADOM, IZMENOM I BRISANJEM -->
          <div class="bg-slate-900 border border-slate-800 rounded-xl p-5">
            <h3 class="text-sm font-semibold text-slate-300 mb-3">Sačuvani zapisi ({{ records.length }})</h3>
            <div v-if="!records.length" class="text-xs text-slate-500 border border-dashed border-slate-800 rounded-lg p-6 text-center">
              Još uvek nema unetih zapisa za {{ currentEntity.plural_label }}.
            </div>
            <div v-else class="overflow-x-auto border border-slate-800 rounded-lg">
              <table class="w-full text-left text-xs">
                <thead class="bg-slate-950 text-slate-400 border-b border-slate-800">
                  <tr>
                    <th class="px-3 py-3 font-medium">Mediji</th>
                    <th v-for="field in currentEntity.fields" :key="field.name" class="px-4 py-3 font-medium">
                      {{ field.label }}
                    </th>
                    <th class="px-4 py-3 font-medium text-right">Akcije</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-800">
                  <tr
                    v-for="rec in records"
                    :key="rec.id"
                    :class="editingRecordId === rec.id ? 'bg-amber-500/10' : 'hover:bg-slate-800/40'"
                  >
                    <td class="px-3 py-2.5">
                      <div class="flex items-center gap-2">
                        <img
                          v-if="rec.data.cover_image_url"
                          :src="rec.data.cover_image_url"
                          class="w-10 h-10 object-cover rounded-md border border-slate-700"
                        />
                        <a
                          v-if="rec.data.attachment_url"
                          :href="rec.data.attachment_url"
                          target="_blank"
                          class="text-[11px] text-indigo-300 underline"
                        >
                          PDF
                        </a>
                        <span v-if="!rec.data.cover_image_url && !rec.data.attachment_url" class="text-slate-600">-</span>
                      </div>
                    </td>
                    <td v-for="field in currentEntity.fields" :key="field.name" class="px-4 py-3 text-slate-200">
                      {{ rec.data[field.name] ?? '-' }}
                    </td>
                    <td class="px-4 py-3 text-right whitespace-nowrap space-x-2">
                      <button
                        @click="runAgentsOnRecord(rec.id)"
                        class="bg-indigo-600/20 hover:bg-indigo-600 text-indigo-300 hover:text-white border border-indigo-500/40 px-2.5 py-1.5 rounded-lg text-xs font-medium transition cursor-pointer"
                      >
                        AI Obrada
                      </button>
                      <button
                        @click="startEditRecord(rec)"
                        class="bg-amber-500/15 hover:bg-amber-500 text-amber-300 hover:text-slate-950 border border-amber-500/40 px-2.5 py-1.5 rounded-lg text-xs font-medium transition cursor-pointer"
                      >
                        Izmeni
                      </button>
                      <button
                        @click="deleteRecord(rec.id)"
                        class="bg-rose-600/15 hover:bg-rose-600 text-rose-300 hover:text-white border border-rose-500/40 px-2.5 py-1.5 rounded-lg text-xs font-medium transition cursor-pointer"
                      >
                        Obriši
                      </button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </template>
    </main>
  </div>
</template>



