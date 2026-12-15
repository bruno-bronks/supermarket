/// <reference types="vitest/config" />
import { defineConfig, loadEnv } from 'vite';

// Exige a API v0.2 em execução em loopback, com RETAIL_DB apontando para um banco descartável.
const porta = Number(loadEnv('', '.', 'RETAIL_API_PORT').RETAIL_API_PORT) || 8000;

export default defineConfig({
  define: { __API__: JSON.stringify(`http://127.0.0.1:${porta}`) },
  test: { environment: 'node', pool: 'threads', maxWorkers: 1, testTimeout: 30000, include: ['src/**/*.integration.ts'] },
});
