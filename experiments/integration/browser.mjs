import {chromium} from 'playwright';
import {mkdir,writeFile} from 'node:fs/promises';
const out='runs/browser';await mkdir(out,{recursive:true});
const browser=await chromium.launch({headless:true});
try{
 const page=await browser.newPage({viewport:{width:1280,height:900}});
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto('http://127.0.0.1:8000/dashboard/',{waitUntil:'networkidle'});
 await page.getByText('Loaded 15 committed experiment reports.').waitFor();
 if(await page.locator('#feedback_table tbody tr').count()!==4)throw Error('Missing feedback policy rows');
 if(await page.locator('#expanded_feedback_table tbody tr').count()!==4)throw Error('Missing expanded feedback policies');
 if(await page.locator('#lane_table tbody tr').count()!==3)throw Error('Missing lane audit rows');
 if(await page.locator('#site_generalization tbody tr').count()!==6)throw Error('Missing location-disjoint rows');
 const states=[];
 for(const radius of ['1','2','3']){
   await page.locator('#radius').selectOption(radius);
   states.push({radius,text:await page.locator('#safety').innerText()});
 }
 const expected=[['0/21','0/12'],['1/21','2/12'],['5/21','3/12']];
 if(states.some((s,i)=>expected[i].some(v=>!s.text.includes(v))))throw Error('Incorrect sensitivity output');
 if(errors.length)throw Error(errors.join('; '));
 await page.screenshot({path:out+'/dashboard.png',fullPage:true});
 await writeFile(out+'/result.json',JSON.stringify({states,errors,status:'passed'},null,2));
}finally{await browser.close()}
