import {Component, type ReactNode} from 'react';

type State = {failed: boolean};

/** Catches render errors and failed route-chunk loads (for example after a deployment or on a dropped connection). */
export class ErrorBoundary extends Component<{children: ReactNode}, State> {
  state: State = {failed: false};
  static getDerivedStateFromError(): State { return {failed: true}; }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <main id="main" tabIndex={-1} className="shell section support-page" role="alert">
        <h1 className="page-title">This page could not be loaded</h1>
        <p className="page-intro">Check your connection and try again. If the problem continues, contact the institute.</p>
        <div className="actions"><button className="button" type="button" onClick={() => window.location.reload()}>Reload page</button><a className="button outline-dark" href="/">Return home</a></div>
      </main>
    );
  }
}
