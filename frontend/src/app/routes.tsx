import {lazy, type ReactNode} from 'react';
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
];

export const notFoundMeta: MetaInfo = {title: pageTitle('Page not found'), description: 'The page you requested could not be found.', noindex: true};

export function resolveRoute(pathname: string): {route: RouteDef; params: Params} | null {
  for (const route of routes) {
    const params = matchPath(route.path, pathname);
    if (params) return {route, params};
  }
  return null;
}
