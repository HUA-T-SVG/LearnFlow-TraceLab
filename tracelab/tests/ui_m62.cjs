// run_m62.py provides a temporary project, loopback API and a mock provider.
const {chromium} = require('playwright')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const site = process.env.ZHIXU_URL
const api = process.env.TRACELAB_SERVER_URL + '/api/v1'
const shots = process.env.TRACELAB_SCREENSHOTS

async function measureFocus(page, width) {
  await page.locator('.surface.large img').evaluate(img => img.decode())
  // 在同一帧读取相对位置。仅等待图片和对话框就绪，不按断言结果重试。
  const handle = await page.waitForFunction(expectedWidth => {
    const box = document.querySelector('.large .ocr-box.focused')
    const img = box?.closest('.surface')?.querySelector('img')
    const overlay = box?.closest('.el-overlay')
    if (innerWidth !== expectedWidth || !overlay || !img?.complete || !img.naturalWidth) return false
    const moving = overlay.getAnimations({subtree:true}).some(animation =>
      (animation.pending || animation.playState === 'running') &&
      Number.isFinite(animation.effect?.getComputedTiming().endTime))
    if (moving) return false
    const b = box.getBoundingClientRect()
    const image = img.getBoundingClientRect()
    if (!image.width || !image.height) return false
    return {b:b.toJSON(), img:image.toJSON()}
  }, width, {polling:'raf'})
  try { return await handle.jsonValue() }
  finally { await handle.dispose() }
}

async function main() {
  const browser = await chromium.launch()
  const page = await browser.newPage({viewport:{width:1440,height:960},locale:'zh-CN'})
  const errors = []
  page.on('pageerror',e=>errors.push(e.message))
  page.setDefaultTimeout(12000)
  let sent = 0
  page.on('request',req=>{if(req.url().endsWith('/recognize') && req.method()==='POST') sent++})
  fs.mkdirSync(shots,{recursive:true})
  const shot = name => page.screenshot({path:path.join(shots,name+'.png'),animations:'disabled'})
  try {
    const project = await (await fetch(api+'/projects',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({title:'线性模型与矩阵运算',course_name:'机器学习'})})).json()
    const png = await page.evaluate(()=>{
      const canvas=document.createElement('canvas')
      canvas.width=900; canvas.height=500
      const c=canvas.getContext('2d')
      c.fillStyle='#123c36'; c.fillRect(0,0,900,500)
      c.font='bold 34px sans-serif'; c.fillStyle='#c2e4dc'; c.fillText('第 3 讲    线性模型',55,83)
      c.font='italic 56px Georgia'; c.fillStyle='#fffde5'; c.fillText('Y = X W + b',55,212)
      c.font='italic 41px Georgia'; c.fillStyle='#f8d182'; c.fillText('(n × d)  ·  (d × k)   →   (n × k)',55,360)
      return canvas.toDataURL().split(',')[1]
    })
    const form=new FormData()
    form.append('project_id',project.data.id); form.append('device_source','phone')
    form.append('asset_type','blackboard_photo')
    form.append('file',new Blob([Buffer.from(png,'base64')],{type:'image/png'}),'board.png')
    const upload=await (await fetch(api+'/assets/upload',{method:'POST',body:form})).json()
    assert.equal(upload.data.recognition.state,'idle')
    await page.goto(site+'/#/login')
    await page.fill('#login-user','实验演示')
    await page.fill('#login-pwd','demo')
    await page.click('button[type=submit]')
    await page.waitForURL('**/#/dashboard')
    await page.goto(site+'/#/workbench?project='+project.data.id)
    const start=page.getByRole('button',{name:'识别这张图片'})
    await start.click()
    await page.locator('.el-message-box').getByText('取消').click()
    assert.equal(sent,0)
    await start.click()
    await page.getByText('发送并识别').click()
    const row=page.locator('button.region.pending')
    await row.waitFor()
    assert.equal(sent,1)
    assert.equal(await page.locator('button.region').count(),3)
    assert.match(await page.locator('.reading > .transcription').innerText(),/XW/)
    await page.getByText('查看 OCR 原文').click()
    assert.match(await page.locator('details .transcription').innerText(),/X W/)
    await page.getByText('查看 OCR 原文').click()
    assert.equal(await page.locator('.photo .ocr-box').count(),1)
    await page.locator('.el-message').first().waitFor({state:'hidden'})
    await shot('01-review')
    await row.click()
    const box=page.locator('.large .ocr-box.focused')
    await box.waitFor()
    for (const width of [1440,390]){
      await page.setViewportSize({width,height:width===390?844:960})
      const {b,img}=await measureFocus(page,width)
      for(const [actual,expected] of [[b.x-img.x,.04*img.width],[b.y-img.y,.29*img.height],
        [b.width,.41*img.width],[b.height,.19*img.height]]) assert.ok(Math.abs(actual-expected)<2)
      assert.ok(b.x>=0 && b.x+b.width<=width)
      await shot('02-location-'+width)
    }
    await page.keyboard.press('Escape')
    await box.waitFor({state:'hidden'})
    await row.scrollIntoViewIfNeeded()
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    await shot('03-mobile')
    await page.reload()
    await row.waitFor()
    assert.equal(sent,1)
    const other = await (await fetch(api+'/projects',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({title:'独立项目',course_name:'机器学习'})})).json()
    form.set('project_id',other.data.id)
    const fresh = await (await fetch(api+'/assets/upload',{method:'POST',body:form})).json()
    assert.equal(fresh.data.recognition.state,'idle')
    await page.evaluate(id=>{location.hash='/workbench?project='+id},other.data.id)
    await start.waitFor()
    assert.equal(await page.locator('button.region').count(),0)
    await start.click()
    await page.getByText('发送并识别').waitFor()
    await page.evaluate(id=>{location.hash='/workbench?project='+id},project.data.id)
    await row.waitFor()
    // Element Plus closes the old confirmation on hashchange.
    await page.locator('.el-message-box').waitFor({state:'hidden'})
    assert.equal(sent,1)
    const otherRows=await (await fetch(api+'/projects/'+other.data.id+'/assets')).json()
    assert.equal(otherRows.data.assets[0].recognition.state,'idle')
    console.log('PASS switching projects invalidates prior consent and clears old OCR')
    assert.deepEqual(errors,[])
    console.log('PASS manual consent, reactive refresh, three regions, focus at 1440/390, reload without replay')
  } catch(e) { await shot('error'); throw e }
  finally { await browser.close() }
}
main().catch(e=>{console.error(e);process.exitCode=1})
