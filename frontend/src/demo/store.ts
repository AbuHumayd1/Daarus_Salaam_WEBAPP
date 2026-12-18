/** Synthetic demonstration data. Every name, email, reference and amount here is invented; nothing is real or persisted beyond this browser tab. */
import type {Application, HistoryEvent, Invoice, Payment, Profile, PublicProgramme, User} from '../lib/api';

export type RoleKey = 'applicant' | 'admissions' | 'finance' | 'admin' | 'student' | 'instructor' | 'guardian';
export const ROLE_LABELS: Record<RoleKey, string> = {
  applicant: 'Applicant', admissions: 'Admissions officer', finance: 'Finance officer', admin: 'System administrator',
  student: 'Student', instructor: 'Instructor', guardian: 'Guardian or sponsor',
};
export const DEMO_PASSWORD = 'demo-password';
const ALL_STAFF = ['admissions.view_all', 'admissions.review', 'admissions.decide', 'admissions.notes', 'admissions.enrol', 'finance.view', 'finance.reports', 'finance.issue_invoice', 'finance.record_payment', 'finance.audit_view'];

const mkUser = (id: number, key: RoleKey, full_name: string, role: string, dashboard: string, permissions: string[]): User => ({
  id, email: `${key}@demo.test`, full_name, phone: '', preferred_language: 'en', email_verified: true, roles: [role], dashboard, permissions, created_at: '2026-01-01T09:00:00Z',
});
export const DEMO_USERS: Record<RoleKey, User> = {
  applicant: mkUser(1, 'applicant', 'Amina Demo', 'applicant', '/apply', ['applicant.apply']),
  admissions: mkUser(2, 'admissions', 'Hauwa Demo', 'admissions_officer', '/portal', ['admissions.view_all', 'admissions.review', 'admissions.decide', 'admissions.notes', 'admissions.enrol']),
  finance: mkUser(3, 'finance', 'Ibrahim Demo', 'finance_officer', '/portal', ['finance.view', 'finance.reports', 'finance.issue_invoice', 'finance.record_payment', 'finance.audit_view']),
  admin: mkUser(4, 'admin', 'Yusuf Demo', 'system_admin', '/portal/admin', ALL_STAFF),
  student: mkUser(5, 'student', 'Sumayya Demo', 'student', '/portal/student', ['portal.student']),
  instructor: mkUser(6, 'instructor', 'Ustadh Demo', 'instructor', '/portal/instructor', ['portal.instructor']),
  guardian: mkUser(7, 'guardian', 'Khadija Demo', 'guardian', '/portal/guardian', ['portal.guardian']),
};

const NAMED = (slug: string, name: string) => ({slug, name});
export const PROGRAMMES: PublicProgramme[] = [
  ['beginner-arabic', 'Beginner Arabic', true], ['arabic', 'Arabic Programme', false], ['quran', 'Qur’an Memorization and Revision', false], ['islamic-studies', 'Islamic Studies', false],
].map(([slug, name, liveOnly]) => ({
  slug: slug as string, name: name as string, tagline: '', summary: '', admissions_open: true, live_only: liveOnly as boolean,
  delivery_modes: liveOnly ? [NAMED('live', 'Live')] : [NAMED('live', 'Live'), NAMED('recorded', 'Recorded')],
  teaching_arrangements: [NAMED('group', 'Group'), NAMED('private', 'Private')],
}));
const programme = (slug: string) => { const p = PROGRAMMES.find(x => x.slug === slug)!; return {slug: p.slug, name: p.name}; };

export type AppRecord = Application & {owner: 'applicant' | 'other'; applicant_name: string; applicant_email: string; notes: {author: string | null; body: string; at: string}[]; information_requests: {message: string; response: string; requested_at: string; responded_at: string | null}[]};
export type InvoiceRecord = Omit<Invoice, 'subtotal_minor' | 'discount_minor' | 'total_minor' | 'paid_minor' | 'refunded_minor' | 'outstanding_minor' | 'payments' | 'lines' | 'adjustments'> & {owner: 'applicant' | 'other'; lines: {description: string; amount_minor: number}[]; adjustments: {kind: string; amount_minor: number; reason: string}[]};
export type PaymentRecord = Payment & {owner: 'applicant' | 'other'};
export type DemoState = {apps: AppRecord[]; invoices: InvoiceRecord[]; payments: PaymentRecord[]; profile: Profile; counters: {app: number; payment: number; receipt: number; invoice: number}};

const ev = (kind: string, to: string, at: string, message = '', from = ''): HistoryEvent => ({kind, from, to, message, at});
const app = (reference: string, owner: 'applicant' | 'other', name: string, slug: string, status: string, extra: Partial<AppRecord> = {}): AppRecord => ({
  reference, owner, applicant_name: name, applicant_email: `${name.toLowerCase().replace(/[^a-z]+/g, '.')}@demo.test`, status, programme: programme(slug), track: null, preferred_cohort: null,
  delivery_mode: 'live', teaching_arrangement: 'group', motivation: status === 'draft' ? '' : 'Demo motivation text: I would like to study this programme (synthetic).', prior_learning: '', submitted_at: status === 'draft' ? null : '2026-02-02T10:00:00Z',
  decided_at: null, decision_reason: '', created_at: '2026-02-01T10:00:00Z', assigned_cohort: null, open_information_request: null, notes: [], information_requests: [],
  history: status === 'draft' ? [ev('created', 'draft', '2026-02-01T10:00:00Z')] : [ev('created', 'draft', '2026-02-01T10:00:00Z'), ev('submitted', 'submitted', '2026-02-02T10:00:00Z', '', 'draft')], ...extra,
});

