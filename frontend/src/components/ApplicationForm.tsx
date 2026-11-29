"use client";

import { useRef, useState } from "react";
import { Copy, ExternalLink, Wand2 } from "lucide-react";
import { Badge } from "./Badge";
import {
  type FormFieldDefinition,
  mergeAutofill,
  validateFieldValue,
} from "../lib/applicationForm";

interface ApplicationFormProps {
  definitions: FormFieldDefinition[] | null;
  definitionsError: string | null;
  values: Record<string, string>;
  readOnly: boolean;
  employerUrl?: string | null;
  /** Fetches fresh profile-based proposals (the profile may have changed since the page loaded). */
  loadProposals: () => Promise<FormFieldDefinition[]>;
  onChange: (values: Record<string, string>) => void;
}

interface Summary {
  filled: string[];
  conflicts: string[];
  missingRequired: string[];
  proposals: FormFieldDefinition[];
}

const INPUT_TYPES: Record<string, string> = { email: "email", tel: "tel", url: "url", date: "date", year: "text" };

/**
 * SavemyIT's own copy of the application form. "Autofill" fills empty fields from the
 * saved profile, never overwrites what the user typed unless they choose to, and
 * reports what it could not fill. Employer websites are not filled by this.
 */
export default function ApplicationForm({
  definitions, definitionsError, values, readOnly, employerUrl, loadProposals, onChange,
}: ApplicationFormProps) {
  const [filling, setFilling] = useState(false);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [fillError, setFillError] = useState<string | null>(null);
  const [filledFrom, setFilledFrom] = useState<Record<string, string>>({});
  const [copied, setCopied] = useState<string | null>(null);
  // Synchronous guard: state updates land on the next render, so a fast double-click
  // would otherwise start two requests.
  const inFlight = useRef(false);

  const label = (name: string) => definitions?.find((d) => d.field_name === name)?.field_label ?? name;

  const runAutofill = async (replace: ReadonlySet<string> = new Set(), reuse?: FormFieldDefinition[]) => {
    if (inFlight.current) return; // ignore repeated clicks while a request is in flight
    inFlight.current = true;
    setFilling(true);
    setFillError(null);
    try {
      const proposals = reuse ?? (await loadProposals());
      const outcome = mergeAutofill(values, proposals, replace);
      onChange(outcome.values);
      setFilledFrom((prev) => {
        const next = { ...prev };
        for (const name of outcome.filled) {
          next[name] = proposals.find((p) => p.field_name === name)?.source_provenance ?? "Profile";
        }
        return next;
      });
      setSummary({ ...outcome, proposals });
    } catch (err) {
      setFillError(err instanceof Error ? err.message : "Autofill failed. Your entries were not changed.");
    } finally {
      inFlight.current = false;
      setFilling(false);
    }
  };

  const copy = async (name: string) => {
    try {
      await navigator.clipboard.writeText(values[name] ?? "");
      setCopied(name);
      setTimeout(() => setCopied((c) => (c === name ? null : c)), 1500);
    } catch {
      setFillError("Copying is blocked by your browser. Select the text and copy it manually.");
    }
  };

  if (definitionsError) {
    return <p role="alert" className="text-xs text-danger">{definitionsError}</p>;
  }
  if (!definitions) {
    return <p role="status" className="text-xs text-muted">Loading application form…</p>;
  }

  const requiredTotal = definitions.filter((d) => d.is_required).length;
  const requiredDone = definitions.filter((d) => d.is_required && (values[d.field_name] ?? "").trim()).length;

  return (
    <section aria-labelledby="application-form-heading" className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <h3 id="application-form-heading" className="text-sm font-bold uppercase tracking-wider">Application Form</h3>
          <p className="text-xs text-muted mt-0.5">
            {requiredDone} of {requiredTotal} required fields filled. Autofill only fills empty fields from your saved profile; your own entries are kept.
          </p>
        </div>
        {!readOnly && (
          <button
            type="button"
            onClick={() => void runAutofill()}
            disabled={filling}
            aria-busy={filling}
            className="inline-flex min-h-10 shrink-0 items-center justify-center gap-2 rounded-lg bg-accent px-4 py-2 text-xs font-semibold text-on-accent hover:bg-accent-hover disabled:opacity-60 transition"
          >
            <Wand2 size={14} aria-hidden="true" />
            {filling ? "Filling from profile…" : "Autofill from my profile"}
          </button>
        )}
      </div>

      <p className="text-[11px] text-muted bg-surface-inset border border-ui-border rounded-lg p-3 leading-relaxed">
        This fills SavemyIT&apos;s copy of your application. Employer websites cannot be filled automatically from here;
        use <strong>Copy</strong> beside each field to paste it into the employer&apos;s form.
        {employerUrl && (
          <>
            {" "}
            <a href={employerUrl} target="_blank" rel="noopener noreferrer" className="touch-target inline-flex items-center gap-1 font-semibold text-accent-text hover:underline">
              Open employer application page <ExternalLink size={11} aria-hidden="true" />
            </a>
          </>
        )}
      </p>

      {fillError && <p role="alert" className="text-xs text-danger bg-danger-soft border border-danger/30 rounded-lg p-3">{fillError}</p>}

      {summary && (
        <div role="status" className="text-xs rounded-lg border border-ui-border bg-surface-inset p-3 space-y-2">
          <p className="font-semibold">
            {summary.filled.length
              ? `Filled ${summary.filled.length} field${summary.filled.length === 1 ? "" : "s"} from your profile. Review them before saving.`
              : "No empty fields could be filled from your profile."}
          </p>
          {summary.conflicts.length > 0 && (
            <div className="space-y-1.5">
              <p className="text-muted">
                Kept your own entries for {summary.conflicts.map(label).join(", ")} (your profile has a different value).
              </p>
              {!readOnly && (
                <button
                  type="button"
                  onClick={() => void runAutofill(new Set(summary.conflicts), summary.proposals)}
                  className="inline-flex min-h-8 items-center rounded-md border border-ui-border bg-surface px-2.5 text-xs font-semibold hover:border-accent/60"
                >
                  Replace {summary.conflicts.length === 1 ? "it" : "them"} with profile values
                </button>
              )}
            </div>
          )}
          {summary.missingRequired.length > 0 && (
            <p className="text-danger">
              Your profile has no information for: {summary.missingRequired.map(label).join(", ")}. Enter them below or add them to your profile.
            </p>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {definitions.map((def) => {
          const id = `form-field-${def.field_name}`;
          const value = values[def.field_name] ?? "";
          const error = validateFieldValue(def.input_type, value);
          const missing = def.is_required && !value.trim();
          const hintId = `${id}-hint`;
          const common = {
            id,
            value,
            readOnly,
            "aria-invalid": Boolean(error) || undefined,
            "aria-required": def.is_required || undefined,
            "aria-describedby": hintId,
            onChange: (e: { target: { value: string } }) => onChange({ ...values, [def.field_name]: e.target.value }),
            className: `w-full rounded-lg border bg-surface px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-accent ${
              error ? "border-danger" : missing ? "border-warning" : "border-ui-border"
            }`,
          };
          return (
            <div key={def.field_name} className={`min-w-0 ${def.input_type === "textarea" ? "md:col-span-2" : ""}`}>
              <div className="flex items-center justify-between gap-2 mb-1">
                <label htmlFor={id} className="text-xs font-semibold">
                  {def.field_label}
                  {def.is_required && <span className="text-danger" aria-hidden="true"> *</span>}
                </label>
                {value.trim() && (
                  <button
                    type="button"
                    onClick={() => void copy(def.field_name)}
                    aria-label={`Copy ${def.field_label}`}
                    className="inline-flex min-h-8 items-center gap-1 rounded-md px-2 text-[11px] font-medium text-muted hover:text-accent-text"
                  >
                    <Copy size={12} aria-hidden="true" /> {copied === def.field_name ? "Copied" : "Copy"}
                  </button>
                )}
              </div>
              {def.input_type === "textarea" ? (
                <textarea rows={3} {...common} />
              ) : (
                <input
                  type={INPUT_TYPES[def.input_type ?? "text"] ?? "text"}
                  inputMode={def.input_type === "year" ? "numeric" : undefined}
                  autoComplete="off"
                  {...common}
                />
              )}
              <p id={hintId} className="mt-1 text-[11px] min-h-4">
                {error ? (
                  <span className="text-danger">{error}</span>
                ) : missing ? (
                  <span className="text-warning">Required. Not in your profile yet.</span>
                ) : filledFrom[def.field_name] ? (
                  <Badge tone="info">From profile · {filledFrom[def.field_name]}</Badge>
                ) : null}
              </p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
