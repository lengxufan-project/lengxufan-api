import { fileURLToPath, URL } from 'node:url'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Mock 兜底数据与 frontend 同级，统一维护在根目录 data/mock/。
const dataRoot = fileURLToPath(new URL('../data', import.meta.url))
const mockRoot = fileURLToPath(new URL('../data/mock', import.meta.url))
const projectRoot = fileURLToPath(new URL('..', import.meta.url))

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
      '@data': dataRoot,
      '@mock': mockRoot,
    },
  },
  server: {
    // 允许读取 frontend 之外的 data/ 目录（dev server 的 fs 白名单）
    fs: {
      allow: [projectRoot],
    },
    // 开发环境唯一后端入口：前端所有 /api 请求都转发到 Flask
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
    },
  },
})
