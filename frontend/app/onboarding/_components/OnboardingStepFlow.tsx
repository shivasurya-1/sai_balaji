"use client";

// A horizontal "flow" of the onboarding steps, shown above the form on every screen size: each step is a circle that
// fills green with a tick once it is saved, joined to the next by a line that turns green too. On phones the step
// sidebar is hidden, so without this the employee saw only "Step 2 of 7" text and no sense of progress. Same lock rule
// as OnboardingSidebar: a step can be opened only once the one before it is saved.

import { useT } from "@/hooks/useI18n";
import type { OnboardingStepDef } from "./OnboardingSidebar";

interface Props {
  steps: OnboardingStepDef[];
  currentStep: number;
  highestSaved: number;
  onStepClick: (index: number) => void;
}

export default function OnboardingStepFlow({ steps, currentStep, highestSaved, onStepClick }: Props) {
  const t = useT();
  return (
    <nav className="obflow" aria-label={t("Step {current} of {total}", { current: currentStep + 1, total: steps.length })}>
      <ol className="obflow-track">
        {steps.map((step, index) => {
          const isDone = index <= highestSaved;
          const isActive = index === currentStep;
          const isReachable = index <= highestSaved + 1;
          const state = isDone ? "done" : isActive ? "on" : "todo";
          return (
            <li key={step.label} className={`obflow-item ${state}${index < highestSaved + 1 ? " linked" : ""}`}>
              <button
                type="button"
                className="obflow-dot"
                onClick={() => { if (isReachable) onStepClick(index); }}
                disabled={!isReachable}
                aria-current={isActive ? "step" : undefined}
                title={t(step.shortLabel)}
              >
                {isDone ? <i className="ti ti-check" aria-hidden="true" /> : index + 1}
                <span className="sr-only">{`${t(step.shortLabel)}: ${isDone ? t("Done") : t("Step {number}", { number: index + 1 })}`}</span>
              </button>
              <span className="obflow-label" aria-hidden="true">{t(step.shortLabel)}</span>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
