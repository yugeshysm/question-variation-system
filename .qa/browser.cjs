const {chromium}=require('playwright-core')
const assert=require('node:assert')
const token=require('node:crypto').randomBytes(18).toString('hex')
const preview=require('node:child_process').spawn(require('node:path').resolve('.venv/Scripts/python.exe'),['phone_preview.py','127.0.0.1','32','4184',token],{windowsHide:true})
;(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true})
 try{
 for(const width of [1440,390,320]){
 const mobile=width<900
 const page=await browser.newPage({viewport:{width,height:mobile?844:900},isMobile:mobile,hasTouch:mobile})
 page.setDefaultTimeout(12000)
 page.on('pageerror',e=>console.log('ERROR',e.message))
 page.on('response',r=>{if(r.status()>=400) console.log('HTTP',r.status(),r.url().split('?')[0])})
 await page.goto(mobile?'http://127.0.0.1:4184/test/'+token:'http://127.0.0.1:4173/')
 async function size(name){
 await page.waitForTimeout(350)
 const extra=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)
 console.log(width,name,extra)
 if(extra>1) console.log(await page.evaluate(()=>Array.from(document.querySelectorAll('body *')).filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,7).map(e=>e.className)))
 }
 async function nav(name){
 if(mobile)await page.locator('.mobile-menu-button').click()
 await page.locator('.side-nav button[aria-label="'+name+'"]').click()
 await size(name)
 }
 await size('dashboard')
 if(process.env.QA_SCREENSHOTS) await page.screenshot({path:'.qa/home'+width+'.png'})
 await nav('Reliability Verification')
 await page.fill('#verify-question','This is my unsaved draft question.')
 await nav('Generation history')
 const input=page.locator('.saved-sets input')
 await input.fill('zzunique123456')
 await page.getByText('No matching sets.').waitFor()
 await input.fill('')
 await page.locator('.saved-sets summary').first().click()
 await size('expanded')
 if(process.env.QA_SCREENSHOTS) await page.screenshot({path:'.qa/history'+width+'.png'})
 for(const a of await page.locator('.saved-sets a:visible').all()){
 const [download]=await Promise.all([page.waitForEvent('download'),a.click()])
 assert.equal(await download.failure(),null)
 console.log(download.suggestedFilename())
 }
 if(width!==320){
 const blind=page.waitForRequest(r=>r.url().includes('/api/v1/verify?blind=true'))
 await page.locator('.saved-sets button:visible').filter({hasText:'Verify answer'}).first().click()
 await blind
 await page.locator('dialog[open]').waitFor()
 await size('verify')
 await page.locator('dialog button').filter({hasText:'Cancel request'}).click()
 await page.locator('dialog button').filter({hasText:'Close'}).click()
 }
 await nav('Reliability Verification')
 assert.equal(await page.inputValue('#verify-question'),'This is my unsaved draft question.')
 await nav('Question Generator')
 await page.fill('#seed-question','Explain the water cycle in simple language.')
 if(width!==320){
 await page.locator('#variation-count').selectOption('20')
 await page.getByText('Generate questions',{exact:true}).click()
 await page.locator('.wait-controls strong').waitFor({timeout:25000})
 await size('progress')
 await page.getByText('Cancel request',{exact:true}).click()
 await page.locator('.wait-controls').waitFor({state:'hidden'})
 }
 await nav('System Health')
 if(width===390){
 await nav('Reliability Verification')
 await page.fill('#verify-question','What is the capital of France?')
 await page.fill('#generated-answer','Berlin')
 await page.fill('#reference-text','Paris is the capital of France.')
 const response=page.waitForResponse(r=>r.url().includes('/api/v1/verify?blind=true'),{timeout:180000})
 await page.locator('.verification-layout .form-submit').click()
 const r=await response
 console.log('Live verdict',r.status(),r.headers()['x-reviewer'],(await r.json()).verdict)
 await page.getByText('Reliability report',{exact:true}).waitFor()
 await size('completed review')
 }
 await page.close()
 }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>preview.kill())
