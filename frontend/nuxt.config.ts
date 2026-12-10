// https://nuxt.com/docs/api/configuration/nuxt-config
export default defineNuxtConfig({
  modules: ['@nuxt/content', '@nuxt/eslint', '@nuxt/image', '@nuxt/ui', '@nuxt/test-utils/module', '@nuxt/hints', '@pinia/nuxt'],
  devtools: { enabled: true },
  css: ['~/assets/css/main.css'],
  runtimeConfig: {
    // Sobrescrito por NUXT_PUBLIC_API_BASE (ex.: https://api.exemplo.com).
    public: { apiBase: '' }
  },
  compatibilityDate: '2025-07-15'
})
