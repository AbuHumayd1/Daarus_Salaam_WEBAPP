import {test,expect} from '@playwright/test';
for(const viewport of [{width:390,height:844},{width:1440,height:900}]){
test('homepage scroll and navigation '+viewport.width,async({page})=>{
await page.setViewportSize(viewport);await page.goto('/');
await expect(page.getByRole('heading',{level:1})).toContainText('Learn. Understand.');
if(viewport.width<1200){await page.getByRole('button',{name:'Menu',exact:true}).click();await expect(page.getByRole('navigation')).toBeVisible();}
await page.getByRole('navigation').getByRole('link',{name:'Programmes',exact:true}).click();
await expect(page).toHaveURL(/\/programmes$/);
if(viewport.width<1200)await expect(page.getByRole('button',{name:'Menu',exact:true})).toHaveAttribute('aria-expanded','false');
await expect(page.getByRole('heading',{name:'All Programmes'})).toBeVisible();
expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth)).toBeTruthy();
await expect(page.getByRole('heading',{name:'Beginner Arabic',exact:true})).toBeVisible();
await expect(page.getByText('Live classes only',{exact:true})).toBeVisible();
});}

for(const width of [390,1440])test('catalogue and return navigation '+width,async({page})=>{await page.setViewportSize({width,height:844});await page.goto('/');await expect(page.locator('#programmes .programme')).toHaveCount(3);await page.getByRole('link',{name:'View All Programmes'}).click();await expect(page).toHaveURL(/\/programmes$/);await expect(page.getByRole('heading',{name:'All Programmes'})).toBeVisible();await expect(page.locator('.programme')).toHaveCount(4);await expect(page.getByRole('heading',{name:'Islamic Studies',exact:true})).toBeVisible();expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();await page.reload();await expect(page.locator('.programme')).toHaveCount(4);await page.getByRole('link',{name:'Contact Admissions',exact:true}).click();await expect(page).toHaveURL(/\/#admissions$/);await expect(page.getByRole('heading',{name:'How It Works'})).toBeVisible();});

for(const width of [320,390,430,768,1024,1440,1920])test('responsive public pages and appearance '+width,async({page})=>{await page.setViewportSize({width,height:844});await page.emulateMedia({colorScheme:'light'});await page.goto('/about');await expect(page.getByRole('heading',{level:1})).toHaveText('About Daarus Salaam');await page.getByRole('button',{name:'Switch to dark appearance'}).click();await expect(page.locator('html')).toHaveAttribute('data-theme','dark');await page.reload();await expect(page.locator('html')).toHaveAttribute('data-theme','dark');for(const slug of ['beginner-arabic','arabic','quran','islamic-studies']){await page.goto('/programmes/'+slug);await expect(page.getByRole('heading',{level:1})).toBeVisible();await expect(page.getByRole('link',{name:'Enquire about this programme'})).toHaveAttribute('href',/wa.me/);expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();}await page.getByRole('button',{name:'Switch to light appearance'}).click();await expect(page.locator('html')).toHaveAttribute('data-theme','light');});

test('editorial layout and footer branding',async({page})=>{await page.setViewportSize({width:390,height:844});await page.goto('/about');await expect(page.locator('.editorial-item')).toHaveCount(4);await expect(page.locator('.page-footer .brand small')).toBeVisible();await expect(page.locator('.theme-toggle svg')).toBeVisible();await page.goto('/programmes/arabic');await expect(page.locator('.curriculum li')).toHaveCount(3);await expect(page.locator('.pathway')).toBeVisible();});
