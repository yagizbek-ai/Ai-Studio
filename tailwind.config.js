/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: 'class',
  content: ['./ui/**/*.html', './ui/**/*.js'],
  theme: {
    extend: {
      colors: {
        bg: '#13151A',
        panel: '#1C2029',
        line: '#2B3140',
        ink: '#EEF1F7',
        muted: '#9AA5B8',
        accent: '#F06A38',
      },
      fontFamily: {
        sans: ['"Inter"', '"Segoe UI Variable Text"', '"Segoe UI"', 'system-ui', 'sans-serif'],
        display: ['"Plus Jakarta Sans"', '"Inter"', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
      },
    },
  },
  plugins: [],
};
