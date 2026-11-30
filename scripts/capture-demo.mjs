// Capture real user flows for the README; all visible data belongs to the labeled local demo.
import {chromium} from 'playwright';
import fs from 'node:fs/promises';
const browser=await chromium.launch();
const context=await browser.newContext({viewport:{width:1440,height:1100}});
const page=await context.newPage();
const base='http://127.0.0.1:8090';
await fs.mkdir('runtime/demo-frames',{recursive:true});await fs.mkdir('assets',{recursive:true});
try{
  await page.goto(base);
  await page.waitForFunction(()=>document.querySelector('#deal').options.length>0);
  const data=await (await fetch(base+'/api/workbench')).json();
  const d=data.deals.find(d=>d.revision===0&&Number(d.id.split('_')[1])<=30);
  if(!d)throw new Error('Fresh seeded deal required');
  await page.getByLabel('DEAL',{exact:true}).selectOption(d.id);
  await page.getByRole('button',{name:'Load sample',exact:true}).click();
  await page.screenshot({path:'runtime/demo-frames/01-notes.png'});
  await page.getByRole('button',{name:'Extract proposed changes'}).click();
  await page.getByText('Proposal ready. CRM fields have not changed.',{exact:true}).waitFor();
  await page.screenshot({path:'runtime/demo-frames/02-evidence.png'});
  await page.screenshot({path:'assets/workbench.png'});
  await page.getByRole('button',{name:'Edit',exact:true}).click();
  await page.screenshot({path:'runtime/demo-frames/03-edit.png'});
  await page.getByRole('button',{name:'Save new revision',exact:true}).click();
  await page.getByRole('dialog').waitFor({state:'hidden'});
  await page.getByRole('button',{name:'Approve changes',exact:true}).click();
  await page.getByText('Approved locally. Audit event and remote delivery intent recorded.',{exact:true}).waitFor();
  await page.screenshot({path:'runtime/demo-frames/04-approved.png'});
  await page.getByRole('button',{name:/Accounts/}).click();
  await page.getByText('Inspect 4 cited signals',{exact:true}).first().click();
  await page.screenshot({path:'runtime/demo-frames/05-research.png'});
  await page.getByRole('button',{name:/Customer health/}).click();
  await page.screenshot({path:'runtime/demo-frames/06-health.png'});
  await page.getByRole('button',{name:/Evidence & impact/}).click();
  await page.screenshot({path:'runtime/demo-frames/07-impact.png'});
  console.log('Captured seven actual interaction frames and the README screenshot.');
}finally{await browser.close()}
