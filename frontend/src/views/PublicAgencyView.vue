<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const API_BASE = 'http://127.0.0.1:8000/api/v1'

const siteData = ref(null)
const isLoading = ref(true)
const errorMsg = ref('')

const searchQuery = ref('')
const selectedSeason = ref('')
const maxPrice = ref('')

const selectedOffer = ref(null)
const bookingForm = ref({
  ime_prezime: '',
  broj_pasosa: '',
  telefon: '',
  aranzman: '',
  datum_polaska: '',
  ukupna_cena: 0,
  uplaceni_avans: 0,
  rok_uplate: ''
})
const isSubmittingBooking = ref(false)
const bookingSuccess = ref('')

const themeClasses = computed(() => {
  const t = siteData.value?.website?.theme_color || 'ocean'
  const map = {
    ocean: { btn: 'bg-sky-600 hover:bg-sky-500', badge: 'bg-sky-500/15 text-sky-300 border-sky-500/30', accent: 'text-sky-400', hero: 'from-sky-950 via-slate-900 to-slate-950' },
    emerald: { btn: 'bg-emerald-600 hover:bg-emerald-500', badge: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30', accent: 'text-emerald-400', hero: 'from-emerald-950 via-slate-900 to-slate-950' },
    amber: { btn: 'bg-amber-600 hover:bg-amber-500', badge: 'bg-amber-500/15 text-amber-300 border-amber-500/30', accent: 'text-amber-400', hero: 'from-amber-950 via-slate-900 to-slate-950' },
    indigo: { btn: 'bg-indigo-600 hover:bg-indigo-500', badge: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30', accent: 'text-indigo-400', hero: 'from-indigo-950 via-slate-900 to-slate-950' }
  }
  return map[t] || map.ocean
})

const filteredOffers = computed(() => {
  if (!siteData.value?.offers) return []
  return siteData.value.offers.filter(item => {
    const d = item.data || {}
    const dest = String(d.destinacija || '').toLowerCase()
    const season = String(d.tip_sezone || '')
    const price = Number(d.cena_aranzmana || 0)

    if (searchQuery.value && !dest.includes(searchQuery.value.toLowerCase())) return false
    if (selectedSeason.value && season !== selectedSeason.value) return false
    if (maxPrice.value && price > Number(maxPrice.value)) return false
    return true
  })
})

function openBookingModal(offer = null) {
  bookingSuccess.value = ''
  selectedOffer.value = offer || { data: {} }
  const d = offer?.data || {}
  const defaultDeadline = new Date(Date.now() + 14 * 86400000).toISOString().slice(0, 10)
  bookingForm.value = {
    ime_prezime: '',
    broj_pasosa: '',
    telefon: '',
    aranzman: d.destinacija || '',
    datum_polaska: d.datum_polaska || new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10),
    ukupna_cena: Number(d.cena_aranzmana || 0),
    uplaceni_avans: Math.round(Number(d.cena_aranzmana || 0) * 0.3),
    rok_uplate: defaultDeadline
  }
}

async function submitBooking() {
  isSubmittingBooking.value = true
  try {
    const res = await fetch(`${API_BASE}/public/${route.params.slug}/book`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(bookingForm.value)
    })
    const data = await res.json()
    if (res.ok) {
      bookingSuccess.value = data.message
    }
  } finally {
    isSubmittingBooking.value = false
  }
}

onMounted(async () => {
  try {
    const res = await fetch(`${API_BASE}/public/${route.params.slug}/site`)
    if (!res.ok) throw new Error('Agencija nije pronađena.')
    siteData.value = await res.json()
  } catch (e) {
    errorMsg.value = e.message
  } finally {
    isLoading.value = false
  }
})
</script>

