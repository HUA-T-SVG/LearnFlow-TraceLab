/**
 * M3 端到端自检：登录知序 → 新建项目 → 上传板书（客户端压缩）→ 上传录音 →
 * 刷新后仍在 → 用同一 project_id 跑 SDK 真实报错 → 页面出现异常记录。
 *
 * 运行（需要后端 8000 与前端 5173 已启动）：
 *   在 tracelab/tests 目录执行 npm ci、npx playwright install chromium、npm test。
 */

const { chromium } = require('playwright')
const { spawnSync } = require('node:child_process')
const fs = require('node:fs')
const path = require('node:path')

const APP = process.env.ZHIXU_URL || 'http://127.0.0.1:5173'
const API = process.env.TRACELAB_SERVER_URL || 'http://127.0.0.1:8000'
const AUDIO = path.join(__dirname, 'fixtures', 'sample_lecture.wav')
const PYTHON = process.env.TRACELAB_PYTHON || path.join(__dirname, '..', 'backend', '.venv',
  process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
const DEMO = path.join(__dirname, '..', 'sdk', 'demo_bug.py')
const SHOTS = process.env.TRACELAB_SCREENSHOTS || path.join(__dirname, '..', 'ai_logs', 'screenshots')

const failures = []
const consoleErrors = []
const pageErrors = []

function parseKb(text) {
  const match = /([\d.]+)\s*(KB|MB)/i.exec(text || '')
  if (!match) return 0
  const value = Number(match[1])
  return match[2].toUpperCase() === 'MB' ? value * 1024 : value
}

function check(name, ok, extra = '') {
  if (ok) {
    console.log(`[PASS] ${name}`)
  } else {
    failures.push(name)
    console.log(`[FAIL] ${name} ${extra}`)
  }
}

async function main() {
  fs.mkdirSync(SHOTS, { recursive: true })
  for (const file of [process.env.TEST_IMAGE, AUDIO].filter(Boolean)) {
    if (!fs.existsSync(file)) throw new Error(`测试文件不存在: ${file}`)
  }

  const browser = await chromium.launch({ headless: true })
  const context = await browser.newContext({ viewport: { width: 1920, height: 1200 }, locale: 'zh-CN' })
  const page = await context.newPage()
  page.setDefaultTimeout(20000)

  page.on('console', message => {
    if (message.type() === 'error') consoleErrors.push(message.text())
  })
  page.on('pageerror', error => pageErrors.push(error.message))

  try {
    await page.goto(`${APP}/#/login`, { waitUntil: 'networkidle' })
    // 用未输入账号的演示登录页生成一张大图，无需携带个人素材或设计稿。
    const image = process.env.TEST_IMAGE || {
      name: 'sample-board.png', mimeType: 'image/png', buffer: await page.screenshot()
    }
    await page.setViewportSize({ width: 1600, height: 1000 })
    await page.fill('#login-user', '林知序')
    await page.fill('#login-pwd', 'learnflow')
    await page.click('button[type="submit"]')
    await page.waitForFunction(() => location.hash.includes('/dashboard'), null, { timeout: 20000 })
    check('登录知序成功', true)

    await page.goto(`${APP}/#/capture`, { waitUntil: 'networkidle' })
    await page.locator('h1', { hasText: '实验采集' }).waitFor()
    await page.locator('.project-select').waitFor()
    await page.waitForTimeout(600)
    check('实验采集页可从路由打开', true)
    check('后端在线（无离线提示）', (await page.locator('.offline-bar').count()) === 0)

    const title = `UI 联调 · 线性回归 ${Date.now().toString().slice(-5)}`
    const previousId = (await page.locator('.proj-meta .mono').allTextContents())[0]?.trim() || ''
    await page.click('button:has-text("新建项目")')
    await page.locator('.el-dialog').waitFor({ state: 'visible' })
    await page.locator('.el-dialog input').nth(0).fill(title)
    await page.locator('.el-dialog input').nth(1).fill('机器学习')
    await page.locator('.el-dialog textarea').fill('验证板书、录音与 SDK 报错落在同一项目')
    await page.click('.el-dialog button:has-text("创建并选中")')
    // 旧项目的 proj_ 文本也符合正则，必须等到 id 真的换掉再读
    await page.waitForFunction(
      previous => {
        const text = (document.querySelector('.proj-meta .mono')?.textContent || '').trim()
        return /^proj_[0-9a-f]+$/.test(text) && text !== previous
      },
      previousId
    )
    const projectId = (await page.locator('.proj-meta .mono').first().innerText()).trim()
    const selectText = (await page.locator('.project-select').innerText()).trim()
    check('新建项目并自动选中', /^proj_[0-9a-f]+$/.test(projectId) && selectText.includes(title), `${projectId} / ${selectText}`)

    await page.locator('input[type="file"][accept="image/*"]').setInputFiles(image)
    await page.locator('.meta-row .chip.mint').waitFor()
    const chips = await page.locator('.meta-row .chip').allInnerTexts()
    const originalKb = parseKb(chips.find(text => text.includes('原图')))
    const compressedKb = parseKb(chips.find(text => text.includes('压缩后')))
    check('大图上传前完成压缩', compressedKb > 0 && compressedKb < originalKb, `${originalKb}KB -> ${compressedKb}KB`)

    await page.locator('.capture-card').first().locator('button:has-text("取消")').click()
    await page.locator('.meta-row').waitFor({ state: 'detached' })
    check('取消选择后不留下待上传状态', (await page.locator('.capture-card').first().locator('button:has-text("拍照 / 选图")').count()) === 1)

    await page.locator('input[type="file"][accept="image/*"]').setInputFiles(image)
    await page.locator('.meta-row .chip.mint').waitFor()

    await page.route('**/api/v1/assets/upload', route => route.abort())
    await page.click('button:has-text("上传板书")')
    await page.locator('.error-line').waitFor()
    check('请求失败时显示错误与重试入口', (await page.locator('button:has-text("重试上传")').count()) === 1)
    await page.unroute('**/api/v1/assets/upload')

    await page.click('button:has-text("重试上传")')
    await page.locator('.ok-line', { hasText: '已上传，可在下方素材库查看' }).waitFor()
    check('失败后重试上传成功', true)

    await page.locator('input[type="file"][accept="audio/*"]').setInputFiles(AUDIO)
    await page.locator('audio[src^="blob:"]').waitFor()
    await page.click('button:has-text("上传录音")')
    await page.locator('.ok-line', { hasText: '已上传，可在下方素材库播放' }).waitFor()
    check('录音上传成功并提示', true)

    await page.waitForFunction(() => (document.querySelector('.library .chip.mint')?.textContent || '').includes('2'))
    await page.locator('.photo-item img').first().waitFor()
    const imageLoaded = await page.locator('.photo-item img').first().evaluate(img => img.complete && img.naturalWidth > 0)
    check('素材库显示板书缩略图', imageLoaded)
    const audioSrc = await page.locator('.audio-item audio').first().getAttribute('src')
    check('素材库显示可播放录音', !!audioSrc && audioSrc.includes('/static/'), audioSrc || '')

    await page.screenshot({ path: path.join(SHOTS, 'm3_capture_after_upload.png'), fullPage: true })

    await page.reload({ waitUntil: 'networkidle' })
    await page.locator('.library .chip.mint', { hasText: '2' }).waitFor()
    check('刷新页面后素材仍可见', true)

    const sdk = spawnSync(
      PYTHON,
      [DEMO, '--project-id', projectId, '--server', API, '--case', 'shape'],
      { encoding: 'utf-8', timeout: 30000 }
    )
    check('SDK 真实报错脚本按预期失败退出', sdk.status === 1, `status=${sdk.status}`)
    check('SDK 终端仍打印原始异常', (sdk.stderr || '').includes('ValueError'))

    await page.reload({ waitUntil: 'networkidle' })
    await page.locator('.trace-item').first().waitFor()
    const traceText = await page.locator('.trace-item').first().innerText()
    check('同一项目出现 SDK 上报的异常', traceText.includes('ValueError') && traceText.includes('matmul'), traceText.slice(0, 200))
    check('异常记录带变量形状', traceText.includes('ndarray(shape=[64, 128]'), traceText.slice(0, 300))
    await page.screenshot({ path: path.join(SHOTS, 'm3_capture_with_trace.png'), fullPage: true })

    await page.setViewportSize({ width: 390, height: 844 })
    await page.reload({ waitUntil: 'networkidle' })
    await page.locator('h1', { hasText: '实验采集' }).waitFor()
    await page.waitForTimeout(800)
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
    check('手机宽度下没有横向溢出', overflow <= 2, `overflow=${overflow}`)
    await page.screenshot({ path: path.join(SHOTS, 'm3_capture_mobile.png'), fullPage: true })

    check('页面没有未捕获的 JS 异常', pageErrors.length === 0, pageErrors.join(' | '))
    // 故意 abort 的那次上传会留下一条网络错误，过滤掉这条预期噪声
    const realConsoleErrors = consoleErrors.filter(
      text => !text.includes('favicon') && !text.includes('DevTools') && !text.includes('net::ERR_FAILED')
    )
    check('控制台没有错误输出', realConsoleErrors.length === 0, realConsoleErrors.join(' | '))

    console.log(`\nPROJECT_ID=${projectId}`)
    console.log(`截图: ${path.join(SHOTS, 'm3_capture_after_upload.png')}`)
    console.log(`截图: ${path.join(SHOTS, 'm3_capture_with_trace.png')}`)
    console.log(`结果: ${failures.length === 0 ? '全部通过' : failures.length + ' 项失败'}`)
    if (failures.length) {
      console.log(`失败项: ${failures.join(', ')}`)
      process.exitCode = 1
    }
  } catch (error) {
    await page.screenshot({ path: path.join(SHOTS, 'm3_failure.png'), fullPage: true }).catch(() => {})
    console.error(`[ERROR] ${error.message}`)
    if (consoleErrors.length) console.error(`控制台: ${consoleErrors.join(' | ')}`)
    if (pageErrors.length) console.error(`页面异常: ${pageErrors.join(' | ')}`)
    process.exitCode = 1
  } finally {
    await browser.close()
  }
}

main()
