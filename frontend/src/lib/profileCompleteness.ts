import type { ProfileRecord, SkillRecord } from "../services/api";

export interface CompletenessResult {
  percentage: number;
  missing: string[];
}

/** Share of the profile sections used by matching and form preparation that the user has filled in. */
export function computeProfileCompleteness(profile: ProfileRecord | null, skills: SkillRecord[]): CompletenessResult {
  if (!profile) return { percentage: 0, missing: [] };
  const checks: Array<[string, boolean]> = [
    ["Phone number", Boolean(profile.phone)],
    ["Nationality", Boolean(profile.nationality)],
    ["State of residence", Boolean(profile.state_of_residence)],
    ["Education", Boolean(profile.education?.length)],
    ["Skills", Boolean(profile.skills?.length || skills.length)],
    ["Preferred locations", Boolean(profile.preferences?.locations?.length || profile.preferences?.preferred_cities?.length)],
    ["Availability date", Boolean(profile.preferences?.availability_start)],
  ];
  const done = checks.filter(([, ok]) => ok).length;
  return {
    percentage: Math.round((done / checks.length) * 100),
    missing: checks.filter(([, ok]) => !ok).map(([label]) => label),
  };
}