<template>
  <div v-if="isLoading" class="min-h-screen bg-slate-950 text-slate-300 flex items-center justify-center">
    Učitavanje prezentacije agencije...
  </div>

  <div v-else-if="errorMsg" class="min-h-screen bg-slate-950 text-rose-400 flex items-center justify-center">
    {{ errorMsg }}
  </div>

  <div v-else-if="siteData" class="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
    <!-- GORNJA NAVIGACIJA -->
    <header class="sticky top-0 z-30 border-b border-slate-800/80 bg-slate-950/90 backdrop-blur px-6 py-4">
      <div class="max-w-6xl mx-auto flex flex-wrap items-center justify-between gap-4">
        <div class="flex items-center gap-3">
          <div :class="themeClasses.btn" class="w-9 h-9 rounded-xl flex items-center justify-center font-bold text-white">
            {{ siteData.company_name.charAt(0) }}
          </div>
          <div>
            <div class="font-bold text-white text-base">{{ siteData.company_name }}</div>
            <div class="text-[11px] text-slate-400">Turistička agencija</div>
          </div>
        </div>

        <nav class="flex flex-wrap items-center gap-5 text-sm text-slate-300">
          <a
            v-for="link in siteData.website.navbar_links"
            :key="link"
            :href="'#' + link.toLowerCase().replace(/\s+/g, '-')"
            class="hover:text-white transition"
          >
            {{ link }}
          </a>
          <button
            @click="openBookingModal(null)"
            :class="themeClasses.btn"
            class="text-white text-xs font-semibold px-4 py-2 rounded-lg cursor-pointer transition"
          >
            Rezerviši putovanje
          </button>
        </nav>
      </div>
    </header>

    <!-- HERO + PRETRAGA -->
    <section :class="themeClasses.hero" class="bg-gradient-to-b py-16 px-6 border-b border-slate-800/60">
      <div class="max-w-5xl mx-auto text-center space-y-5">
        <span :class="themeClasses.badge" class="inline-block text-xs font-semibold px-3 py-1 rounded-full border">
          Zvanična online ponuda aranžmana
        </span>
        <h1 class="text-3xl md:text-5xl font-extrabold text-white tracking-tight">
          {{ siteData.website.hero_title }}
        </h1>
        <p class="text-slate-300 max-w-2xl mx-auto text-sm md:text-base">
          {{ siteData.website.hero_subtitle }}
        </p>

        <div v-if="siteData.website.show_search_bar" class="mt-8 bg-slate-900/90 border border-slate-800 p-4 rounded-2xl shadow-2xl grid grid-cols-1 md:grid-cols-4 gap-3 text-left">
          <div class="md:col-span-2">
            <label class="block text-[11px] text-slate-400 mb-1">Destinacija</label>
            <input
              v-model="searchQuery"
              type="text"
              placeholder="Pretraži npr. Tasos, Halkidiki, Zlatibor..."
              class="w-full bg-slate-950 border border-slate-700 rounded-xl px-3.5 py-2.5 text-sm text-white focus:outline-none"
            />
          </div>
          <div>
            <label class="block text-[11px] text-slate-400 mb-1">Tip ponude / sezone</label>
            <select
              v-model="selectedSeason"
              class="w-full bg-slate-950 border border-slate-700 rounded-xl px-3 py-2.5 text-sm text-white"
            >
              <option value="">Sve ponude</option>
              <option v-for="opt in siteData.season_options" :key="opt" :value="opt">{{ opt }}</option>
            </select>
          </div>
          <div>
            <label class="block text-[11px] text-slate-400 mb-1">Maksimalna cena (EUR)</label>
            <input
              v-model="maxPrice"
              type="number"
              placeholder="npr. 1000"
              class="w-full bg-slate-950 border border-slate-700 rounded-xl px-3.5 py-2.5 text-sm text-white"
            />
          </div>
        </div>
      </div>
    </section>

    <main class="flex-1 max-w-6xl w-full mx-auto px-6 py-12 space-y-16">
      <!-- NAŠA PONUDA ARANŽMANA (SA FOTOGRAFIJOM I PDF PROGRAMOM) -->
      <section id="naša-ponuda" class="space-y-6">
        <div>
          <h2 class="text-2xl font-bold text-white">Naša ponuda aranžmana</h2>
          <p class="text-xs text-slate-400 mt-1">Prikazano {{ filteredOffers.length }} od {{ siteData.offers.length }} dostupnih aranžmana</p>
        </div>

        <div v-if="!filteredOffers.length" class="bg-slate-900 border border-dashed border-slate-800 rounded-2xl p-10 text-center text-sm text-slate-400">
          Trenutno nema aranžmana koji odgovaraju zadatim filterima pretrage.
        </div>

        <div v-else class="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div
            v-for="offer in filteredOffers"
            :key="offer.id"
            class="bg-slate-900 border border-slate-800 rounded-2xl overflow-hidden flex flex-col justify-between hover:border-slate-700 transition shadow-lg"
          >
            <div>
              <img
                v-if="offer.data.cover_image_url"
                :src="offer.data.cover_image_url"
                :alt="offer.data.destinacija"
                class="w-full h-44 object-cover border-b border-slate-800"
              />
              <div class="p-6 space-y-3">
                <div class="flex items-center justify-between">
                  <span :class="themeClasses.badge" class="text-xs font-medium px-2.5 py-0.5 rounded-md border">
                    {{ offer.data.tip_sezone || 'Aranžman' }}
                  </span>
                  <span class="text-xs text-slate-400">Polazak: {{ offer.data.datum_polaska || 'Po dogovoru' }}</span>
                </div>
                <h3 class="text-xl font-bold text-white">{{ offer.data.destinacija || 'Turistički paket' }}</h3>
                <p class="text-xs text-slate-400">
                  Uključen ugovor o putovanju, izdavanje putničkog vaučera i mogućnost plaćanja na rate.
                </p>
                <a
                  v-if="offer.data.attachment_url"
                  :href="offer.data.attachment_url"
                  target="_blank"
                  :class="themeClasses.accent"
                  class="inline-block text-xs font-semibold underline pt-1"
                >
                  Preuzmi program putovanja (PDF) &nearr;
                </a>
              </div>
            </div>

            <div class="px-6 pb-6 pt-4 border-t border-slate-800/80 flex items-center justify-between">
              <div>
                <div class="text-[11px] text-slate-400">Cena aranžmana</div>
                <div class="text-2xl font-extrabold text-white">{{ offer.data.cena_aranzmana || 0 }} <span class="text-xs font-normal text-slate-400">EUR</span></div>
              </div>
              <button
                @click="openBookingModal(offer)"
                :class="themeClasses.btn"
                class="text-white text-xs font-semibold px-4 py-2.5 rounded-xl cursor-pointer transition"
              >
                Rezerviši &rarr;
              </button>
            </div>
          </div>
        </div>
      </section>

      <!-- FIRST I LAST MINUTE SEKCIJA -->
      <section v-if="siteData.website.show_first_last_minute" id="first-i-last-minute" class="bg-slate-900/90 border border-slate-800 rounded-2xl p-7 flex flex-col md:flex-row items-center justify-between gap-6">
        <div class="space-y-2">
          <span class="text-xs font-bold uppercase tracking-wider text-amber-400">Specijalne pogodnosti</span>
          <h2 class="text-xl font-bold text-white">First & Last Minute ponude</h2>
          <p class="text-xs text-slate-300 max-w-2xl leading-relaxed">
            Iskoristite popuste za rane uplate (First Minute) uz minimalni avans od 30% ili last-minute termine sa polaskom u narednih 15 dana.
          </p>
        </div>
        <button
          @click="openBookingModal(filteredOffers[0] || null)"
          class="bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs px-5 py-3 rounded-xl shrink-0 cursor-pointer transition"
        >
          Zatraži First/Last Minute ponudu
        </button>
      </section>

      <!-- O NAMA -->
      <section id="o-nama" class="bg-slate-900 border border-slate-800 rounded-2xl p-7 space-y-3">
        <h2 class="text-xl font-bold text-white">{{ siteData.website.about_title }}</h2>
        <p class="text-sm text-slate-300 leading-relaxed">{{ siteData.website.about_text }}</p>
      </section>

      <!-- FAQ SEKCIJA -->
      <section v-if="siteData.website.show_faq && siteData.website.faq_items?.length" id="faq" class="space-y-4">
        <h2 class="text-xl font-bold text-white">Često postavljana pitanja (FAQ)</h2>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div
            v-for="(item, idx) in siteData.website.faq_items"
            :key="idx"
            class="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-2"
          >
            <h3 :class="themeClasses.accent" class="text-sm font-bold">{{ item.question }}</h3>
            <p class="text-xs text-slate-300 leading-relaxed">{{ item.answer }}</p>
          </div>
        </div>
      </section>

      <!-- KONTAKT -->
      <section id="kontakt" class="bg-slate-900 border border-slate-800 rounded-2xl p-7 flex flex-wrap items-center justify-between gap-6">
        <div class="space-y-1">
          <h2 class="text-xl font-bold text-white">Kontakt i rezervacije</h2>
          <p class="text-xs text-slate-400">Adresa: {{ siteData.website.contact_address }} | Telefon: {{ siteData.website.contact_phone }} | Email: {{ siteData.website.contact_email }}</p>
        </div>
        <button
          @click="openBookingModal(null)"
          :class="themeClasses.btn"
          class="text-white text-xs font-semibold px-5 py-2.5 rounded-xl cursor-pointer"
        >
          Pošalji online rezervaciju
        </button>
      </section>
    </main>

    <!-- DONJA NAVIGACIJA (FOOTER) -->
    <footer v-if="siteData.website.show_footer" class="border-t border-slate-800 bg-slate-900/70 py-8 px-6 text-xs text-slate-400">
      <div class="max-w-6xl mx-auto flex flex-wrap items-center justify-between gap-4">
        <div>
          <strong class="text-white">{{ siteData.company_name }}</strong>
          <span v-if="siteData.pib"> &bull; PIB: {{ siteData.pib }}</span>
          <div class="mt-1">{{ siteData.website.contact_address }} &bull; {{ siteData.website.contact_phone }}</div>
        </div>
        <div class="flex flex-wrap gap-4">
          <a
            v-for="link in siteData.website.navbar_links"
            :key="link"
            :href="'#' + link.toLowerCase().replace(/\s+/g, '-')"
            class="hover:text-white"
          >
            {{ link }}
          </a>
        </div>
      </div>
    </footer>

    <!-- MODAL ZA REZERVACIJU -->
    <div v-if="selectedOffer" class="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
      <div class="bg-slate-900 border border-slate-700 rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-2xl">
        <div class="flex items-center justify-between border-b border-slate-800 pb-3">
          <h3 class="text-base font-bold text-white">Online rezervacija i podaci putnika</h3>
          <button @click="selectedOffer = null" class="text-slate-400 hover:text-white text-lg cursor-pointer">&times;</button>
        </div>

        <div v-if="bookingSuccess" class="bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 text-xs p-4 rounded-xl space-y-2">
          <div class="font-bold">{{ bookingSuccess }}</div>
          <p>Agent agencije {{ siteData.company_name }} će vas uskoro kontaktirati sa putničkim vaučerom.</p>
          <button @click="selectedOffer = null" class="mt-2 bg-emerald-600 text-white px-4 py-1.5 rounded-lg text-xs cursor-pointer">Zatvori</button>
        </div>

        <form v-else @submit.prevent="submitBooking" class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          <div class="md:col-span-2">
            <label class="block text-slate-300 mb-1">Ime i prezime nosioca ugovora *</label>
            <input v-model="bookingForm.ime_prezime" type="text" required class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
          </div>
          <div>
            <label class="block text-slate-300 mb-1">Broj pasoša *</label>
            <input v-model="bookingForm.broj_pasosa" type="text" required class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
          </div>
          <div>
            <label class="block text-slate-300 mb-1">Telefon / Kontakt *</label>
            <input v-model="bookingForm.telefon" type="text" required class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
          </div>
          <div class="md:col-span-2">
            <label class="block text-slate-300 mb-1">Izabrani aranžman / Destinacija *</label>
            <input v-model="bookingForm.aranzman" type="text" required class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
          </div>
          <div>
            <label class="block text-slate-300 mb-1">Datum polaska *</label>
            <input v-model="bookingForm.datum_polaska" type="date" required class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
          </div>
          <div>
            <label class="block text-slate-300 mb-1">Ukupna cena (EUR)</label>
            <input v-model.number="bookingForm.ukupna_cena" type="number" step="any" required class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
          </div>
          <div>
            <label class="block text-slate-300 mb-1">Željeni avans (EUR)</label>
            <input v-model.number="bookingForm.uplaceni_avans" type="number" step="any" class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
          </div>
          <div>
            <label class="block text-slate-300 mb-1">Planirani rok za ostatak duga</label>
            <input v-model="bookingForm.rok_uplate" type="date" required class="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-white" />
          </div>
          <div class="md:col-span-2 flex justify-end gap-2 pt-2">
            <button type="button" @click="selectedOffer = null" class="border border-slate-700 text-slate-300 px-4 py-2 rounded-lg cursor-pointer">Otkaži</button>
            <button type="submit" :disabled="isSubmittingBooking" :class="themeClasses.btn" class="text-white font-semibold px-5 py-2 rounded-lg cursor-pointer">
              {{ isSubmittingBooking ? 'Slanje...' : 'Potvrdi rezervaciju' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>
