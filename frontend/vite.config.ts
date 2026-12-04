import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

const isDemoExport = process.env.VITE_DEMO_MODE === '1'
const basePath = process.env.VITE_BASE_PATH || '/'

// Vite 开发与构建配置：代理 /api 请求至本地 FastAPI 后端；Demo 静态导出时按子路径打包
export default defineConfig({
  base: isDemoExport ? basePath : '/',
  plugins: [vue(), tailwindcss()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
  test: {
    environment: 'happy-dom',
    globals: true,
  },
})
