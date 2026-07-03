import "@testing-library/jest-dom/vitest";

// jsdom has no layout engine, so recharts' <ResponsiveContainer> — which sizes
// itself off ResizeObserver + clientWidth/Height — would otherwise measure
// 0x0 and refuse to render its children. Give it a stable non-zero size.
class ResizeObserverMock {
  observe() {}
  unobserve() {}
  disconnect() {}
}
global.ResizeObserver = global.ResizeObserver || ResizeObserverMock;

for (const prop of ["offsetWidth", "offsetHeight", "clientWidth", "clientHeight"] as const) {
  Object.defineProperty(HTMLElement.prototype, prop, {
    configurable: true,
    value: prop.includes("Width") ? 800 : 400,
  });
}
