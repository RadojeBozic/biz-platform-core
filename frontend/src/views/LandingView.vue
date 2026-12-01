<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()
const API_BASE = 'http://127.0.0.1:8000/api/v1'

const loggedInCompany = ref(null)
const isSuperAdmin = ref(localStorage.getItem('biz_role') === 'superadmin')
const isCheckingSession = ref(true)

onMounted(async () => {
  const token = localStorage.getItem('biz_token')
  if (!token) {
    isCheckingSession.value = false
    return
  }
  try {
    const res = await fetch(API_BASE + '/workspace/me', {
      headers: { 'Authorization': 'Bearer ' + token }
    })
    if (res.ok) {
      const data = await res.json()
      loggedInCompany.value = data.company_name
    } else {
      localStorage.removeItem('biz_token')
    }
  } catch {
    // ostajemo u javnom režimu
  } finally {
    isCheckingSession.value = false
  }
})
</script>

<template>
  <div class="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
    <header class="sticky top-0 z-30 border-b border-slate-800/80 bg-slate-950/90 backdrop-blur px-6 py-4">
      <div class="max-w-6xl mx-auto flex flex-wrap items-center justify-between gap-4">
        <div class="flex items-center gap-3">
          <div class="w-9 h-9 rounded-xl bg-indigo-600 flex items-center justify-center font-extrabold text-white shadow-lg shadow-indigo-600/30">
            EW
          </div>
          <div>
            <div class="font-bold text-white text-base tracking-tight">Express-Web Poslovna Platforma</div>
            <div class="text-[11px] text-slate-400">biz.express-web.express &bull; AI SaaS za moderne firme</div>
          </div>
        </div>

        <nav class="flex flex-wrap items-center gap-4 text-xs">
          <a href="#moduli" class="text-slate-300 hover:text-white transition">Moduli</a>
          <a href="#turizam" class="text-slate-300 hover:text-white transition">Turističke agencije</a>

          <template v-if="!isCheckingSession && loggedInCompany">
            <span class="bg-emerald-500/15 text-emerald-300 border border-emerald-500/40 px-3 py-1.5 rounded-full font-semibold">
              Već ste prijavljeni ({{ loggedInCompany }})
            </span>
            <button
              @click="router.push(isSuperAdmin ? '/admin' : '/app')"
              class="bg-indigo-600 hover:bg-indigo-500 text-white font-semibold px-4 py-2 rounded-lg cursor-pointer transition"
            >
              Otvori Dashboard &rarr;
            </button>
          </template>

          <template v-else-if="!isCheckingSession">
            <router-link
              to="/login"
              class="border border-slate-700 hover:bg-slate-800 text-slate-200 font-semibold px-4 py-2 rounded-lg transition"
            >
              Prijavi se
            </router-link>
            <router-link
              to="/register"
              class="bg-indigo-600 hover:bg-indigo-500 text-white font-semibold px-4 py-2 rounded-lg transition"
            >
              Registruj firmu
            </router-link>
          </template>
        </nav>
      </div>
    </header>

    <section class="bg-gradient-to-b from-indigo-950/60 via-slate-950 to-slate-950 py-20 px-6 border-b border-slate-800/60">
      <div class="max-w-4xl mx-auto text-center space-y-6">
        <span class="inline-block bg-indigo-500/15 text-indigo-300 border border-indigo-500/30 text-xs font-semibold px-3.5 py-1 rounded-full">
          AI-Native Poslovni Softver &bull; Prilagođava se tvojoj firmi kroz razgovor
        </span>

        <h1 class="text-4xl md:text-6xl font-extrabold text-white tracking-tight leading-tight">
          Jedna poslovna platforma, <span class="text-indigo-400">beskonačno mogućnosti</span> za tvoj biznis
        </h1>

        <p class="text-slate-300 text-base md:text-lg max-w-2xl mx-auto leading-relaxed">
          Express-Web spaja upravljanje poslovanjem, AI agente, automatsko fakturisanje i javnu web prezentaciju firme u jedinstven sistem — bez programiranja.
        </p>

        <div class="pt-4 flex flex-wrap items-center justify-center gap-4">
          <template v-if="loggedInCompany">
            <button
              @click="router.push(isSuperAdmin ? '/admin' : '/app')"
              class="bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-sm px-7 py-3.5 rounded-xl shadow-lg cursor-pointer transition"
            >
              Nastavi rad u Dashboard-u ({{ loggedInCompany }}) &rarr;
            </button>
            <button
              @click="router.push('/admin')"
              class="border border-slate-700 hover:bg-slate-800 text-slate-200 font-semibold text-sm px-6 py-3.5 rounded-xl cursor-pointer transition"
            >
              Admin Panel Platforme
            </button>
          </template>
          <template v-else>
            <router-link
              to="/register"
              class="bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-sm px-7 py-3.5 rounded-xl shadow-lg shadow-indigo-600/25 transition"
            >
              Kreiraj nalog za svoju firmu &rarr;
            </router-link>
            <router-link
              to="/login"
              class="border border-slate-700 hover:bg-slate-800 text-slate-200 font-semibold text-sm px-6 py-3.5 rounded-xl transition"
            >
              Prijava postojećih korisnika
            </router-link>
          </template>
        </div>
      </div>
    </section>

    <main class="flex-1 max-w-6xl w-full mx-auto px-6 py-16 space-y-20">
      <section id="turizam" class="bg-slate-900/90 border border-indigo-500/30 rounded-3xl p-8 md:p-10 shadow-2xl space-y-8">
        <div class="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-6">
          <div>
            <span class="text-xs font-bold uppercase tracking-wider text-emerald-400">Aktivni Vertikalni Modul v1.0</span>
            <h2 class="text-2xl md:text-3xl font-bold text-white mt-1">Modul za Turističke Agencije i Subagente</h2>
            <p class="text-sm text-slate-400 mt-1">
              Kompletno operativno okruženje razvijeno za turističke agencije u Srbiji i regionu.
            </p>
          </div>
          <router-link
            :to="loggedInCompany ? '/app' : '/register'"
            class="bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold px-5 py-3 rounded-xl transition"
          >
            {{ loggedInCompany ? 'Otvori turistički modul' : 'Pokreni za svoju agenciju' }}
          </router-link>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-3 gap-6 text-xs">
          <div class="bg-slate-950 border border-slate-800 rounded-2xl p-5 space-y-2">
            <div class="text-indigo-400 font-bold text-sm">1. Super-Agent & Sub-Agenti</div>
            <p class="text-slate-300 leading-relaxed">
              Automatski obračun subagentske provizije, generisanje nacrta SEF e-faktura (UBL 2.1 XML) i PDF putničkih vaučera jednim klikom.
            </p>
          </div>
          <div class="bg-slate-950 border border-slate-800 rounded-2xl p-5 space-y-2">
            <div class="text-amber-400 font-bold text-sm">2. CRM Putnika i Kontrola Rata</div>
            <p class="text-slate-300 leading-relaxed">
              Praćenje avansa, preostalog duga i rokova uplate po svakom putniku, sa automatskim upozorenjima 15 dana pre polaska.
            </p>
          </div>
          <div class="bg-slate-950 border border-slate-800 rounded-2xl p-5 space-y-2">
            <div class="text-sky-400 font-bold text-sm">3. Web Sajt Studio & Online Ponuda</div>
            <p class="text-slate-300 leading-relaxed">
              Kroz razgovor sa UI Dizajner agentom kreiraj javni sajt svoje agencije sa pretragom aranžmana i online rezervacijama putnika.
            </p>
          </div>
        </div>
      </section>

      <section id="moduli" class="space-y-6">
        <div class="text-center max-w-2xl mx-auto">
          <h2 class="text-2xl font-bold text-white">Modularna arhitektura Express-Web platforme</h2>
          <p class="text-xs text-slate-400 mt-1">
            Svaka firma dobija izolovanu bazu podataka i AI arhitektu koji prilagođava evidencije njenoj delatnosti.
          </p>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-3 gap-5 text-xs">
          <div class="bg-slate-900 border border-emerald-500/40 rounded-2xl p-6 space-y-2">
            <span class="bg-emerald-500/15 text-emerald-300 px-2.5 py-0.5 rounded-full text-[11px] font-semibold">Dostupno odmah</span>
            <h3 class="text-base font-bold text-white pt-1">Turizam & Putovanja</h3>
            <p class="text-slate-400 leading-relaxed">Aranžmani, turoperatori, putnici, rate, vaučeri, SEF XML i javni portal agencije.</p>
          </div>
          <div class="bg-slate-900/60 border border-slate-800 rounded-2xl p-6 space-y-2">
            <span class="bg-slate-800 text-slate-400 px-2.5 py-0.5 rounded-full text-[11px] font-semibold">U pripremi</span>
            <h3 class="text-base font-bold text-slate-200 pt-1">Građevinarstvo & Nadzor</h3>
            <p class="text-slate-400 leading-relaxed">Građevinski dnevnici, predmeri i predračuni, situacije i praćenje podizvođača.</p>
          </div>
          <div class="bg-slate-900/60 border border-slate-800 rounded-2xl p-6 space-y-2">
            <span class="bg-slate-800 text-slate-400 px-2.5 py-0.5 rounded-full text-[11px] font-semibold">U pripremi</span>
            <h3 class="text-base font-bold text-slate-200 pt-1">Usluge, Servisi & Trgovina</h3>
            <p class="text-slate-400 leading-relaxed">Radni nalozi, magacin, ponude, fakturisanje i automatski AI asistenti za klijente.</p>
          </div>
        </div>
      </section>
    </main>

    <footer class="border-t border-slate-800 bg-slate-900/60 py-8 px-6 text-xs text-slate-400">
      <div class="max-w-6xl mx-auto flex flex-wrap items-center justify-between gap-4">
        <div>
          <strong class="text-white">Express-Web Poslovna Platforma</strong> &bull;
          <span>biz.express-web.express</span>
        </div>
        <div class="flex items-center gap-5">
          <router-link to="/register" class="hover:text-white">Registracija firme</router-link>
          <router-link to="/login" class="hover:text-white">Prijava</router-link>
          <router-link v-if="loggedInCompany" to="/admin" class="text-indigo-400 hover:text-indigo-300">Admin Panel</router-link>
        </div>
      </div>
    </footer>
  </div>
</template>

