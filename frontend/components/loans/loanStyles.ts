// Styles shared by the Loans & Advances screens, on the AIRA tokens (Tailwind 2 here does not build arbitrary-value classes).
export const LOAN_CSS = `
.ln-cols{display:grid;grid-template-columns:1fr;gap:16px;align-items:start}
@media(min-width:1080px){.ln-cols{grid-template-columns:minmax(0,1fr) minmax(0,1.05fr)}.ln-sticky{position:sticky;top:84px}}
.ln-card{background:var(--surface);border:1px solid var(--line);border-radius:var(--r-card);padding:18px 20px}
.ln-card+.ln-card{margin-top:14px}
.ln-title{margin:0;font-size:14px;font-weight:700;color:var(--ink)}
.ln-sub{margin:3px 0 14px;font-size:12px;color:var(--muted)}
.ln-two{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}
.ln-two+.ln-two,.ln-block{margin-top:14px}
.ln-hint{display:block;margin-top:5px;font-size:11.5px;color:var(--muted)}
.ln-seg{display:flex;gap:3px;padding:3px;border-radius:10px;background:var(--sunken);border:1px solid var(--line)}
.ln-seg button{flex:1;white-space:nowrap;min-height:34px;padding:0 12px;border:0;border-radius:8px;background:transparent;font:inherit;font-size:12.5px;font-weight:600;color:var(--muted);cursor:pointer}
.ln-seg button:hover{color:var(--ink)}
.ln-seg button:focus-visible{outline:2px solid var(--brand);outline-offset:1px}
.ln-seg button[aria-pressed="true"]{background:var(--brand);color:var(--onbrand)}
.ln-facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px}
.ln-fact{padding:11px 13px;border:1px solid var(--line);border-radius:12px;background:var(--surface-2)}
.ln-fact span{display:block;font-size:11px;font-weight:600;color:var(--muted)}
.ln-fact b{display:block;margin-top:3px;font-size:16px;color:var(--ink);font-variant-numeric:tabular-nums}
.ln-fact small{display:block;margin-top:2px;font-size:11px;color:var(--muted)}
.ln-fact.is-brand b{color:var(--brand-ink)}
.ln-fact.is-ok b{color:var(--ok)}
.ln-bar{height:8px;border-radius:999px;background:var(--sunken);overflow:hidden;margin:14px 0 6px}
.ln-bar i{display:block;height:100%;border-radius:999px;background:var(--ok)}
.ln-note{padding:10px 13px;border-radius:10px;background:var(--brand-tint);color:var(--brand-ink);font-size:12.5px;line-height:1.5}
.ln-note.is-warn{background:var(--warn-bg);color:var(--warn)}
.ln-empty{padding:34px 18px;text-align:center;border:1px dashed var(--line);border-radius:12px;color:var(--muted);font-size:13px}
.ln-empty i{display:block;margin-bottom:8px;font-size:28px;color:var(--faint)}
.ln-scroll{overflow-x:auto}
.ln-num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.ln-muted{font-size:11.5px;color:var(--muted)}
.ln-void td{color:var(--faint);text-decoration:line-through}
.ln-void td .badge,.ln-void td .ln-muted{text-decoration:none;display:inline-block}
.ln-link{margin-top:5px;padding:0;border:0;background:none;font:inherit;font-size:12px;font-weight:600;color:var(--brand-ink);cursor:pointer;text-decoration:underline}
.ln-compare{border:1px solid var(--line);border-radius:12px;overflow:hidden;font-size:12.5px}
.ln-compare>div{display:grid;grid-template-columns:1.3fr 1fr 1fr;gap:10px;padding:8px 14px;border-top:1px solid var(--line-soft);color:var(--muted);font-variant-numeric:tabular-nums}
.ln-compare>div:first-child{border-top:0;background:var(--sunken);font-size:11px;font-weight:700}
.ln-compare>div>:nth-child(n+2){text-align:right}
.ln-compare b{color:var(--ink);font-weight:600}
.ln-compare .is-changed b{color:var(--brand-ink);font-weight:800}
.ln-plan{margin-top:12px}
.ln-plan summary{margin-bottom:8px;font-size:12.5px;font-weight:700;color:var(--ink);cursor:pointer}
.modal .btn:disabled{opacity:.45;cursor:not-allowed}
.ln-actions{display:flex;gap:8px;flex-wrap:wrap}
.ln-file{display:flex;align-items:center;gap:10px;padding:12px;border:1px dashed var(--line);border-radius:10px;background:var(--surface-2);font-size:12.5px;color:var(--muted);cursor:pointer}
.ln-file:focus-within{border-color:var(--brand)}
.ln-file input{position:absolute;opacity:0;width:1px;height:1px}
.ln-file b{color:var(--ink)}
`;
