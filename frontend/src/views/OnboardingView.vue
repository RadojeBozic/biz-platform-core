<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()
const API_BASE = 'http://127.0.0.1:8000/api/v1'

const form = ref({
  company_name: '',
  pib: '',
  email: '',
  password: '',
  activity_description: ''
})

const isGenerating = ref(false)
const errorMsg = ref('')

async function handleRegister() {
  isGenerating.value = true
  errorMsg.value = ''
  try {
    const res = await fetch(API_BASE + '/auth/register-tenant', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(form.value)
    })
    const data = await res.json()
    if (!res.ok) {
      throw new Error(data.detail || 'Greška prilikom generisanja aplikacije.')
    }
    localStorage.setItem('biz_token', data.access_token)
    router.push('/app')
  } catch (e) {
    errorMsg.value = e.message
  } finally {
    isGenerating.value = false
  }
}
</script>

<template>
  <div class="min-h-screen bg-slate-950 text-slate-100 flex flex-col justify-center items-center p-6">
    <div class="w-full max-w-xl">
      <div class="flex items-center justify-between mb-8">
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 rounded-xl bg-indigo-600 flex items-center justify-center font-bold text-white text-lg">B</div>
          <div>
            <h1 class="text-xl font-bold tracking-tight">Biz Platform</h1>
            <p class="text-xs text-slate-400">Kreiraj poslovni softver prilagođen tvojoj firmi</p>
          </div>
        </div>
        <router-link to="/login" class="text-sm text-indigo-400 hover:text-indigo-300 font-medium">
          &larr; Nazad na početnu | Prijavi se &rarr;
        </router-link>
      </div>

      <div class="bg-slate-900 border border-slate-800 rounded-2xl p-7 shadow-2xl">
        <h2 class="text-lg font-semibold text-white mb-1">Pokreni svoju poslovnu aplikaciju</h2>
        <p class="text-xs text-slate-400 mb-6">
          Opiši čime se tvoja firma bavi. Naš AI arhitekta će automatski podesiti module, bazu podataka, SEF fakturisanje i specijalizovane agente samo za tebe.
        </p>

        <form @submit.prevent="handleRegister" class="space-y-4">
          <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div class="md:col-span-2">
              <label class="block text-xs text-slate-300 mb-1">Naziv tvoje firme *</label>
              <input
                v-model="form.company_name"
                type="text"
                placeholder="npr. Sunce Travel DOO"
                class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
                required
              />
            </div>
            <div>
              <label class="block text-xs text-slate-300 mb-1">PIB</label>
              <input
                v-model="form.pib"
                type="text"
                placeholder="112233445"
                class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label class="block text-xs text-slate-300 mb-1">Poslovni email *</label>
              <input
                v-model="form.email"
                type="email"
                placeholder="vlasnik@suncetravel.rs"
                class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
                required
              />
            </div>
            <div>
              <label class="block text-xs text-slate-300 mb-1">Lozinka *</label>
              <input
                v-model="form.password"
                type="password"
                placeholder="Minimum 6 karaktera"
                minlength="6"
                class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
                required
              />
            </div>
          </div>

          <div>
            <label class="block text-xs text-slate-300 mb-1">Opiši delatnost i kako posluješ *</label>
            <textarea
              v-model="form.activity_description"
              rows="4"
              placeholder="npr. Otvaram turističku agenciju subagenta. Prodajemo letovanja i zimovanja, izdajemo putničke vaučere, pratimo rate putnika i izdajemo SEF e-fakture..."
              class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
              required
            ></textarea>
          </div>

          <button
            type="submit"
            :disabled="isGenerating"
            class="w-full bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white font-semibold py-3 rounded-xl text-sm transition cursor-pointer shadow-lg shadow-indigo-600/20"
          >
            {{ isGenerating ? 'Generišem tvoj poslovni sistem...' : 'Kreiraj moju aplikaciju' }}
          </button>
        </form>

        <p v-if="errorMsg" class="mt-4 text-xs text-rose-400 bg-rose-950/50 border border-rose-800 rounded-lg p-3">
          {{ errorMsg }}
        </p>
      </div>
    </div>
  </div>
</template>

