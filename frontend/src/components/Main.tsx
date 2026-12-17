import type {ReactNode} from 'react';

/** Every page renders exactly one <Main>. It is the skip-link target and receives focus after client-side navigation. */
export function Main({className, children}: {className?: string; children: ReactNode}) {
  return <main id="main" tabIndex={-1} className={className}>{children}</main>;
}
