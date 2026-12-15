// Styles for Settings > Employee ID, on the AIRA tokens (Tailwind 2 here does not build arbitrary-value classes).
export const EMPLOYEE_ID_CSS = `
.eid-title{margin:0;font-size:14px;font-weight:700;color:var(--ink)}
.eid-sub{margin:4px 0 16px;font-size:12px;color:var(--muted)}
.eid-rows{display:flex;flex-direction:column;gap:12px}
.eid-row{border:1px solid var(--line);border-radius:12px;padding:14px 16px;background:var(--surface-2)}
.eid-row-head{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:12px}
.eid-badge{font-size:11.5px;font-weight:700;padding:3px 10px;border-radius:999px}
.eid-employee{background:var(--brand-tint);color:var(--brand-ink)}
.eid-worker{background:var(--info-bg);color:var(--info)}
.eid-temporary{background:var(--warn-bg);color:var(--warn)}
.eid-rule{font-size:12px;color:var(--muted)}
.eid-fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;align-items:start}
.eid-fields .field-group{display:flex;flex-direction:column;gap:6px;margin:0}
.eid-example{display:flex;flex-direction:column;gap:6px}
.eid-example code{display:inline-flex;align-items:center;height:38px;padding:0 12px;border-radius:var(--r-field);border:1px dashed var(--line);
  background:var(--surface);font-family:ui-monospace,Consolas,monospace;font-size:14px;font-weight:700;color:var(--ink);letter-spacing:.5px}
.eid-example code.eid-next{border-style:solid;border-color:var(--brand-tint);color:var(--brand-ink)}
.eid-types{display:flex;flex-direction:column;gap:8px}
.eid-type-row{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:8px 0;border-bottom:1px solid var(--line-soft);flex-wrap:wrap}
.eid-type-row:last-child{border-bottom:0}
.eid-type-name{font-size:13px;font-weight:600;color:var(--ink)}
.eid-seg{display:flex;gap:3px;padding:3px;border-radius:10px;background:var(--sunken);border:1px solid var(--line)}
.eid-seg button{min-height:30px;padding:0 14px;border:0;border-radius:8px;background:transparent;font:inherit;font-size:12.5px;font-weight:600;color:var(--muted);cursor:pointer}
.eid-seg button[aria-pressed="true"]{background:var(--brand);color:var(--onbrand)}
.eid-seg button:disabled{cursor:default}
`;
