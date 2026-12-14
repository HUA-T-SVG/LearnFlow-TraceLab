import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'

export default defineConfig({
  plugins: [vue(), {
    name: 'capture-offline-shell',
    apply: 'build',
    enforce: 'post',
    generateBundle(_, bundle) {
      const files = ['index.html', 'favicon.svg', ...Object.keys(bundle).filter(file => file.startsWith('assets/'))]
      const worker = readFileSync(new URL('./offline-worker.js', import.meta.url), 'utf8')
      // 首页和图标没有内容哈希文件名，单独修改时也必须让离线壳更新。
      const entry = bundle['index.html']
      if (entry?.type !== 'asset') throw new Error('缺少离线入口 index.html')
      const version = createHash('sha256').update(worker).update(JSON.stringify(files))
        .update(entry.source).update(readFileSync(new URL('./public/favicon.svg', import.meta.url)))
        .digest('hex').slice(0, 16)
      this.emitFile({
        type: 'asset', fileName: 'capture-sw.js',
        source: `const VERSION = '${version}', FILES = ${JSON.stringify(files)};\n` + worker
      })
    }
  }],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    }
  },
  server: {
    host: '127.0.0.1',
    port: 5173
  },
  build: {
    chunkSizeWarningLimit: 2000
  }
})
