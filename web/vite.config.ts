/// <reference types="vitest/config" />
import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

// Fonte única: os JSON de exemplo e contratos são importados no build.
// O servidor de desenvolvimento só pode ler web/ e estes cinco arquivos,
// nunca a pasta inteira do projeto (docs/twin/04-integracao.md).
// Caminhos relativos à raiz do Vite (web/).
const portaApi = Number(loadEnv('', '.', 'RETAIL_API_PORT').RETAIL_API_PORT) || 8000;

export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: false,
    fs: {
      strict: true,
      allow: [
        '.',
        '../examples/loja.json',
        '../examples/replay.json',
        '../examples/visita.json',
        '../contracts/event.json',
        '../contracts/twin/frame.schema.json',
      ],
    },
    // S2: só o modo conectado chama /v1. O destino é sempre loopback; apenas a porta
    // muda, com RETAIL_API_PORT. `vite preview` herda este proxy.
    proxy: { '/v1': `http://127.0.0.1:${portaApi}` },
  },
  build: { chunkSizeWarningLimit: 900 },
  test: {
    environment: 'jsdom',
    // No Windows, com a máquina carregada (navegador headless em paralelo), forks e
    // threads falharam com "Timeout waiting for worker to respond". Menos workers
    // simultâneos evitam a disputa na inicialização do jsdom (prazo fixo de 60 s).
    pool: 'threads',
    maxWorkers: 1,
    teardownTimeout: 30000,
    testTimeout: 30000,
    setupFiles: ['src/test-setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
  },
});
