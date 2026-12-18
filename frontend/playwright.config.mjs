import {defineConfig} from '@playwright/test';

// Locally, Chromium may live outside Playwright's default path: set PW_CHROMIUM_PATH to its executable.
// WebKit is installed in CI (npx playwright install --with-deps chromium webkit).
const executablePath = process.env.PW_CHROMIUM_PATH || undefined;
const projects = [{name: 'chromium', use: {browserName: 'chromium', launchOptions: executablePath ? {executablePath} : {}}}];
if (!process.env.PW_SKIP_WEBKIT) projects.push({name: 'webkit', use: {browserName: 'webkit'}});

export default defineConfig({
  testDir: './tests',
  fullyParallel: true,
  projects,
  use: {baseURL: 'http://127.0.0.1:4173'},
  webServer: {command: 'VITE_API_BASE_URL=http://api.test npm run dev -- --host 127.0.0.1 --port 4173 --strictPort', url: 'http://127.0.0.1:4173', reuseExistingServer: false},
});
