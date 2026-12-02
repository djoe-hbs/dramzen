import { Component, lazy, Suspense, type ReactNode } from "react";

const Scene3D = lazy(() => import("./Scene3D"));

/** The 3D scene is decoration only: if it can't run (no WebGL, error), show nothing. */
class Boundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? null : this.props.children;
  }
}

export function Scene3DSlot(props: { speed?: number; dark?: boolean }) {
  return (
    <Boundary>
      <Suspense fallback={null}>
        <Scene3D {...props} />
      </Suspense>
    </Boundary>
  );
}
