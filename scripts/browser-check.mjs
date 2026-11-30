// Test actual human interactions rather than calling internal browser application functions.
import { chromium } from 'playwright';
import AxeBuilder from '@axe-core/playwright';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
const browser=await chromium.launch();
const context=await browser.newContext({viewport:{width:1440,height:1080}});
const page=await context.newPage();
const base=process.env.PARCEL_URL||'http://127.0.0.1:8090';
await fs.mkdir('runtime/browser',{recursive:true});
try{
  await page.goto(base);await page.getByRole('button',{name:'Extract proposed changes'}).waitFor();
  await page.waitForFunction(()=>document.querySelector('#deal').options.length>0);
  const snapshot=await (await fetch(base+'/api/workbench')).json();
  const fresh=snapshot.deals.find(d=>d.revision===0 && Number(d.id.split('_')[1])<=30);
  assert(fresh,'Seed a fresh local runtime before rerunning the browser acceptance test');
  await page.getByLabel('DEAL',{exact:true}).selectOption(fresh.id);
  await page.getByRole('button',{name:'Load sample',exact:true}).click();
  await page.getByRole('button',{name:'Extract proposed changes'}).click();
  await page.getByText('Proposal ready. CRM fields have not changed.',{exact:true}).waitFor();
  assert(await page.locator('.fact').count()>0);
  await page.screenshot({path:'runtime/browser/01-review.png',fullPage:true});
  await page.getByRole('button',{name:'Edit',exact:true}).click();
  await page.getByRole('button',{name:'Save new revision',exact:true}).click();
  await page.getByRole('dialog').waitFor({state:'hidden'});
  await page.getByRole('button',{name:'Approve changes',exact:true}).click();
  await page.getByText('Approved locally. Audit event and remote delivery intent recorded.',{exact:true}).waitFor();
  await page.screenshot({path:'runtime/browser/02-approved.png',fullPage:true});
  const reports=[];
  for(const width of [390,768,1440]){
    await page.setViewportSize({width,height:1080});
    for(const label of ['Workspace','Accounts','Customer health','Evidence & impact']){
      await page.getByRole('button',{name:new RegExp(label.replace('&','&'))}).click();
      const overflow=await page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth}));
      assert(overflow.scroll<=width,JSON.stringify({label,...overflow}));
      const result=await new AxeBuilder({page}).analyze();
      const violations=result.violations.filter(v=>['serious','critical'].includes(v.impact));
      reports.push({width,view:label,violations:violations.map(v=>({id:v.id,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary}))}))});
      assert.equal(violations.length,0,JSON.stringify(reports.at(-1)));
    }
    await page.screenshot({path:`runtime/browser/${width}.png`,fullPage:true});
  }
  await fs.writeFile('runtime/browser/report.json',JSON.stringify(reports,null,2));
  console.log('Review, edit, approve and 12 responsive accessibility checks passed.');
}finally{await browser.close()}
