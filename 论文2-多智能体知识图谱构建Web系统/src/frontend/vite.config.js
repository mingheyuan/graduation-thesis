import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'

// 开发时把 /api 代理到后端；后端地址用环境变量 VITE_API_TARGET 指定
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const target = env.VITE_API_TARGET || 'http://127.0.0.1:8000'
  return {
    plugins: [vue()],
    server: { port: 5173, proxy: { '/api': { target, changeOrigin: true } } },
    build: { chunkSizeWarningLimit: 2500 },
  }
})
