import "@testing-library/jest-dom/vitest";

// O ResponsiveContainer do Recharts depende do ResizeObserver, ausente no jsdom
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
