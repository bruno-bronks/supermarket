/// <reference types="vitest/config" />
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Fonte única: os JSON de exemplo e contratos são importados no build.
// O servidor de desenvolvimento só pode ler web/ e estes quatro arquivos,
// nunca a pasta inteira do projeto (docs/twin/04-integracao.md).
// Caminhos relativos à raiz do Vite (web/).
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
        '../contracts/event.json',
        '../contracts/twin/frame.schema.json',
      ],
    },
    // S1 é somente leitura: nenhum proxy para /v1. O proxy entra em S2.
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
    include: ['src/**/*.test.{ts,tsx}'],
  },
});
