// nuxt.config.ts
export default defineNuxtConfig({
  devtools: { enabled: true },

  // usamos src/ como raíz de código
  srcDir: 'src',

  // quita el warning de Nitro
  nitro: { compatibilityDate: '2025-10-16' },

  // Nuxt tomará BACKEND_URL desde .env; esto es fallback
  runtimeConfig: {
    public: {
      BACKEND_URL: 'http://localhost:8000'
    }
  },

  app: {
    head: {
      title: 'RAG Chat – Demo',
      meta: [{ name: 'viewport', content: 'width=device-width, initial-scale=1' }]
    }
  }
})

