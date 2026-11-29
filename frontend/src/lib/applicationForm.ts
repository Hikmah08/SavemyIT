/**
 * Pure logic for the application form: merging profile autofill proposals into what
 * the user already entered, and validating values. Kept free of React so it can be
 * unit-tested directly.
 */

export type FormInputType = "text" | "email" | "tel" | "url" | "year" | "date" | "textarea";

export interface FormFieldDefinition {
  field_name: string;
  field_label: string;
  prefilled_value: string;
  source_provenance: string;
  is_required: boolean;
  is_missing: boolean;
  input_type?: FormInputType;
}

export interface AutofillOutcome {
  values: Record<string, string>;
  /** Fields that received a value from the profile. */
  filled: string[];
  /** Fields the user had already filled with something different; left untouched. */
  conflicts: string[];
  /** Required fields still empty because the profile has no information for them. */
  missingRequired: string[];
}

const clean = (v: string | undefined | null) => (v ?? "").trim();

/**
 * Merge profile values into the form. Empty fields are filled. Non-empty fields are
 * never overwritten unless named in `replace`, which records the user's explicit choice.
 */
export function mergeAutofill(
  current: Record<string, string>,
  definitions: FormFieldDefinition[],
  replace: ReadonlySet<string> = new Set()
): AutofillOutcome {
  const values = { ...current };
  const filled: string[] = [];
  const conflicts: string[] = [];
  for (const def of definitions) {
    const proposed = clean(def.prefilled_value);
    const existing = clean(values[def.field_name]);
    if (!proposed) continue;
    if (!existing || replace.has(def.field_name)) {
      if (existing !== proposed) {
        values[def.field_name] = proposed;
        filled.push(def.field_name);
      }
    } else if (existing !== proposed) {
      conflicts.push(def.field_name);
    }
  }
  const missingRequired = definitions
    .filter((d) => d.is_required && !clean(values[d.field_name]))
    .map((d) => d.field_name);
  return { values, filled, conflicts, missingRequired };
}

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const PHONE = /^\+?[0-9 ()-]{7,20}$/;
const URL_RE = /^https?:\/\/\S+\.\S+$/i;

/** Mirrors the backend's validate_form_value so problems are shown before saving. */
export function validateFieldValue(type: FormInputType | undefined, raw: string): string | null {
  const value = clean(raw);
  if (!value) return null;
  if (value.length > 2000) return "Too long (maximum 2000 characters).";
  switch (type) {
    case "email":
      return EMAIL.test(value) ? null : "Enter a valid email address.";
    case "tel":
      return PHONE.test(value) ? null : "Enter a phone number using digits, spaces, +, - or brackets.";
    case "url":
      return URL_RE.test(value) ? null : "Enter a full link starting with http:// or https://.";
    case "year": {
      const year = Number(value);
      return /^\d{4}$/.test(value) && year >= 1950 && year <= new Date().getFullYear() + 10 ? null : "Enter a four-digit year.";
    }
    case "date":
      return /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(value)) ? null : "Enter a date as YYYY-MM-DD.";
    default:
      return null;
  }
}

export function validateForm(values: Record<string, string>, definitions: FormFieldDefinition[]): Record<string, string> {
  const errors: Record<string, string> = {};
  for (const def of definitions) {
    const problem = validateFieldValue(def.input_type, values[def.field_name] ?? "");
    if (problem) errors[def.field_name] = problem;
  }
  return errors;
}

/** Values to persist: trimmed, empty fields dropped (the backend drops them too). */
export function normaliseFormValues(values: Record<string, string>): Record<string, string> {
  return Object.fromEntries(Object.entries(values).map(([k, v]) => [k, clean(v)]).filter(([, v]) => v));
}
