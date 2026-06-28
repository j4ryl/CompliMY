/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: '#f5f7fb',
        surface: '#ffffff',
        'surface-elevated': '#f8fafc',
        border: '#d8dee8',
        'border-accent': '#c8d0dc',
        'text-primary': '#172033',
        'text-secondary': '#4b5b73',
        'text-tertiary': '#718096',
        accent: '#0e7490',
        danger: '#dc2626',
        warning: '#b45309',
        info: '#2563eb',
      },
      fontFamily: {
        sans: ['"Inter"', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
      },
      borderRadius: {
        badge: '4px',
        card: '6px',
      },
    },
  },
  plugins: [],
}
