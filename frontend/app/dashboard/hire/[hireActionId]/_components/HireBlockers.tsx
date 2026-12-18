"use client";

// The Review step's list of what still stops the hire, grouped by step. Every item goes to its field.

import { useT } from "@/hooks/useI18n";
import type { HireProblem } from "./hireProblems";
import { STEPS } from "./_wizardData";

interface Props {
  problems: HireProblem[];
  onGoTo: (problem: HireProblem) => void;
}

export default function HireBlockers({ problems, onGoTo }: Props) {
  const t = useT();
  const steps = [...new Set(problems.map(problem => problem.step))];
  return (
    <div className="hw-issue-block is-error hw-blockers" role="status">
      <i className="ti ti-alert-circle" aria-hidden="true" />
      <div>
        <strong>{t("Not ready to hire — complete these first")}</strong>
        <p>{t("Click one to go to it.")}</p>
        {steps.map(step => (
          <div key={step} className="hw-blocker-step">
            <h5>{t("Step {number}: {step}", { number: step + 1, step: t(STEPS[step].label) })}</h5>
            <ul>
              {problems.filter(problem => problem.step === step).map(problem => (
                <li key={`${problem.field}-${problem.message}`}><button type="button" onClick={() => onGoTo(problem)}>{problem.message}</button></li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </div>
  );
}
