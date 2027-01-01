import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwind from '@tailwindcss/vite'
import { fileURLToPath } from 'node:url'
import { repairStudy } from './repairStudy'

export default defineConfig({
  plugins: [react(),tailwind()],
  define: { __DRAIN_REPAIRS__:JSON.stringify(repairStudy()) },
  resolve: { alias: { '@':fileURLToPath(new URL('./src',import.meta.url)) } },
  build: {
    target:'es2022', assetsDir:'static', chunkSizeWarningLimit:830,
    rollupOptions:{output:{manualChunks(id){
      if(id.includes('/three/')) return 'three'
      if(id.includes('/liquid-glass/')||id.includes('/@ui-sdk/')) return 'glass'
      if(id.includes('/react-dom/')||id.includes('/react/')||id.includes('/scheduler/')) return 'react'
    }}}
  },
  server:{port:5189,strictPort:true,proxy:{'/api':'http://127.0.0.1:8740','/events':{target:'ws://127.0.0.1:8740',ws:true}}}
})
