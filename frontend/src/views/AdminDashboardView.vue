<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()
const API_BASE = 'http://127.0.0.1:8000/api/v1'

const overview = ref(null)
const errorMsg = ref('')
const isLoading = ref(true)

const clientTenants = computed(() => {
  if (!overview.value?.tenants) return []
  return overview.value.tenants.filter(t => t.industry_code !== 'platform_admin')
})

function logoutAdmin() {
  localStorage.removeItem('biz_token')
  localStorage.removeItem('biz_role')
  router.push('/')
}

onMounted(async () => {
  const token = localStorage.getItem('biz_token')
  if (!token) {
    router.push('/login')
    return
  }
  try {
    const res = await fetch(API_BASE + '/admin/overview', {
      headers: { 'Authorization': 'Bearer ' + token }
    })
    if (res.status === 403) {
      errorMsg.value = 'Pristup odbijen: ovaj nalog nema administratorska prava.'
      return
    }
    if (!res.ok) {
      router.push('/login')
      return
    }
    overview.value = await res.json()
  } catch {
    errorMsg.value = 'Greška pri povezivanju sa serverom.'
  } finally {
    isLoading.value = false
  }
})
</script>

<template>
  <div class="min-h-screen bg-slate-950 text-slate-100 p-8">
    <div class="max-w-6xl mx-auto space-y-6">
      <header class="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <span class="text-xs font-bold uppercase tracking-wider text-indigo-400">Express-Web Platform Control</span>
          <h1 class="text-2xl font-bold text-white mt-0.5">Admin Dashboard — Evidencija Registrovanih Firmi</h1>
        </div>
        <div class="flex items-center gap-3 text-xs">
          <router-link to="/" class="border border-slate-700 hover:bg-slate-800 text-slate-200 px-4 py-2 rounded-lg transition">
            &larr; Javna stranica
          </router-link>
          <button
            @click="logoutAdmin"
            class="bg-rose-600/20 hover:bg-rose-600 text-rose-300 hover:text-white border border-rose-500/40 font-semibold px-4 py-2 rounded-lg cursor-pointer transition"
          >
            Odjavi se
          </button>
        </div>
      </header>

      <div v-if="isLoading" class="text-sm text-slate-400">Učitavanje podataka platforme...</div>

      <div v-else-if="errorMsg" class="bg-rose-500/15 border border-rose-500/40 text-rose-300 p-5 rounded-xl text-sm flex items-center justify-between">
        <span>{{ errorMsg }}</span>
        <button @click="logoutAdmin" class="bg-slate-800 text-white px-4 py-2 rounded-lg text-xs cursor-pointer">Odjavi se</button>
      </div>

      <template v-else-if="overview">
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div class="bg-slate-900 border border-slate-800 rounded-2xl p-5">
            <div class="text-xs text-slate-400">Ukupno registrovanih klijenata</div>
            <div class="text-3xl font-extrabold text-white mt-1">{{ clientTenants.length }}</div>
          </div>
          <div class="bg-slate-900 border border-slate-800 rounded-2xl p-5">
            <div class="text-xs text-slate-400">Aktivno okruženje</div>
            <div class="text-lg font-bold text-emerald-400 mt-2">biz.express-web.express</div>
          </div>
          <div class="bg-slate-900 border border-slate-800 rounded-2xl p-5">
            <div class="text-xs text-slate-400">Ukupno zapisa u bazama klijenata</div>
            <div class="text-3xl font-extrabold text-indigo-400 mt-1">
              {{ clientTenants.reduce((acc, t) => acc + t.records_count, 0) }}
            </div>
          </div>
        </div>

        <div class="bg-slate-900 border border-slate-800 rounded-2xl p-6">
          <h2 class="text-base font-bold text-white mb-4">Registrovani korisnici i klijentske aplikacije</h2>
          <div class="overflow-x-auto border border-slate-800 rounded-xl">
            <table class="w-full text-left text-xs">
              <thead class="bg-slate-950 text-slate-400 border-b border-slate-800">
                <tr>
                  <th class="px-4 py-3">Naziv firme</th>
                  <th class="px-4 py-3">Email vlasnika</th>
                  <th class="px-4 py-3">PIB</th>
                  <th class="px-4 py-3">Delatnost / Modul</th>
                  <th class="px-4 py-3">Broj zapisa</th>
                  <th class="px-4 py-3">Registrovano</th>
                  <th class="px-4 py-3 text-right">Javni portal</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-800">
                <tr v-for="t in clientTenants" :key="t.tenant_id" class="hover:bg-slate-800/40">
                  <td class="px-4 py-3 font-bold text-white">{{ t.company_name }}</td>
                  <td class="px-4 py-3 text-slate-300">{{ t.owner_email }}</td>
                  <td class="px-4 py-3 text-slate-400">{{ t.pib }}</td>
                  <td class="px-4 py-3">
                    <span class="bg-indigo-500/15 text-indigo-300 border border-indigo-500/30 px-2 py-0.5 rounded">
                      {{ t.industry_code }}
                    </span>
                  </td>
                  <td class="px-4 py-3 font-semibold text-emerald-400">{{ t.records_count }}</td>
                  <td class="px-4 py-3 text-slate-400">{{ t.created_at }}</td>
                  <td class="px-4 py-3 text-right">
                    <a
                      v-if="t.slug"
                      :href="'/p/' + t.slug"
                      target="_blank"
                      class="text-sky-400 hover:underline font-medium"
                    >
                      /p/{{ t.slug }} &nearr;
                    </a>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>
