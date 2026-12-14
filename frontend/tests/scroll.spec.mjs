import {test,expect} from '@playwright/test';
for (const viewport of [{width:390,height:844},{width:1440,height:900}]) {
 test('document scrolls at '+viewport.width,async({page})=>{
 await page.setViewportSize(viewport);
 await page.goto('/');
 await expect(page.getByRole('heading',{name:'Daarus Salaam'})).toBeVisible();
 await page.evaluate(()=>{const el=document.createElement('section');el.style.minHeight='200vh';el.textContent='Scroll regression fixture';document.querySelector('main').append(el)});
 await page.evaluate(()=>window.scrollTo(0,document.documentElement.scrollHeight));
 await expect.poll(()=>page.evaluate(()=>window.scrollY)).toBeGreaterThan(0);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 });
}
