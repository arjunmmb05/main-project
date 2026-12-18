/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        background: '#F4F5F3',
        surface: '#FFFFFF',
        sidebar: {
          DEFAULT: '#202A32',
          hover: '#2A3640',
          active: '#1A2228',
          text: '#C8CFD5',
        },
        primary: {
          DEFAULT: '#344B5B',
          hover: '#283A47',
          light: '#425E72',
        },
        secondary: {
          DEFAULT: '#687B82',
          hover: '#57676D',
          light: '#EAEFF1',
        },
        text: {
          primary: '#222B33',
          secondary: '#66717B',
          muted: '#8D98A1',
        },
        border: {
          DEFAULT: '#DCE1E3',
          subtle: '#EAEFF0',
        },
        status: {
          success: '#43836A',
          'success-bg': '#EBF4F0',
          warning: '#C28A36',
          'warning-bg': '#FDF6EB',
          critical: '#B64D4D',
          'critical-bg': '#FBF0F0',
        }
      },
      fontFamily: {
        sans: ['Inter', 'IBM Plex Sans', 'system-ui', 'sans-serif'],
      },
      borderRadius: {
        DEFAULT: '4px',
        sm: '2px',
        md: '4px',
        lg: '6px',
      }
    },
  },
  plugins: [],
}
