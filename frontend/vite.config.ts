/// <reference types="vitest/config" />
import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, './src'),
    },
  },
  server: {
    port: 5173,
    host: true,
  },
  build: {
    // Vite 8 bundles with Rolldown: `codeSplitting.groups` replaces Rollup's `manualChunks`.
    // Stable vendor chunks cache across deploys; app code changes don't bust them.
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            {
              name: 'vendor-react',
              test: /[\\/]node_modules[\\/](react|react-dom|scheduler|react-router|react-router-dom|cookie|set-cookie-parser)[\\/]/,
              priority: 30,
            },
            {
              name: 'vendor-data',
              test: /[\\/]node_modules[\\/](@tanstack[\\/]|axios[\\/])/,
              priority: 20,
            },
            {
              // The few radix primitives the entry needs statically (Slot via Button, …)
              // get their own tiny chunk so the full radix chunk stays lazy.
              name: 'vendor-radix-core',
              test: /[\\/]node_modules[\\/](radix-ui|@radix-ui)[\\/]/,
              tags: ['$initial'],
              priority: 15,
            },
            {
              name: 'vendor-radix',
              test: /[\\/]node_modules[\\/](radix-ui|@radix-ui)[\\/]/,
              priority: 10,
            },
          ],
        },
      },
    },
  },
  preview: {
    port: 4173,
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/__tests__/setup.ts'],
    css: false,
  },
})
