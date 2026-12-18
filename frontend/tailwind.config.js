// Tailwind 2.2 silently drops `bg-[var(--surface)]`: it cannot tell that a bare CSS variable is a colour, so dialogs written that way had no
// background and the dark backdrop showed through. Every `[var(--x)]` in this app is a colour, so these utilities say so. (`[color:var(--x)]`
// is handled by Tailwind itself and is not touched here.)
const colourVariables = ({ matchUtilities }) => {
  const colourRule = build => value => (value.startsWith("var(--") ? build(value) : null);
  matchUtilities({
    bg: colourRule(value => ({ "background-color": value })),
    text: colourRule(value => ({ color: value })),
    border: colourRule(value => ({ "border-color": value })),
    ring: colourRule(value => ({ "--tw-ring-color": value })),
    divide: colourRule(value => ({ "& > :not([hidden]) ~ :not([hidden])": { "border-color": value } })),
    accent: colourRule(value => ({ "accent-color": value })),
  }, { values: {}, type: "any", variants: ["responsive", "hover", "focus", "disabled"] });
};

/** @type {import('tailwindcss').Config} */
module.exports = {
  mode: 'jit',
  purge: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    // Test files never carry styles. Excluding them stops Tailwind from watching a test file that is created and
    // deleted while the dev server runs, which crashed globals.css with "ENOENT: stat ..._view.test.ts".
    "!./app/**/*.test.{js,ts,jsx,tsx}",
    "!./components/**/*.test.{js,ts,jsx,tsx}",
    "!./lib/**/*.test.{js,ts,jsx,tsx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./lib/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: false,
  theme: { extend: {} },
  variants: { extend: {} },
  plugins: [colourVariables],
};
