// Styles for the Pay calculation section. Plain CSS on the AIRA tokens: Tailwind 2 here does not build
// arbitrary-value classes such as bg-[var(--primary)], which left the old choice buttons unstyled.
export const PAY_DAYS_CSS = `
.pc-section{padding:22px 20px;border-bottom:1px solid var(--line)}
.pc-head{display:flex;align-items:center;gap:10px;margin-bottom:16px}
.pc-head-icon{width:32px;height:32px;border-radius:9px;display:grid;place-items:center;background:var(--brand-tint);color:var(--brand-ink);font-size:17px}
.pc-title{font-size:14px;font-weight:700;color:var(--ink);margin:0}
.pc-sub{font-size:12px;color:var(--muted);margin:2px 0 0}
.pc-grid{display:grid;grid-template-columns:1fr;gap:14px}
@media(min-width:900px){.pc-grid{grid-template-columns:1fr 1fr}}
.pc-card{display:flex;flex-direction:column;gap:10px;padding:14px 16px;border:1px solid var(--line);border-radius:12px;background:var(--surface-2)}
.pc-label{font-size:13px;font-weight:600;color:var(--ink);margin:0}
.pc-help{font-size:11.5px;line-height:1.45;color:var(--muted);margin:3px 0 0}
.pc-seg{display:flex;gap:3px;padding:3px;border-radius:10px;background:var(--sunken);border:1px solid var(--line);margin-top:auto}
.pc-seg button{flex:1;display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:34px;padding:0 10px;border:0;border-radius:8px;background:transparent;
  font:inherit;font-size:12.5px;font-weight:600;color:var(--muted);cursor:pointer;transition:background .15s,color .15s,box-shadow .15s}
.pc-seg button:hover{color:var(--ink)}
.pc-seg button:focus-visible{outline:2px solid var(--brand);outline-offset:1px}
.pc-seg button[aria-pressed="true"]{background:var(--brand);color:var(--onbrand);font-weight:700;box-shadow:0 1px 3px rgba(20,21,31,.18)}
.pc-seg button[aria-pressed="true"] i{color:var(--onbrand)}
.pc-seg button[aria-pressed="true"]:hover{color:var(--onbrand)}
.pc-inputs{display:flex;gap:8px;margin-top:auto}
.pc-field{flex:1;display:flex;align-items:center;height:38px;border:1px solid var(--line);border-radius:var(--r-field);background:var(--surface);overflow:hidden;transition:border-color .15s,box-shadow .15s}
.pc-field:focus-within{border-color:var(--brand);box-shadow:0 0 0 3px var(--brand-tint)}
.pc-field input{flex:1;min-width:0;height:100%;border:0;outline:0;background:transparent;padding:0 12px;font:inherit;font-size:13px;color:var(--ink)}
.pc-affix{padding:0 11px;height:100%;display:grid;place-items:center;font-size:12px;font-weight:600;color:var(--muted);background:var(--sunken)}
.pc-affix.pre{border-right:1px solid var(--line)}
.pc-affix.post{border-left:1px solid var(--line)}
`;
