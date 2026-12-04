"use client";

import type { MatchResult } from "../services/api";
import { Badge, ChipButton } from "./Badge";

const FACTOR_LABELS: Record<string, string> = {
  skills: "Skills",
  education: "Education",
  location: "Location",
  industry: "Industry",
};

interface MatchAssessmentProps {
  match: MatchResult | null;
  loading: boolean;
  onAddSkill: (skill: string) => void;
}

/** Explainable fit estimate: every percentage point is traceable to a listed factor. */
export default function MatchAssessment({ match, loading, onAddSkill }: MatchAssessmentProps) {
  if (loading) {
    return <p role="status" className="text-xs text-muted">Evaluating fit against this listing…</p>;
  }
  if (!match) {
    return (
      <p role="alert" className="text-xs text-muted">
        The fit assessment is unavailable for this listing right now. You can still review the original listing.
      </p>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-baseline gap-3">
        <div className="text-3xl font-extrabold text-accent-text">{match.overall_match_percentage}%</div>
        <span className="text-xs text-muted font-medium">Estimated fit</span>
      </div>
      {typeof match.data_coverage_percentage === "number" && (
        <p className="text-[11px] text-muted">
          {match.data_coverage_percentage}% of this score is based on information present in both your profile and the listing.
          Factors without data are scored neutral (50%).
        </p>
      )}

      {match.factors?.length ? (
        <ul className="space-y-2" aria-label="Score breakdown">
          {match.factors.map((factor) => (
            <li key={factor.factor} className="text-xs border border-ui-border rounded-lg p-2.5 bg-surface-inset">
              <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1 font-semibold">
                <span>{FACTOR_LABELS[factor.factor] ?? factor.factor}</span>
                <span>
                  {factor.points.toFixed(1)} / {factor.weight}
                  {!factor.assessed && <Badge tone="outline" className="ml-1.5">not assessable</Badge>}
                </span>
              </div>
              <p className="text-muted mt-1 leading-relaxed">{factor.detail}</p>
            </li>
          ))}
        </ul>
      ) : (
        <div className="text-xs text-muted bg-surface-inset p-3 rounded-lg border border-ui-border leading-relaxed">{match.explanation}</div>
      )}

      {match.skills_match?.length ? (
        <div>
          <p className="text-xs font-semibold mb-1.5">Matching skills</p>
          <div className="flex flex-wrap gap-1">
            {match.skills_match.map((s) => (
              <Badge key={s} tone="success">&#10003; {s}</Badge>
            ))}
          </div>
        </div>
      ) : null}

      {match.missing_skills?.length ? (
        <div>
          <p className="text-xs font-semibold text-danger mb-1.5">Skills listed by the source but not in your profile</p>
          <div className="flex flex-wrap gap-1.5">
            {match.missing_skills.map((s) => (
              <ChipButton key={s} tone="danger" onClick={() => onAddSkill(s)} ariaLabel={`Add ${s} to your profile`}>+ {s}</ChipButton>
            ))}
          </div>
          <p className="text-[11px] text-muted mt-1.5">Only add a skill you genuinely have. It is saved as self-reported.</p>
        </div>
      ) : null}

      {match.warnings?.length ? (
        <ul className="text-[11px] text-warning bg-warning-soft rounded-lg p-2.5 space-y-1">
          {match.warnings.map((w) => <li key={w}>{w}</li>)}
        </ul>
      ) : null}

      <p className="text-[11px] text-muted border-t border-ui-border pt-3">
        {match.eligibility_disclaimer ?? "This estimate does not confirm eligibility. Only the employer can confirm eligibility."}
      </p>
    </div>
  );
}
