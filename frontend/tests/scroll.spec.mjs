import {test,expect} from '@playwright/test';
for(const viewport of [{width:390,height:844},{width:1440,height:900}]){
test('homepage scroll and navigation '+viewport.width,async({page})=>{
await page.setViewportSize(viewport);await page.goto('/');
await expect(page.getByRole('heading',{level:1})).toContainText('Learn. Understand.');
if(viewport.width<1200){await page.getByRole('button',{name:'Menu',exact:true}).click();await expect(page.getByRole('navigation')).toBeVisible();}
await page.getByRole('navigation').getByRole('link',{name:'Programmes',exact:true}).click();
await expect(page).toHaveURL(/#programmes$/);
if(viewport.width<1200)await expect(page.getByRole('button',{name:'Menu',exact:true})).toHaveAttribute('aria-expanded','false');
await expect.poll(()=>page.evaluate(()=>window.scrollY)).toBeGreaterThan(0);
expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBeTruthy();
await expect(page.getByRole('heading',{name:'Beginner Arabic',exact:true})).toBeVisible();
await expect(page.getByText('Live classes only',{exact:true})).toBeVisible();
});}
