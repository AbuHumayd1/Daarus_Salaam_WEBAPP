import type {ReactNode} from 'react';

export function Heading({eyebrow, title, as: Tag = 'h2', children}: {eyebrow: string; title: string; as?: 'h1' | 'h2'; children?: ReactNode}) {
  return <div className="section-heading"><p className="eyebrow">{eyebrow}</p><Tag>{title}</Tag>{children && <p>{children}</p>}</div>;
}
