<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()
const API_BASE = 'http://127.0.0.1:8000/api/v1'

const email = ref('')
const password = ref('')
const isLoading = ref(false)
const errorMsg = ref('')

async function handleLogin() {
  isLoading.value = true
  errorMsg.value = ''
  try {
    const res = await fetch(API_BASE + '/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: email.value, password: password.value })
    })
    const data = await res.json()
    if (!res.ok) {
      throw new Error(data.detail || 'Neuspešna prijava.')
    }
    localStorage.setItem('biz_token', data.access_token)
    localStorage.setItem('biz_role', data.role || 'owner'); router.push(data.role === 'superadmin' ? '/admin' : '/app')
  } catch (e) {
    errorMsg.value = e.message
  } finally {
    isLoading.value = false
  }
}
</script>

<template>
  <div class="min-h-screen bg-slate-950 text-slate-100 flex flex-col justify-center items-center p-6">
    <div class="w-full max-w-md bg-slate-900 border border-slate-800 rounded-2xl p-7 shadow-2xl">
      <h2 class="text-xl font-bold text-white mb-1">Prijava u poslovnu aplikaciju</h2>
      <p class="text-xs text-slate-400 mb-6">Unesi svoje podatke za pristup radnom prostoru tvoje firme.</p>

      <form @submit.prevent="handleLogin" class="space-y-4">
        <div>
          <label class="block text-xs text-slate-300 mb-1">Email adresa</label>
          <input
            v-model="email"
            type="email"
            class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
            required
          />
        </div>
        <div>
          <label class="block text-xs text-slate-300 mb-1">Lozinka</label>
          <input
            v-model="password"
            type="password"
            class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3.5 py-2.5 text-sm focus:border-indigo-500 focus:outline-none"
            required
          />
        </div>

        <button
          type="submit"
          :disabled="isLoading"
          class="w-full bg-indigo-600 hover:bg-indigo-500 text-white font-semibold py-2.5 rounded-xl text-sm transition cursor-pointer"
        >
          {{ isLoading ? 'Prijavljivanje...' : 'Prijavi se' }}
        </button>
      </form>

      <p v-if="errorMsg" class="mt-4 text-xs text-rose-400 bg-rose-950/50 border border-rose-800 rounded-lg p-3">
        {{ errorMsg }}
      </p>

      <div class="mt-6 pt-4 border-t border-slate-800 text-center">
        <router-link to="/register" class="text-xs text-slate-400 hover:text-indigo-400">
          Nemaš još aplikaciju za svoju firmu? Kreiraj je ovde &rarr;
        </router-link>
      </div>
    </div>
  </div>
</template>


