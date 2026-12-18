"use client";

import { useT } from "@/hooks/useI18n";

interface AutomaticRulesCardProps {
  autoConfirm: boolean;
  workerLeaveUnpaid: boolean;
  readOnly: boolean;
  onAutoConfirm: (value: boolean) => void;
  onWorkerLeaveUnpaid: (value: boolean) => void;
}

/** The two on/off company rules: automatic confirmation after probation, and workers' leave being loss of pay. */
export default function AutomaticRulesCard({ autoConfirm, workerLeaveUnpaid, readOnly, onAutoConfirm, onWorkerLeaveUnpaid }: AutomaticRulesCardProps) {
  const t = useT();
  return (
    <div className="card" style={{ padding: 20, display: "flex", flexDirection: "column", gap: 12 }}>
      <label style={{ display: "flex", gap: 8, alignItems: "center", fontWeight: 600 }}>
        <input type="checkbox" checked={autoConfirm} disabled={readOnly} onChange={e => onAutoConfirm(e.target.checked)} />
        {t("Confirm employees automatically when probation ends")}
      </label>
      <span style={{ fontSize: 11, color: "var(--on-variant)", marginTop: -8 }}>
        {t("Checked every night. There is no manual confirmation while this is on; Head Office HR is told who was confirmed.")}
      </span>
      <label style={{ display: "flex", gap: 8, alignItems: "center", fontWeight: 600 }}>
        <input type="checkbox" checked={workerLeaveUnpaid} disabled={readOnly} onChange={e => onWorkerLeaveUnpaid(e.target.checked)} />
        {t("Workers' leave is always loss of pay")}
      </label>
      <span style={{ fontSize: 11, color: "var(--on-variant)", marginTop: -8 }}>
        {t("Workers may still apply for leave, but every leave day is counted as loss of pay in payroll.")}
      </span>
    </div>
  );
}
