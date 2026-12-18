/** Single source for site-wide constants. Update here, not in components. */
export const SITE_ORIGIN = 'https://daarus-salaam-webapp.pages.dev';
export const SITE_NAME = 'Daarus Salaam';
export const SITE_TAGLINE = 'An online Islamic institute';
export const WHATSAPP_BASE = 'https://wa.me/2348187430368';
export const PHONES = [
  {display: '0818 743 0368', compact: '08187430368', tel: '+2348187430368'},
  {display: '0807 832 1088', compact: '08078321088', tel: '+2348078321088'},
];
export const whatsappLink = (text?: string) => (text ? `${WHATSAPP_BASE}?text=${encodeURIComponent(text)}` : WHATSAPP_BASE);
