/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        'tech-bg': '#050608', // 极深底色
        'tech-panel': 'rgba(18, 22, 30, 0.7)', // 半透明面板
        'tech-border': 'rgba(255, 255, 255, 0.08)', // 极细边框
        'accent-blue': '#3b82f6', // 科技蓝
        'accent-red': '#ef4444', // 警告红
        'holo-blue': '#3ea6ff', // 全息蓝（线稿/辉光）
        'holo-cyan': '#7ce8ff', // 全息青（高光）
        'eye-red': '#ff2d55', // 红眼霓虹
        'holo-red': '#ff3860', // 红眼辉光
      },
      fontFamily: {
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'Monaco', 'Consolas', 'monospace'],
      },
      backgroundImage: {
        'scanline': 'linear-gradient(rgba(0,0,0,0) 50%, rgba(0,0,0,0.2) 50%)',
      }
    },
  },
  plugins: [],
}