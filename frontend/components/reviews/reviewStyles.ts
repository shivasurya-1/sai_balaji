// Styles for the Review Case screens (components/reviews). Colours only from the design tokens (app/aira-theme.css), so dark
// mode and the theme picker carry over. Injected once per page with <ReviewStyles />.

export const REVIEW_CSS = `
.rv-grid{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:18px;align-items:start}
@media (max-width:1100px){.rv-grid{grid-template-columns:minmax(0,1fr)}}
.rv-card{background:var(--surface);border:1px solid var(--line);border-radius:var(--r-card);padding:18px 20px}
.rv-card + .rv-card{margin-top:16px}
.rv-card-title{display:flex;align-items:center;gap:8px;font-size:14px;font-weight:700;color:var(--ink);margin:0 0 4px}
.rv-card-sub{font-size:12.5px;color:var(--muted);margin:0 0 14px}
.rv-muted{color:var(--muted);font-size:12.5px}

/* Header strip: who is reviewed */
.rv-who{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.rv-avatar{width:44px;height:44px;border-radius:50%;display:grid;place-items:center;font-weight:800;font-size:15px;color:var(--brand-ink);
  background:linear-gradient(145deg,var(--brand-tint),color-mix(in srgb,var(--brand-tint) 40%,var(--surface)))}
.rv-chip{display:inline-flex;align-items:center;gap:6px;padding:3px 10px;border-radius:999px;font-size:11.5px;font-weight:650;
  background:var(--sunken);color:var(--ink-2);border:1px solid var(--line)}
.rv-chip.ok{background:var(--ok-bg);color:var(--ok);border-color:transparent}
.rv-chip.warn{background:var(--warn-bg);color:var(--warn);border-color:transparent}
.rv-chip.crit{background:var(--crit-bg);color:var(--crit);border-color:transparent}
.rv-chip.brand{background:var(--brand-tint);color:var(--brand-ink);border-color:transparent}

/* Step tracker */
.rv-track{display:flex;align-items:stretch;gap:0;overflow-x:auto;padding:4px 2px 8px}
.rv-node{position:relative;flex:1 0 140px;min-width:140px;padding:40px 12px 4px 6px}
/* The line joins this dot to the next one, above the labels (never through them). */
.rv-node::after{content:"";position:absolute;top:17px;left:36px;right:2px;height:2px;border-radius:2px;background:var(--line)}
.rv-node:last-child::after{display:none}
.rv-node.done::after{background:linear-gradient(90deg,var(--ok),color-mix(in srgb,var(--ok) 40%,var(--line)))}
.rv-dot{position:absolute;left:6px;top:4px;width:28px;height:28px;border-radius:50%;display:grid;place-items:center;font-size:14px;z-index:1;
  background:var(--surface);border:2px solid var(--line);color:var(--faint)}
.rv-node.done .rv-dot{background:var(--ok);border-color:var(--ok);color:#fff}
.rv-node.waiting .rv-dot{border-color:var(--warn);color:var(--warn);box-shadow:0 0 0 4px var(--warn-bg)}
.rv-node.overdue .rv-dot{border-color:var(--crit);color:var(--crit);box-shadow:0 0 0 4px var(--crit-bg)}
.rv-node.current .rv-dot{background:linear-gradient(135deg,#0070F2,#5D36FF 55%,#B84CF0);border-color:transparent;color:#fff;
  box-shadow:0 4px 12px -2px rgba(93,54,255,.5)}
.rv-node-name{font-size:12.5px;font-weight:700;color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rv-node-sub{font-size:11.5px;color:var(--muted);margin-top:2px}

/* Inputs */
.rv-input{border:1px solid var(--line);border-radius:12px;padding:12px 14px;background:var(--surface-2)}
.rv-input + .rv-input{margin-top:10px}
.rv-input-head{display:flex;justify-content:space-between;gap:10px;align-items:center;margin-bottom:6px}
.rv-input-who{font-size:13px;font-weight:700;color:var(--ink)}
.rv-qa{margin:8px 0 0;font-size:12.5px}
.rv-qa dt{color:var(--muted);font-weight:600}
.rv-qa dd{margin:2px 0 8px;color:var(--ink-2);white-space:pre-wrap}

/* Rating picker */
.rv-rating{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px}
@media (max-width:640px){.rv-rating{grid-template-columns:repeat(5,minmax(44px,1fr))}.rv-rating small{display:none}}
.rv-rate{display:flex;flex-direction:column;align-items:center;gap:3px;padding:10px 6px;border-radius:12px;cursor:pointer;
  border:1.5px solid var(--line);background:var(--surface);color:var(--ink-2);transition:border-color .15s,background .15s,transform .15s}
.rv-rate b{font-size:17px}
.rv-rate small{font-size:10.5px;line-height:1.2;text-align:center;color:var(--muted)}
.rv-rate:hover{border-color:color-mix(in srgb,var(--brand) 45%,var(--line));transform:translateY(-1px)}
.rv-rate.on{border-color:var(--brand);background:var(--brand-tint);color:var(--brand-ink)}
.rv-rate.on small{color:var(--brand-ink)}
.rv-rate:disabled{cursor:default;transform:none}

/* Guided "what next?" card */
.rv-next{border:1.5px solid color-mix(in srgb,var(--brand) 35%,var(--line));border-radius:var(--r-card);padding:20px 22px;
  background:linear-gradient(180deg,color-mix(in srgb,var(--brand-tint) 55%,var(--surface)),var(--surface) 140px)}
.rv-next h3{margin:0;font-size:16px;font-weight:800;color:var(--ink)}
.rv-q{margin-top:16px}
.rv-q-label{font-size:12px;font-weight:700;letter-spacing:.02em;color:var(--ink-2);margin-bottom:8px;display:flex;gap:8px;align-items:center}
.rv-q-label .n{width:20px;height:20px;border-radius:50%;display:grid;place-items:center;font-size:11px;color:#fff;
  background:linear-gradient(135deg,#0070F2,#5D36FF 55%,#B84CF0)}
.rv-choice-row{display:flex;flex-wrap:wrap;gap:8px}
.rv-pick{display:flex;align-items:center;gap:10px;padding:9px 12px;border-radius:12px;border:1.5px solid var(--line);background:var(--surface);
  cursor:pointer;text-align:left;min-width:200px;flex:1 1 200px;transition:border-color .15s,background .15s}
.rv-pick:hover{border-color:color-mix(in srgb,var(--brand) 40%,var(--line))}
.rv-pick.on{border-color:var(--brand);background:var(--brand-tint)}
.rv-pick-name{font-size:13px;font-weight:700;color:var(--ink)}
.rv-pick-role{font-size:11.5px;color:var(--muted)}
.rv-pill{padding:7px 14px;border-radius:999px;border:1.5px solid var(--line);background:var(--surface);font-size:12.5px;font-weight:650;
  color:var(--ink-2);cursor:pointer}
.rv-pill.on{border-color:var(--brand);background:var(--brand-tint);color:var(--brand-ink)}
.rv-tick{display:flex;align-items:flex-start;gap:10px;padding:9px 12px;border:1px solid var(--line);border-radius:10px;background:var(--surface);cursor:pointer}
.rv-tick + .rv-tick{margin-top:8px}
.rv-summary{margin-top:18px;padding:11px 14px;border-radius:10px;background:var(--sunken);font-size:13px;color:var(--ink-2)}
.rv-actions{display:flex;justify-content:flex-end;gap:10px;margin-top:16px;flex-wrap:wrap}

/* Tasks */
.rv-task{display:flex;align-items:center;gap:12px;padding:12px 14px;border:1px solid var(--line);border-radius:12px;background:var(--surface);
  text-decoration:none;color:inherit;transition:border-color .15s,box-shadow .15s}
.rv-task + .rv-task{margin-top:8px}
.rv-task:hover{border-color:color-mix(in srgb,var(--brand) 40%,var(--line));box-shadow:0 6px 18px -10px rgba(93,54,255,.35)}
.rv-task-icon{width:36px;height:36px;border-radius:10px;display:grid;place-items:center;font-size:18px;flex:none;
  background:var(--brand-tint);color:var(--brand-ink)}
.rv-task-icon.overdue{background:var(--crit-bg);color:var(--crit)}
.rv-timeline{list-style:none;margin:0;padding:0}
.rv-timeline li{position:relative;padding:0 0 12px 18px;font-size:12.5px;color:var(--ink-2)}
.rv-timeline li::before{content:"";position:absolute;left:3px;top:5px;width:7px;height:7px;border-radius:50%;background:var(--brand)}
.rv-timeline li::after{content:"";position:absolute;left:6px;top:14px;bottom:0;width:1px;background:var(--line)}
.rv-timeline li:last-child::after{display:none}
`;
