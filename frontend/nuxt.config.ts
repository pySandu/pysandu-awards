// https://nuxt.com/docs/api/configuration/nuxt-config
export default defineNuxtConfig({
  modules: ['@nuxt/content', '@nuxt/eslint', '@nuxt/image', '@nuxt/ui', '@nuxt/test-utils/module', '@nuxt/hints', '@pinia/nuxt'],
  devtools: { enabled: true },
  app: {
    head: { htmlAttrs: { lang: 'pt-BR' }, title: 'pySandu Awards' }
  },
  css: ['~/assets/css/main.css'],
  // A cerimônia é sempre no escuro.
  colorMode: { preference: 'dark', fallback: 'dark' },
  runtimeConfig: {
    // Sobrescrito por NUXT_PUBLIC_API_BASE (ex.: https://api.exemplo.com); em dev, a API local.
    public: { apiBase: process.env.NODE_ENV === 'production' ? '' : 'http://127.0.0.1:8000' }
  },
  routeRules: {
    // O token do amigo está na URL: não vazar por Referer nem renderizar no servidor.
    '/vote/**': { ssr: false, headers: { 'Referrer-Policy': 'no-referrer' } }
  },
  compatibilityDate: '2025-07-15'
})
