import {defineConfig} from '@playwright/test';

// Tests for the preview-only demonstration build (VITE_DEMO_MODE=true). Run with: npm run test:demo
const executablePath = process.env.PW_CHROMIUM_PATH || undefined;
const projects = [{name: 'chromium', use: {browserName: 'chromium', launchOptions: executablePath ? {executablePath} : {}}}];
if (!process.env.PW_SKIP_WEBKIT) projects.push({name: 'webkit', use: {browserName: 'webkit'}});

export default defineConfig({
  testDir: './tests',
  testMatch: /demo\.spec/,
  fullyParallel: true,
  retries: process.env.CI ? 1 : 0,
  projects,
  use: {baseURL: 'http://127.0.0.1:4174'},
  webServer: {command: 'VITE_DEMO_MODE=true npx vite build --outDir dist-demo && npx vite preview --outDir dist-demo --host 127.0.0.1 --port 4174 --strictPort', url: 'http://127.0.0.1:4174', reuseExistingServer: false, timeout: 120000},
});
