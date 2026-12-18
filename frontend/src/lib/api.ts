/**
 * Typed API client. Authentication uses an opaque bearer token returned by /auth/login (see docs/adr/0001-authentication.md).
 * The token is kept in sessionStorage by default (cleared when the tab closes); "remember me" uses localStorage.
 * Storage can be unavailable (private windows, blocked storage), so every access is guarded and falls back to memory.
 */
import {DEMO} from '../demo/flag';

export const API_BASE: string = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, '') ?? '';
/** In demonstration mode a built-in mock stands in for the API; nothing leaves the browser. */
export const apiConfigured = DEMO || API_BASE !== '';

const KEY = 'ds_session';
let memoryToken: string | null = null;

export function getToken(): string | null {
  if (memoryToken) return memoryToken;
  try { return sessionStorage.getItem(KEY) ?? localStorage.getItem(KEY); } catch { return null; }
}
export function setToken(token: string | null, remember = false) {
  memoryToken = token;
  try {
    sessionStorage.removeItem(KEY); localStorage.removeItem(KEY);
    if (token) (remember ? localStorage : sessionStorage).setItem(KEY, token);
  } catch { /* memory fallback only */ }
}

export type FieldErrors = Record<string, string[]>;
export class ApiError extends Error {
  status: number;
  fields: FieldErrors;
  constructor(status: number, message: string, fields: FieldErrors = {}) { super(message); this.status = status; this.fields = fields; }
}

function describe(status: number, body: unknown): ApiError {
  if (body && typeof body === 'object') {
    const record = body as Record<string, unknown>;
    if (typeof record.detail === 'string') return new ApiError(status, record.detail);
    const fields: FieldErrors = {};
    for (const [key, value] of Object.entries(record)) {
      if (Array.isArray(value)) fields[key] = value.map(String);
      else if (typeof value === 'string') fields[key] = [value];
    }
    const first = Object.values(fields)[0]?.[0];
    return new ApiError(status, first ?? 'The request could not be completed.', fields);
  }
  if (status === 429) return new ApiError(status, 'Too many requests. Please wait a moment and try again.');
  return new ApiError(status, status >= 500 ? 'The server had a problem. Please try again shortly.' : 'The request could not be completed.');
}

let onUnauthorised: (() => void) | null = null;
export const setUnauthorisedHandler = (fn: (() => void) | null) => { onUnauthorised = fn; };

/** Backend routes end with a slash (POSTs are not redirected by Django), so add one before any query string. */
const withSlash = (path: string) => { const [base, query] = path.split('?'); return (base.endsWith('/') ? base : base + '/') + (query ? '?' + query : ''); };

export async function request<T>(method: string, path: string, body?: unknown, options: {auth?: boolean} = {}): Promise<T> {
  if (__DEMO_BUILD__ && DEMO) {
    const {demoRequest} = await import('../demo/server');
    return demoRequest<T>(method, path, body, getToken());
  }
  if (!apiConfigured) throw new ApiError(0, 'The online service is not available in this preview.');
  const headers: Record<string, string> = {Accept: 'application/json'};
  const token = getToken();
  if (token && options.auth !== false) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  let response: Response;
  try {
    response = await fetch(`${API_BASE}/api/v1${withSlash(path)}`, {method, headers, body: body === undefined ? undefined : JSON.stringify(body)});
  } catch {
    throw new ApiError(0, 'Could not reach the server. Check your connection and try again.');
  }
  if (response.status === 204) return undefined as T;
  let data: unknown = null;
  try { data = await response.json(); } catch { /* non-JSON body */ }
  if (!response.ok) {
    if (response.status === 401 && token && options.auth !== false && !path.startsWith('/auth/login')) onUnauthorised?.();
    throw describe(response.status, data);
  }
  return data as T;
}

export const get = <T>(path: string) => request<T>('GET', path);
export const post = <T>(path: string, body?: unknown, options?: {auth?: boolean}) => request<T>('POST', path, body ?? {}, options);
export const put = <T>(path: string, body: unknown) => request<T>('PUT', path, body);
export const patch = <T>(path: string, body: unknown) => request<T>('PATCH', path, body);

// ---- Types (mirror the backend payloads) ----------------------------------------------------
export type User = {
  id: number; email: string; full_name: string; phone: string; preferred_language: string; email_verified: boolean;
  roles: string[]; dashboard: string; permissions: string[]; created_at: string;
};
export type Named = {slug: string; name: string};
export type PublicProgramme = {
  slug: string; name: string; tagline: string; summary: string; admissions_open: boolean; live_only: boolean;
  delivery_modes: (Named & {is_live?: boolean})[]; teaching_arrangements: Named[];
};
export type HistoryEvent = {kind: string; from: string; to: string; message: string; at: string};
export type Application = {
  reference: string; status: string; programme: Named; track: string | null; preferred_cohort: string | null;
  delivery_mode: string; teaching_arrangement: string; motivation: string; prior_learning: string;
  submitted_at: string | null; decided_at: string | null; decision_reason: string; created_at: string; assigned_cohort: string | null;
  open_information_request: {message: string; requested_at: string} | null; history: HistoryEvent[];
};
export type Profile = {
  full_name: string; phone: string; country: string; city: string; is_minor: boolean;
  guardian_name: string; guardian_relationship: string; guardian_phone: string; guardian_email: string;
};
export type Invoice = {
  number: string; kind: string; status: string; currency: string; subtotal_minor: number; discount_minor: number; total_minor: number;
  paid_minor: number; refunded_minor: number; outstanding_minor: number; due_date: string | null; created_at: string; application: string | null;
  lines?: {description: string; amount_minor: number}[]; adjustments?: {kind: string; amount_minor: number; reason: string}[]; payments?: Payment[];
};
export type Payment = {
  reference: string; provider: string; method: string; status: string; amount_minor: number; currency: string; paid_at: string | null;
  receipt_number: string; invoice: string; sponsor_name: string; created_at: string;
};
export type Receipt = {receipt_number: string; reference: string; paid_at: string; amount_minor: number; currency: string; method: string; invoice: string; payer: string; sponsor_name: string; refunded_minor: number};
export type Page<T> = {count: number; next: string | null; previous: string | null; results: T[]};
