/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  // The AEGIS stylesheet (src/legacy.css) owns the base reset, so Tailwind's preflight is off.
  corePlugins: { preflight: false },
  theme: { extend: { colors: { cy: '#00e5ff', crim: '#ff2d3d', amb: '#ffb020', grn: '#22e5c8', mut: '#8aa0b8' } } },
  plugins: [],
}
