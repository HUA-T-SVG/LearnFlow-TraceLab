// Run through run_asr.py with local WAV playback and mocked transcription.
const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const site=process.env.ZHIXU_URL
const project=process.env.ASR_PROJECT
const out=process.env.ASR_SHOTS

async function main(){
  fs.mkdirSync(out,{recursive:true})
  const browser=await chromium.launch({headless:true})
  const page=await browser.newPage({viewport:{width:1440,height:1000},locale:'zh-CN'})
  page.setDefaultTimeout(14000)
  const errors=[]
  let sent=0
  page.on('pageerror',e=>errors.push(e.message))
  page.on('request',r=>{if(r.method()==='POST' && r.url().endsWith('/transcribe')) sent++})
  const shot=name=>page.screenshot({path:path.join(out,name+'.png'),animations:'disabled'})
  try{
    await page.goto(site+'/#/login')
    await page.fill('#login-user','实验演示')
    await page.fill('#login-pwd','demo')
    await page.click('button[type=submit]')
    await page.waitForURL('**/#/dashboard')
    await page.goto(site+'/#/workbench?project='+project)
    const start=page.getByRole('button',{name:'转写这段录音'})
    await start.click()
    await page.locator('.el-message-box').getByText('取消').click()
    await page.locator('.el-message-box').waitFor({state:'hidden'})
    assert.equal(sent,0)
    await start.click()
    const response=page.waitForResponse(r=>r.url().endsWith('/transcribe') && r.request().method()==='POST')
    await page.getByText('发送并转写').click()
    assert.equal((await response).status(),200)
    await page.getByText('转写完成',{exact:true}).waitFor()
    const rows=page.locator('button.segment')
    assert.equal(await rows.count(),3)
    assert.equal(sent,1)
    const endpoint=process.env.TRACELAB_SERVER_URL+'/api/v1/projects/'+project+'/assets'
    const record=(await (await fetch(endpoint)).json()).data.assets[0]
    const info=record.transcription
    assert.equal(info.duration_ms,56000)
    assert.equal(record.audio_timestamp_sec,365.5)
    const time=info.segments[1].start_ms/1000
    const search=page.getByLabel('搜索转写内容')
    await search.fill('矩阵乘法')
    assert.equal(await rows.count(),1)
    await page.waitForFunction(()=>document.querySelector('audio')?.readyState>=1)
    await rows.first().click()
    await page.waitForFunction(t=>{
      const a=document.querySelector('audio')
      return !a.paused && a.currentTime>=t && a.currentTime<t+1.8
    },time)
    await page.locator('.segment.current').getByText('播放中').waitFor()
    await rows.first().click()
    await page.waitForFunction(()=>document.querySelector('audio').paused)
    const actual=await page.locator('audio').evaluate(a=>a.currentTime)
    assert.ok(Math.abs(actual-time)<2,'seek '+actual+' vs '+time)
    await search.fill('')
    await page.locator('.el-message').first().waitFor({state:'hidden'})
    await shot('transcript-desktop')
    await page.setViewportSize({width:390,height:844})
    await rows.nth(2).click()
    await rows.nth(2).getByText('播放中').waitFor()
    await rows.nth(2).click()
    await rows.nth(2).getByText('已暂停').waitFor()
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    await shot('transcript-mobile')
    await page.reload()
    await rows.nth(2).waitFor()
    assert.equal(sent,1)
    assert.deepEqual(errors,[])
    console.log('PASS cancel, manual ASR, search, original audio seek '+time+'s observed '+actual.toFixed(2)+'s, mobile pause, persisted reload')
    await page.goto(site+'/#/workbench?project='+process.env.ASR_AAC_PROJECT)
    await start.click()
    await page.getByText('发送并转写').click()
    await page.getByText('转写完成',{exact:true}).waitFor()
    await page.waitForFunction(()=>document.querySelector('audio')?.readyState>=1)
    const aac=page.locator('audio').first()
    assert.match(await aac.getAttribute('src'),/\.aac\?playback=wav$/)
    assert.ok(Math.abs(await aac.evaluate(a=>a.duration)-56.064)<0.002)
    for (const width of [390,1440]) {
      await page.setViewportSize({width,height:900})
      await rows.nth(2).click()
      await rows.nth(2).getByText('播放中').waitFor()
      const observed=await aac.evaluate(a=>a.currentTime)
      assert.ok(observed>=49.79 && observed<51.8,'AAC seek '+observed)
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
      await shot('aac-'+width)
      await rows.nth(2).click()
      await rows.nth(2).getByText('已暂停').waitFor()
      console.log('PASS AAC third segment at '+width+'px, target 49.8s observed '+observed.toFixed(3)+'s')
    }
    assert.equal(sent,2)
    assert.deepEqual(errors,[])
  }catch(e){await shot('asr-error');throw e}
  finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
