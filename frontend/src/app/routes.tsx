import {DEMO} from '../demo/flag';
import {lazy, type ComponentType, type ReactNode} from 'react';
import Home from '../pages/Home';
import NotFound from '../pages/NotFound';
import {pageTitle, type MetaInfo} from '../lib/meta';
import {matchPath, type Params} from '../lib/router';
import {SITE_NAME, SITE_TAGLINE} from '../lib/site';
import {programmes, slugs} from '../programmes';
import type {SupportKind} from '../pages/Support';

const About = lazy(() => import('../pages/About'));
const Programmes = lazy(() => import('../pages/Programmes'));
const ProgrammeDetail = lazy(() => import('../pages/ProgrammeDetail'));
const Admissions = lazy(() => import('../pages/Admissions'));
const Support = lazy(() => import('../pages/Support'));
const Auth = lazy(() => import('../pages/auth/Auth'));
const named = <T extends Record<string, ComponentType<any>>>(load: () => Promise<T>, name: keyof T) => lazy(async () => ({default: (await load())[name] as ComponentType<any>}));
const DemoGuide = __DEMO_BUILD__ ? lazy(() => import('../demo/DemoGuide')) : null;
const DemoCheckout = __DEMO_BUILD__ ? lazy(() => import('../demo/DemoCheckout')) : null;
const Guard = named(() => import('../components/Guard'), 'Guard');
const A = (name: 'ApplicantHome' | 'NewApplication' | 'ProfilePage' | 'ApplicationPage') => named(() => import('../pages/portal/Applicant'), name);
const P = (name: 'InvoiceList' | 'InvoicePage' | 'PaymentReturn' | 'ReceiptPage') => named(() => import('../pages/portal/Payments'), name);
const S = (name: 'StaffHome' | 'ComingLater' | 'AdmissionsQueue' | 'AdmissionsDetail' | 'FinanceHome') => named(() => import('../pages/staff/Staff'), name);
const ApplicantHome = A('ApplicantHome'), NewApplication = A('NewApplication'), ProfilePage = A('ProfilePage'), ApplicationPage = A('ApplicationPage');
const InvoiceList = P('InvoiceList'), InvoicePage = P('InvoicePage'), PaymentReturn = P('PaymentReturn'), ReceiptPage = P('ReceiptPage');
const StaffHome = S('StaffHome'), ComingLater = S('ComingLater'), AdmissionsQueue = S('AdmissionsQueue'), AdmissionsDetail = S('AdmissionsDetail'), FinanceHome = S('FinanceHome');

/**
 * The route table. To add a screen, append an entry (lazy-load the page module) — nothing else needs editing.
 * - meta: head tags for the route. Set noindex for private/authenticated screens.
 * - footer: 'full' (homepage motto footer) or 'compact'.
 */
export type RouteDef = {
  path: string;
  meta: (params: Params) => MetaInfo;
  element: (params: Params) => ReactNode;
  footer?: 'full' | 'compact';
};

const support = (kind: SupportKind, title: string, description: string): RouteDef => ({
  path: '/' + kind,
  meta: () => ({title: pageTitle(title), description}),
  element: () => <Support kind={kind}/>,
});

const unknownProgramme = {
  meta: {title: pageTitle('Programme not found'), description: 'This programme page does not exist.', noindex: true},
};

const priv = (title: string) => ({title: pageTitle(title), description: 'Private area of the Daarus Salaam portal.', noindex: true});
const portal = (path: string, title: string, element: (p: Params) => ReactNode, permission?: string): RouteDef => ({
  path, meta: () => priv(title), footer: 'compact',
  element: params => <Guard permission={permission}>{element(params)}</Guard>,
});
const auth = (path: string, title: string, kind: 'login' | 'register' | 'forgot' | 'reset' | 'activate' | 'verify'): RouteDef => ({
  path, meta: () => priv(title), element: () => <Auth kind={kind}/>,
});

