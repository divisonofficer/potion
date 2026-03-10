/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./index.html', './src/**/*.{js,svelte}'],
  theme: {
    extend: {
      colors: {
        bg: '#05060B',
        text: '#ECF0F8',
        muted: '#A9B1C7',
        primary: '#9CA7DE',
        primary2: '#6C72AC',
        line: '#4D506E',
        accent: '#EC630D',
      },
      boxShadow: {
        glass: '0 20px 60px rgba(0, 0, 0, 0.35)',
      },
      borderRadius: {
        xl2: '28px',
      },
      keyframes: {
        floaty: {
          '0%, 100%': { transform: 'translateY(0px)' },
          '50%': { transform: 'translateY(-6px)' },
        },
      },
      animation: {
        floaty: 'floaty 6s ease-in-out infinite',
      },
    },
  },
  plugins: [],
}
