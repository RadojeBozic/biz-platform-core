import { createRouter, createWebHistory } from 'vue-router'
import LandingView from '../views/LandingView.vue'
import OnboardingView from '../views/OnboardingView.vue'
import LoginView from '../views/LoginView.vue'
import WorkspaceView from '../views/WorkspaceView.vue'
import PublicAgencyView from '../views/PublicAgencyView.vue'
import AdminDashboardView from '../views/AdminDashboardView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: LandingView },
    { path: '/register', component: OnboardingView },
    { path: '/login', component: LoginView },
    { path: '/app', component: WorkspaceView },
    { path: '/admin', component: AdminDashboardView },
    { path: '/p/:slug', component: PublicAgencyView },
  ]
})

export default router
