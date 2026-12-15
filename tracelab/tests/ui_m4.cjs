// Run via run_m4.py on a disposable local server.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const path = require('node:path')
const fs = require('node:fs')
const site = process.env.ZHIXU_URL
const base = process.env.TRACELAB_SERVER_URL + '/api/v1'
const audio = path.join(__dirname, 'fixtures', 'sample_lecture.wav')
const errors = []
const fixesOnly = process.argv.includes('--fixes-only')
const captures = process.env.M4_SCREENSHOTS || process.env.TRACELAB_SCREENSHOTS

async function api(route, body, method = 'POST') {
  const res = await fetch(base + route, body ? {
    method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
  } : {})
  assert.ok(res.ok, route + ' ' + res.status)
  return (await res.json()).data
}

async function pick(page, title) {
  await page.locator('.project-select').click()
  await page.locator('.el-select-dropdown__item:visible').filter({hasText:title}).first().click()
  await page.locator('.project-select').filter({ hasText: title }).waitFor()
}

async function main() {
  const b = await api('/projects', { title:'M4 · 独立项目 B', course_name:'实验' })
  const a = await api('/projects', { title:'M4 · 矩阵运算 A', course_name:'数据科学' })
  const browser = await chromium.launch({ headless: true })
  fs.mkdirSync(captures, {recursive:true})
  const all = []
  const shots = async () => {
    for (const [i,page] of all.entries()) {
      await page.screenshot({path:path.join(captures, 'm4-'+i+'.png'), fullPage:true}).catch(()=>{})
    }
  }
  const open = async (width,device) => {
    const context = await browser.newContext({ viewport: {width, height: 900}, locale:'zh-CN' })
    const p = await context.newPage()
    all.push(p)
    p.setDefaultTimeout(16000)
    // Retain a handle to the real socket so we can drop it without an 'online' event.
    await p.addInitScript(blockStorage => {
      if (blockStorage) Object.defineProperty(window, 'sessionStorage', {
        get() { throw new DOMException('Storage disabled', 'SecurityError') }
      })
      const NativeSocket = window.WebSocket
      window.WebSocket = class extends NativeSocket {
        constructor(...args) {
          if (window.denyRoom && String(args[0]).includes('/ws/')) {
            const url = new URL(args[0])
            url.searchParams.set('device', 'invalid')
            args[0] = url
          }
          super(...args)
          if (this.url.includes('/ws/')) window.testRoomSocket = this
        }
      }
    }, fixesOnly)
    p.on('pageerror', e => errors.push(e.message))
    await p.goto(site+'/#/login')
    await p.fill('#login-user','同步演示')
    await p.fill('#login-pwd','demo')
    await p.click('button[type=submit]')
    await p.waitForURL('**/#/dashboard')
    await p.goto(site+'/#/capture')
    await p.locator('.sync-panel.live').waitFor()
    assert.equal(await p.locator('[data-device][aria-pressed=true]').getAttribute('data-device'),device)
    await p.waitForFunction(()=>Boolean(navigator.serviceWorker.controller))
    return p
  }

  try {
    if (fixesOnly) {
      const pc = await open(1366, 'pc')
      const panel = pc.locator('.sync-panel')
      const live = pc.locator('.sync-panel.live')
      const selected = title => pc.locator('.project-select').filter({hasText:title})
      await selected(a.title).waitFor()
      await pc.evaluate(() => {
        for (const data of ['{', 'null', '{"event":"ROOM_STATE","payload":null}',
          '{"event":"ROOM_STATE","payload":{"devices":{"pc":"bad"}}}', '{"event":"HANDOFF_FOCUS"}']) {
          window.testRoomSocket.dispatchEvent(new MessageEvent('message', {data}))
        }
      })
      await panel.getByText('同项目 1 个连接').waitFor()
      await pc.locator('[data-device=tablet]').click()
      await live.waitFor()
      assert.deepEqual(errors, [])
      console.log('PASS unavailable session storage, malformed frames and device switch')

      await pc.evaluate(() => window.testRoomSocket.send('x'.repeat(4097)))
      await panel.getByText('连接被拒绝', {exact:true}).waitFor()
      await panel.getByText('重新连接', {exact:true}).click()
      await live.waitFor()
      await pc.evaluate(() => { window.denyRoom = true; window.testRoomSocket.close(4000) })
      await panel.getByText('连接异常', {exact:true}).waitFor()
      await selected(a.title).waitFor()
      const snapshot = pc.waitForResponse(r => r.url().includes('/projects/'+a.id+'/assets?') && r.ok())
      await pc.evaluate(() => { window.denyRoom = false })
      await live.waitFor()
      await snapshot
      console.log('PASS policy close, manual retry, repeated handshake failures and automatic recovery')

      // Drop only the room socket, and delete A after the first existence check still saw A.
      const checked = pc.waitForResponse(r => r.url() === base+'/projects/'+a.id && r.ok())
      await pc.evaluate(() => window.testRoomSocket.close(4000))
      await checked
      await api('/projects/'+a.id, {}, 'DELETE')
      await selected(b.title).waitFor()
      await live.waitFor()
      assert.ok(await pc.evaluate(() => navigator.onLine))
      assert.deepEqual(errors, [])
      console.log('PASS project deleted between socket attempts while online, restored another live project')
      return
    }
    const [phone,tablet,pc,other] = await Promise.all([open(390,'phone'),open(900,'tablet'),open(1366,'pc'),open(1180,'pc')])
    await pick(other,b.title)
    await other.locator('.sync-panel.live').waitFor()
    await pc.getByText('同项目 3 个连接').waitFor()
    console.log('PASS three device roles, independent project')
    const frames=[]
    pc.on('websocket',ws=>ws.on('framesent',({payload})=>frames.push(payload)))
    await pc.locator('[data-device=tablet]').click()
    await pc.locator('.sync-panel.live').waitFor()
    await pc.locator('[data-device=pc]').click()
    await pc.locator('.sync-panel.live').waitFor()
    const trace = await api('/traces/capture', {project_id:a.id,error_type:'ValueError',error_message:'M4 matrix mismatch',code_snippet:'X @ W',tensor_summary:{}})
    const traceSelector='#focus-'+trace.trace_id
    for(const p of [phone,tablet,pc]) await p.locator(traceSelector).waitFor()
    await tablet.locator(traceSelector+' [data-send=pc]').click()
    await pc.locator(traceSelector+'.handoff-focus').waitFor()
    assert.equal(await phone.locator('.handoff-focus').count(),0)
    assert.equal(await other.locator('.trace-item').count(),0)
    await api('/traces/'+trace.trace_id+'/resolve',{},'PATCH')
    await phone.locator(traceSelector).getByText('已修复').waitFor()
    await api('/experiments/log',{project_id:a.id,run_name:'M4',hyperparams:{lr:0.001},metrics:{acc:0.8}})
    await tablet.locator('.pb-stat').last().locator('b').filter({hasText:'1'}).waitFor()
    console.log('PASS device switch, trace handoff, resolve and experiment count')
    const audioInput = phone.locator('input[accept="audio/*"]')
    await phone.context().setOffline(true)
    await phone.locator('.sync-title strong').getByText('离线').waitFor()
    await audioInput.setInputFiles(audio)
    await phone.getByRole('button',{name:'上传录音'}).click()
    await phone.locator('.transfer').waitFor()
    await phone.reload({waitUntil:'domcontentloaded'})
    await phone.locator('.sync-title strong').getByText('离线').waitFor()
    await phone.locator('.transfer').getByText(/矩阵运算 A/).waitFor()
    await phone.locator('.project-select').filter({hasText:a.title}).waitFor()
    const missed = await api('/traces/capture',{project_id:a.id,error_type:'TypeError',error_message:'missed',code_snippet:'a+b',tensor_summary:{}})
    await pick(phone,b.title)
    await phone.context().setOffline(false)
    await phone.locator('.sync-panel.live').waitFor()
    await phone.locator('.transfer').waitFor({state:'detached'})
    await pc.locator('.audio-item').waitFor()
    assert.equal((await api('/projects/'+b.id+'/assets')).total,0)
    assert.equal((await api('/projects/'+a.id+'/assets')).total,1)
    assert.equal(await phone.locator('.audio-item').count(),0)
    await pick(phone,a.title)
    await phone.locator('#focus-'+missed.trace_id).waitFor()
    await phone.locator('.audio-item [data-send=tablet]').click()
    await tablet.locator('.audio-item.handoff-focus').waitFor()
    assert.equal(await other.locator('.audio-item').count(),0)
    console.log('PASS full offline reload, original project queue, reconnect snapshot, asset handoff')
    await tablet.context().setOffline(true)
    await tablet.locator('.sync-title strong').getByText('离线').waitFor()
    const more = await api('/traces/capture',{project_id:a.id,error_type:'IndexError',error_message:'offline',code_snippet:'data[0]',tensor_summary:{}})
    await tablet.context().setOffline(false)
    await tablet.locator('#focus-'+more.trace_id).waitFor()
    console.log('PASS same-room missed event recovery')
    await tablet.evaluate(() => window.testRoomSocket.close(4000, 'test interrupt'))
    await tablet.locator('.sync-title strong').getByText('重连中').waitFor()
    const during = await api('/traces/capture',{project_id:a.id,error_type:'ValueError',error_message:'during reconnect',code_snippet:'a @ b',tensor_summary:{}})
    await tablet.locator('.sync-panel.live').waitFor()
    await tablet.locator('#focus-'+during.trace_id).waitFor()
    await pc.getByText('同项目 3 个连接').waitFor()
    console.log('PASS automatic reconnect after socket loss without online event')
    // Let the server commit, then drop the first HTTP reply.
    const uploadUrl = '**/api/v1/assets/upload'
    let committedId
    await phone.route(uploadUrl,async route=>{
      const res = await route.fetch()
      assert.equal(res.status(),200)
      committedId = (await res.json()).data.asset_id
      await route.abort()
    },{times:1})
    await audioInput.setInputFiles(audio)
    const acknowledged = phone.waitForResponse(r => r.url()===base+'/assets/upload'
      && r.request().method()==='POST' && r.status()===200 && !!committedId)
    await phone.getByRole('button',{name:'上传录音'}).click()
    // 自动补传可能已移除按钮。检查和点击在同一浏览器任务内完成，两条路径都验证真实回执。
    await Promise.race([phone.locator('.transfer .error-line').waitFor(), acknowledged])
    await phone.locator('.transfer').getByText('重试上传').evaluateAll(buttons => buttons[0]?.click())
    const retry = await (await acknowledged).json()
    assert.ok(committedId)
    assert.equal(retry.data.asset_id,committedId)
    await phone.locator('.transfer').waitFor({state:'detached'})
    await tablet.locator('.audio-item').nth(1).waitFor()
    assert.equal((await api('/projects/'+a.id+'/assets')).total,2)
    console.log('PASS server committed but client lost acknowledgement, one retry without duplicate')
    for (const p of all) {
      const overflow = await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth)
      assert.ok(overflow<=2,'horizontal overflow: '+overflow)
    }
    await phone.getByRole('button',{name:'再录一段'}).click()
    await audioInput.setInputFiles({ name:'empty.wav', mimeType:'audio/wav', buffer:Buffer.alloc(0) })
    await phone.getByRole('button',{name:'上传录音'}).click()
    await phone.locator('.transfer .error-line').filter({hasText:'已暂停自动重试'}).waitFor()
    phone.once('dialog',dlg=>dlg.accept())
    await phone.locator('.transfer').getByText('移除').click()
    await phone.locator('.transfer').waitFor({state:'detached'})
    await phone.getByRole('button',{name:'选择录音文件'}).waitFor()
    console.log('PASS permanent upload error and discard')
    for (const p of all) await p.evaluate(()=>window.scrollTo({top:0,behavior:'instant'}))
    await shots()
    for(let n=0;n<48 && !frames.some(f=>String(f).includes('PING'));n++) await pc.waitForTimeout(500)
    assert.ok(frames.some(f=>String(f).includes('PING')), 'missing heartbeat')
    assert.deepEqual(errors,[])
    console.log('PASS responsive layout, 20 s heartbeat, no uncaught page errors')
  } catch(e) {
    await shots()
    for(const p of all) console.log((await p.locator('body').innerText().catch(()=>'' )).slice(-260))
    console.error(errors)
    throw e
  } finally {
    // Let the page close each WebSocket before Chromium shuts down its network process.
    await Promise.allSettled(all.map(async p => {
      await p.goto('about:blank', { timeout: 4000 })
      await p.context().close()
    }))
    await browser.close()
  }
}
main().catch(err=>{ console.error(err); process.exitCode=1 })
