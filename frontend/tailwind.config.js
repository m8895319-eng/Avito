/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        graphite: '#121417',
        panel: '#1a1d22',
        panel2: '#22262d',
        line: '#2c313a',
        accent: '#22c55e',
        warn: '#f59e0b',
        danger: '#ef4444',
      },
    },
  },
  plugins: [],
}
