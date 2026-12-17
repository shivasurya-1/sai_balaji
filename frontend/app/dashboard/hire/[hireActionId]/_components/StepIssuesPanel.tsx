"use client";

import { forwardRef } from "react";
import { useT } from "@/hooks/useI18n";
import type { HireProblem } from "./hireProblems";
import { STEPS } from "./_wizardData";

interface StepIssuesPanelProps {
  /** Everything to correct: this step's own checks once the person tried to leave it, and whatever the server would not accept. */
  problems: HireProblem[]
  currentStep: number
  /** True once Next was pressed with problems on the step. */
  isBlocked: boolean
  /** The last save failed as a whole (no connection, the draft is gone), so nothing typed since is stored. */
  saveFailure: string
  onRetry: () => void
  /** Go to the field, on whichever step it is, and put the cursor in it. */
  onGoTo: (problem: HireProblem) => void
}

/**
 * Stays at the top of the step while the person scrolls, so what is wrong is never out of sight. Lists every problem at once; clicking
 * one takes you to that field.
 */
const StepIssuesPanel = forwardRef<HTMLDivElement, StepIssuesPanelProps>(function StepIssuesPanel(props, ref) {
  const t = useT();
  const { problems, currentStep, isBlocked, saveFailure } = props;
  if (problems.length === 0 && !saveFailure) return null;
  const count = problems.length;
  const blockedTitle = count === 1 ? t("1 thing needs fixing before you can continue") : t("{count} things need fixing before you can continue", { count });
  const noticeTitle = count === 1 ? t("1 entry needs correcting") : t("{count} entries need correcting", { count });
  return (
    <div ref={ref} className="hw-issues" role="alert" aria-live="polite">
      {count > 0 && (
        <div className="hw-issue-block is-error">
          <i className="ti ti-alert-circle" aria-hidden="true" />
          <div>
            <strong>{isBlocked ? blockedTitle : noticeTitle}</strong>
            <p>{isBlocked || saveFailure ? t("Click one to go to it.") : t("Everything else is saved. Click one to go to it.")}</p>
            <ul className={isBlocked ? undefined : "is-wide"}>
              {problems.map(problem => (
                <li key={`${problem.field}-${problem.message}`}>
                  <button type="button" onClick={() => props.onGoTo(problem)}>
                    {problem.message}{problem.step !== currentStep && <span className="hw-issue-step">{t("Step {number}: {step}", { number: problem.step + 1, step: t(STEPS[problem.step].label) })}</span>}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
      {saveFailure && (
        <div className="hw-issue-block is-warn">
          <i className="ti ti-cloud-off" aria-hidden="true" />
          <div><strong>{t("Your latest changes are not saved")}</strong><p>{saveFailure}</p></div>
          <button type="button" className="btn btn-ghost btn-sm" onClick={props.onRetry}>{t("Retry")}</button>
        </div>
      )}
    </div>
  );
});

export default StepIssuesPanel;