export function seed(): DemoState {
  const infoMsg = 'Please tell us about any previous Arabic study (demo request).';
  return {
    counters: {app: 12, payment: 2, receipt: 2, invoice: 4},
    profile: {full_name: 'Amina Demo', phone: '+000 000 0000', country: 'Demoland', city: 'Sample City', is_minor: false, guardian_name: '', guardian_relationship: '', guardian_phone: '', guardian_email: ''},
    apps: [
      app('DS-DEMO-0001', 'applicant', 'Amina Demo', 'beginner-arabic', 'draft'),
      app('DS-DEMO-0002', 'applicant', 'Amina Demo', 'quran', 'info_requested', {open_information_request: {message: infoMsg, requested_at: '2026-02-04T10:00:00Z'}, information_requests: [{message: infoMsg, response: '', requested_at: '2026-02-04T10:00:00Z', responded_at: null}], history: [ev('created', 'draft', '2026-02-01T10:00:00Z'), ev('submitted', 'submitted', '2026-02-02T10:00:00Z'), ev('info_requested', 'info_requested', '2026-02-04T10:00:00Z', infoMsg)]}),
      app('DS-DEMO-0003', 'applicant', 'Amina Demo', 'arabic', 'approved', {decided_at: '2026-02-06T10:00:00Z', decision_reason: 'Approved (demo decision).', history: [ev('created', 'draft', '2026-02-01T10:00:00Z'), ev('submitted', 'submitted', '2026-02-02T10:00:00Z'), ev('approved', 'approved', '2026-02-06T10:00:00Z', 'Approved (demo decision).')]}),
      app('DS-DEMO-0004', 'applicant', 'Amina Demo', 'islamic-studies', 'enrolled', {assigned_cohort: 'Demo Cohort 2026-A', history: [ev('submitted', 'submitted', '2026-01-10T10:00:00Z'), ev('approved', 'approved', '2026-01-12T10:00:00Z'), ev('enrolled', 'enrolled', '2026-01-15T10:00:00Z', 'Enrolled after payment.')]}),
      app('DS-DEMO-0005', 'other', 'Demo Student One', 'arabic', 'submitted'),
      app('DS-DEMO-0006', 'other', 'Demo Student Two', 'beginner-arabic', 'submitted'),
      app('DS-DEMO-0007', 'other', 'Demo Student Three', 'quran', 'under_review'),
      app('DS-DEMO-0008', 'other', 'Demo Student Four', 'islamic-studies', 'placement_pending'),
      app('DS-DEMO-0009', 'other', 'Demo Student Five', 'arabic', 'rejected', {decision_reason: 'Not approved (demo reason).', decided_at: '2026-02-05T10:00:00Z'}),
      app('DS-DEMO-0010', 'other', 'Demo Student Six', 'beginner-arabic', 'approved', {decided_at: '2026-02-07T10:00:00Z'}),
    ],
    invoices: [
      {number: 'INV-DEMO-0001', owner: 'applicant', kind: 'tuition', status: 'issued', currency: 'NGN', due_date: '2026-03-01', created_at: '2026-02-06T10:00:00Z', application: 'DS-DEMO-0003',
        lines: [{description: 'Demo registration fee (not a real fee)', amount_minor: 100000}, {description: 'Demo tuition line (not a real fee)', amount_minor: 400000}], adjustments: [{kind: 'scholarship', amount_minor: 100000, reason: 'Demo scholarship (sample)'}]},
      {number: 'INV-DEMO-0002', owner: 'applicant', kind: 'registration', status: 'issued', currency: 'NGN', due_date: null, created_at: '2026-01-12T10:00:00Z', application: 'DS-DEMO-0004', lines: [{description: 'Demo registration fee (not a real fee)', amount_minor: 100000}], adjustments: []},
      {number: 'INV-DEMO-0003', owner: 'other', kind: 'registration', status: 'issued', currency: 'NGN', due_date: '2026-03-05', created_at: '2026-02-07T10:00:00Z', application: 'DS-DEMO-0010', lines: [{description: 'Demo registration fee (not a real fee)', amount_minor: 100000}], adjustments: []},
      {number: 'INV-DEMO-0004', owner: 'other', kind: 'tuition', status: 'issued', currency: 'NGN', due_date: null, created_at: '2026-01-20T10:00:00Z', application: null, lines: [{description: 'Demo tuition line (not a real fee)', amount_minor: 300000}], adjustments: []},
    ],
    payments: [
      {reference: 'DEMO-PAY-0001', owner: 'applicant', invoice: 'INV-DEMO-0002', provider: 'demo', method: 'card', status: 'success', amount_minor: 100000, currency: 'NGN', paid_at: '2026-01-14T10:00:00Z', receipt_number: 'RCT-DEMO-0001', sponsor_name: '', created_at: '2026-01-14T09:58:00Z'},
      {reference: 'DEMO-PAY-0002', owner: 'other', invoice: 'INV-DEMO-0004', provider: 'demo', method: 'manual', status: 'success', amount_minor: 100000, currency: 'NGN', paid_at: '2026-01-25T10:00:00Z', receipt_number: 'RCT-DEMO-0002', sponsor_name: 'Demo Sponsor Ltd', created_at: '2026-01-25T10:00:00Z'},
    ],
  };
}

const KEY = 'ds_demo_state';
let state: DemoState | null = null;
export function getState(): DemoState {
  if (state) return state;
  try { const raw = sessionStorage.getItem(KEY); if (raw) { state = JSON.parse(raw) as DemoState; return state; } } catch { /* fall through to seed */ }
  state = seed();
  return state;
}
export function save() { try { sessionStorage.setItem(KEY, JSON.stringify(state)); } catch { /* memory only */ } }
export function resetState() { state = seed(); save(); }
