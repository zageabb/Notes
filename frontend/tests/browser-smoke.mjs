// Run only against the isolated fixture server created by scripts/test-v3-browser.sh.
import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
const executablePath=process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE;
if(!executablePath)throw new Error('Set PLAYWRIGHT_CHROMIUM_EXECUTABLE to an installed Chromium/Chrome binary');
const origin=process.env.NOTES_TEST_URL;
if(!origin || !/^http:\/\/127\.0\.0\.1:\d+$/.test(origin))throw new Error('Use an isolated loopback test server');
const browser=await chromium.launch({executablePath,headless:true,args:['--no-proxy-server',...(process.env.NOTES_TEST_CHROMIUM_NO_SANDBOX==='1'?['--no-sandbox']:[])]});
try {
 const page=await browser.newPage({viewport:{width:1440,height:900}});
 const errors=[];
 page.on('pageerror',error=>errors.push(error.message));
 await page.goto(origin+'/v3');
 await page.getByRole('button',{name:'New document',exact:true}).click();
 await page.getByRole('textbox',{name:'Document title'}).fill('Browser smoke');
 await page.getByRole('textbox',{name:'Markdown source'}).fill('# Inspection\n\n| Part | Qty |\n| --- | --- |\n| Relay | 2 |\n\n```python\nprint("ok")\n```\n\n```mermaid\nflowchart LR\n A[Start] --> B[Finish]\n```\n');
 await page.getByRole('button',{name:'Save',exact:true}).click();
 await page.getByRole('status').getByText('Saved',{exact:true}).waitFor({timeout:10000});
 await page.locator('.preview table').waitFor({timeout:15000});
 await page.locator('.preview code.hljs').waitFor({timeout:20000});
 const svg=page.locator('.preview .diagram svg');
 await svg.waitFor({timeout:30000});
 const mermaidScript=await page.locator('script[src*="mermaid.min-"]').getAttribute('src');
 assert.ok(mermaidScript,'Expected locally bundled Mermaid script');
 assert.equal(new URL(mermaidScript,origin).origin,origin);
 const labels=await svg.textContent();
 assert.match(labels,/Start/);
 assert.match(labels,/Finish/);
 if(process.env.NOTES_TEST_SCREENSHOT)await page.screenshot({path:process.env.NOTES_TEST_SCREENSHOT,fullPage:true});
 await page.getByRole('link',{name:'Notes v2'}).click();
 await page.locator('#appShell').waitFor();
 await page.goto(origin+'/v3');
 await page.getByRole('button',{name:/Browser smoke/}).click();
 await page.getByRole('textbox',{name:'Document title'}).waitFor();
 assert.equal(await page.getByRole('textbox',{name:'Document title'}).inputValue(),'Browser smoke');
 assert.deepEqual(errors,[]);
 console.log('PASS browser create/save/reopen, table, highlighted code, labelled Mermaid SVG, v2 fallback');
} finally {await browser.close()}