export const routes: RouteDef[] = [
  {path: '/', footer: 'full', meta: () => ({title: `${SITE_NAME} — ${SITE_TAGLINE}`, description: 'Structured online learning in Qur’an, Arabic and Islamic Studies from Daarus Salaam, an online Islamic institute.'}), element: () => <Home/>},
  {path: '/about', meta: () => ({title: pageTitle('About'), description: 'About Daarus Salaam: our mission, vision and academic approach to structured online Islamic education.'}), element: () => <About/>},
  {path: '/programmes', meta: () => ({title: pageTitle('Programmes'), description: 'Explore Beginner Arabic, the Arabic Programme, Qur’an Memorization & Revision and Islamic Studies.'}), element: () => <Programmes/>},
  {
    path: '/programmes/:slug',
    meta: ({slug}) => slugs.includes(slug) ? {title: pageTitle(programmes[slugs.indexOf(slug)][1]), description: programmes[slugs.indexOf(slug)][3]} : unknownProgramme.meta,
    element: ({slug}) => slugs.includes(slug) ? <ProgrammeDetail slug={slug}/> : <NotFound heading="Programme not found" message="We could not find that programme. View all programmes to choose a pathway."/>,
  },
  {path: '/admissions', meta: () => ({title: pageTitle('Admissions'), description: 'Choose a programme and class arrangement and prepare an admission enquiry. Online registration is not yet available.'}), element: () => <Admissions/>},
  support('contact', 'Contact', 'Contact Daarus Salaam admissions by WhatsApp or telephone to discuss programmes and learning arrangements.'),
  support('faq', 'Frequently asked questions', 'Answers about applying, beginner study, recorded and live classes, language of instruction and the academic year.'),
  support('policies', 'Academic and admissions policies', 'Pre-launch academic and admissions information. Full institutional policies are pending approval.'),
  support('privacy', 'Privacy information', 'How the Daarus Salaam public website treats personal information before online registration opens.'),
  support('terms', 'Website terms of use', 'Terms of use for the Daarus Salaam public website. Enrolment and payment terms are pending approval.'),
  ...(__DEMO_BUILD__ && DEMO && DemoGuide && DemoCheckout ? [
    {path: '/demo', meta: () => priv('Demonstration guide'), element: () => <DemoGuide/>} as RouteDef,
    portal('/portal/demo-checkout', 'Demo checkout', () => <DemoCheckout/>),
  ] : []),
  auth('/login', 'Sign in', 'login'),
  auth('/register', 'Create an account', 'register'),
  auth('/forgot-password', 'Reset your password', 'forgot'),
  auth('/reset-password', 'Choose a new password', 'reset'),
  auth('/activate', 'Activate your account', 'activate'),
  auth('/verify-email', 'Confirm your email', 'verify'),
  portal('/apply', 'Your applications', () => <ApplicantHome/>),
  portal('/apply/new', 'Start an application', () => <NewApplication/>),
  portal('/apply/profile', 'Your details', () => <ProfilePage/>),
  portal('/apply/:reference', 'Application', ({reference}) => <ApplicationPage reference={reference}/>),
  portal('/portal/invoices', 'Invoices', () => <InvoiceList/>),
  portal('/portal/invoices/:number', 'Invoice', ({number}) => <InvoicePage number={number}/>),
  portal('/portal/payments/return', 'Payment status', () => <PaymentReturn/>),
  portal('/portal/receipts/:reference', 'Receipt', ({reference}) => <ReceiptPage reference={reference}/>),
  portal('/portal', 'Staff portal', () => <StaffHome/>),
  portal('/portal/admin', 'Administration', () => <StaffHome/>),
  portal('/portal/academics', 'Academics', () => <StaffHome/>),
  portal('/portal/admissions', 'Admissions queue', () => <AdmissionsQueue/>, 'admissions.view_all'),
  portal('/portal/admissions/:reference', 'Application review', ({reference}) => <AdmissionsDetail reference={reference}/>, 'admissions.view_all'),
  portal('/portal/finance', 'Finance', () => <FinanceHome/>, 'finance.view'),
  portal('/portal/student', 'Student portal', () => <ComingLater title="Student portal"/>),
  portal('/portal/instructor', 'Instructor portal', () => <ComingLater title="Instructor portal"/>),
  portal('/portal/guardian', 'Guardian portal', () => <ComingLater title="Guardian portal"/>),
];

export const notFoundMeta: MetaInfo = {title: pageTitle('Page not found'), description: 'The page you requested could not be found.', noindex: true};

export function resolveRoute(pathname: string): {route: RouteDef; params: Params} | null {
  for (const route of routes) {
    const params = matchPath(route.path, pathname);
    if (params) return {route, params};
  }
  return null;
}
