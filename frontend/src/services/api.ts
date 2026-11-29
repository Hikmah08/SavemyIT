import type { FormFieldDefinition } from "../lib/applicationForm";

const API_BASE = (() => {
  const envUrl = process.env.NEXT_PUBLIC_API_URL;
  if (!envUrl) return "http://localhost:8000/api/v1";
  return envUrl.endsWith("/api/v1") ? envUrl : `${envUrl.replace(/\/+$/, "")}/api/v1`;
})();

export interface UserSummary {
  id: string;
  email: string;
  full_name: string;
  display_name?: string | null;
  username?: string | null;
  avatar_url?: string | null;
}

export interface LocationPreference {
  country: string;
  region?: string | null;
  city?: string | null;
}

export interface EducationRecord {
  id: string;
  institution: string;
  course: string;
  level?: string | null;
  degree_type?: string | null;
  graduation_year?: string | null;
  gpa?: string | null;
  is_verified?: boolean;
  provenance?: string;
}

export interface ProfileRecord {
  id?: string;
  user_id?: string;
  full_name?: string;
  headline?: string | null;
  bio?: string | null;
  display_name?: string | null;
  username?: string | null;
  email?: string;
  phone?: string | null;
  nationality?: string | null;
  state_of_origin?: string | null;
  lga_of_origin?: string | null;
  state_of_residence?: string | null;
  education?: EducationRecord[];
  skills: string[];
  skill_records?: SkillRecord[];
  experience?: unknown[];
  projects?: unknown[];
  certifications?: unknown[];
  preferences?: {
    locations?: LocationPreference[];
    preferred_cities?: string[];
    availability_start?: string;
    [key: string]: unknown;
  };
  reusable_vault?: Record<string, unknown>;
  [key: string]: unknown;
}

export interface OpportunityRecord {
  id: string;
  title: string;
  organization: string;
  location: string;
  deadline: string;
  description: string;
  url: string;
  duration?: string | null;
  compensation?: string | null;
  industry?: string;
  category?: string;
  requirements?: string[];
  preferred_skills?: string[];
  eligible_levels?: string[];
  source?: string;
  source_type?: string;
  verified?: boolean;
  discovery_metadata?: {
    availability_status?: string;
    original_post_url?: string;
    verification_status?: string;
    [key: string]: unknown;
  } | null;
}

export interface ApplicationAnswer {
  question: string;
  answer: string;
}

export interface ApplicationRecord {
  id: string;
  opportunity_id: string;
  opportunity_title: string;
  organization: string;
  status: string;
  cover_letter: string;
  answers: ApplicationAnswer[];
  attached_document_ids: string[];
  /** The application form's values (field name -> value). */
  form_fields?: Record<string, string>;
  version: number;
  content_hash?: string | null;
  approved_hash?: string | null;
  approved_at?: string | null;
  is_approved: boolean;
  submission_date?: string | null;
  /** "user_reported_external": the user submitted via the employer; SavemyIT never transmits applications. */
  submission_method?: string | null;
  opportunity_url?: string | null;
  deadline?: string;
}

export type ApplicationUpdatePayload = Partial<
  Pick<ApplicationRecord, "cover_letter" | "answers" | "attached_document_ids" | "status" | "form_fields">
> & { notes?: string };

export const DOCUMENT_TYPES = [
  { value: "cv", label: "CV / Résumé" },
  { value: "transcript", label: "Academic transcript" },
  { value: "certificate", label: "Certificate" },
  { value: "recommendation_letter", label: "Recommendation / SIWES letter" },
  { value: "cover_letter", label: "Cover letter" },
  { value: "other", label: "Other" },
] as const;

export interface DocumentRecord {
  id: string;
  original_filename: string;
  document_type: string;
  file_type?: string;
  file_size: number;
  provenance: string;
  created_at?: string;
}

export interface MatchFactor {
  factor: "skills" | "education" | "location" | "industry";
  weight: number;
  assessed: boolean;
  score: number;
  points: number;
  detail: string;
}

export interface MatchResult {
  overall_match_percentage: number;
  explanation: string;
  skills_match: string[];
  missing_skills: string[];
  warnings?: string[];
  factors?: MatchFactor[];
  data_coverage_percentage?: number;
  eligibility_disclaimer?: string;
}

export interface FormPreparationResult {
  completeness_percentage: number;
  mapped_fields: FormFieldDefinition[];
}

export interface ExtractedCVReview {
  source_document: string;
  raw_text_length: number;
  extracted_data: {
    inferred_name?: string | null;
    email?: string | null;
    phone?: string | null;
    skills_found: string[];
    preview_snippets: string[];
  };
  status: string;
  note: string;
}

export type LocationTree = Record<string, Record<string, string[]>>;

function apiFetch(input: RequestInfo | URL, init: RequestInit = {}) {
  return fetch(input, { ...init, credentials: "include" });
}

/** Error carrying the HTTP status so callers can distinguish 401/404/409 etc. */
export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

async function errorMessage(res: Response, fallback: string): Promise<string> {
  try {
    const body = await res.json();
    const detail = body?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail.length) {
      // FastAPI validation errors: report the first human-readable message.
      const first = detail[0];
      if (first && typeof first.msg === "string") return first.msg.replace(/^Value error, /, "");
    }
  } catch {
    // Non-JSON error body (proxy error page, etc.).
  }
  return `${fallback} (HTTP ${res.status})`;
}

/** Fetch JSON from the API, throwing ApiError for any non-2xx response. */
async function requestJson<T>(path: string, init: RequestInit, fallback: string): Promise<T> {
  let res: Response;
  try {
    res = await apiFetch(`${API_BASE}${path}`, {
      ...init,
      headers: { ...authHeaders(), ...(init.headers as Record<string, string> | undefined) },
    });
  } catch {
    throw new ApiError(`Unable to reach the SavemyIT API at ${API_BASE}. Check your connection and try again.`, 0);
  }
  if (!res.ok) throw new ApiError(await errorMessage(res, fallback), res.status);
  return res.json() as Promise<T>;
}

const jsonBody = (body: unknown): RequestInit => ({
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

let storedToken: string | null = null;
if (typeof window !== "undefined") {
  storedToken = localStorage.getItem("savemyit_token");
}

export function setAuthToken(token: string | null) {
  storedToken = token;
  if (typeof window !== "undefined") {
    if (token) localStorage.setItem("savemyit_token", token);
    else localStorage.removeItem("savemyit_token");
  }
}

export function getAuthToken() {
  if (typeof window !== "undefined" && !storedToken) {
    storedToken = localStorage.getItem("savemyit_token");
  }
  return storedToken;
}

function authHeaders(): Record<string, string> {
  const token = getAuthToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

// Authentication & Password Reset
export async function registerUser(payload: {
  email: string;
  password: string;
  full_name: string;
  display_name?: string;
  username?: string;
}): Promise<{ message: string; user: UserSummary; access_token?: string }> {
  const data = await requestJson<{ message: string; user: UserSummary; access_token?: string }>(
    "/auth/register", { method: "POST", ...jsonBody(payload) }, "Registration failed"
  );
  if (data.access_token) setAuthToken(data.access_token);
  return data;
}

export function requestPasswordReset(email: string): Promise<{ message: string; dev_token?: string }> {
  return requestJson("/auth/password-reset-request", { method: "POST", ...jsonBody({ email }) }, "Password reset request failed");
}

export function confirmPasswordReset(payload: { token: string; new_password: string }) {
  return requestJson<{ message: string }>("/auth/password-reset-confirm", { method: "POST", ...jsonBody(payload) }, "Password reset failed");
}

export async function signInUser(payload: { email_or_username: string; password: string }): Promise<{
  user: UserSummary;
  access_token?: string;
}> {
  const data = await requestJson<{ user: UserSummary; access_token?: string }>(
    "/auth/sign-in", { method: "POST", ...jsonBody(payload) }, "Sign-in failed"
  );
  if (data.access_token) setAuthToken(data.access_token);
  return data;
}

export async function signOutUser() {
  // Send the request while the credential is still attached, then always clear it locally.
  try {
    await requestJson("/auth/sign-out", { method: "POST" }, "Sign-out failed");
  } finally {
    setAuthToken(null);
  }
}

export function fetchCurrentUser(): Promise<UserSummary> {
  return requestJson("/auth/me", {}, "Unauthorized");
}

export function updateAccountSettings(payload: Partial<UserSummary>): Promise<{ user: UserSummary }> {
  return requestJson("/auth/account", { method: "PUT", ...jsonBody(payload) }, "Failed to update account");
}

// Profile
export function fetchProfile(): Promise<ProfileRecord> {
  return requestJson("/profile", {}, "Failed to load profile");
}

export function updateProfile(data: Partial<ProfileRecord>): Promise<ProfileRecord> {
  return requestJson("/profile", { method: "PUT", ...jsonBody(data) }, "Failed to update profile");
}

// Core Skills & Competencies
export interface SkillRecord {
  id: string;
  name: string;
  category: string;
  proficiency: string;
  years_of_experience?: number | null;
  context_description?: string | null;
  supporting_evidence_doc_id?: string | null;
  supporting_evidence_name?: string | null;
  provenance_status: string;
  is_core: boolean;
  created_at?: string;
}

// Social & Professional Profile Intelligence (Issue 7)
export interface SocialProfileLink {
  id: string;
  platform: string;
  url: string;
  username?: string | null;
  display_label?: string | null;
  connection_state: string; // link_added | awaiting_permission | connected | analysis_complete | expired | unavailable | disconnected
  consent_given: boolean;
  consent_given_at?: string | null;
  last_analysed_at?: string | null;
  insights: Record<string, unknown>[];
  added_at: string;
}

export type SocialConnectionState =
  | "link_added"
  | "awaiting_permission"
  | "connected"
  | "analysis_complete"
  | "expired"
  | "unavailable"
  | "disconnected";

export const SOCIAL_PLATFORM_OPTIONS = [
  "LinkedIn", "GitHub", "X", "PersonalWebsite",
  "Behance", "Dribbble", "Kaggle", "GoogleScholar", "ResearchGate", "Other"
] as const;

export function fetchSocialProfiles(): Promise<SocialProfileLink[]> {
  return requestJson("/profile/social-profiles", {}, "Failed to fetch social profiles");
}

export function addSocialProfile(payload: {
  platform: string;
  url: string;
  username?: string;
  display_label?: string;
}): Promise<SocialProfileLink> {
  return requestJson("/profile/social-profiles", { method: "POST", ...jsonBody(payload) }, "Failed to add social profile");
}

export function updateSocialProfile(
  profileId: string,
  updates: { url?: string; username?: string; display_label?: string; connection_state?: string }
): Promise<SocialProfileLink> {
  return requestJson(`/profile/social-profiles/${encodeURIComponent(profileId)}`, { method: "PUT", ...jsonBody(updates) }, "Failed to update social profile");
}

export function deleteSocialProfile(profileId: string): Promise<{ status: string; message: string }> {
  return requestJson(`/profile/social-profiles/${encodeURIComponent(profileId)}`, { method: "DELETE" }, "Failed to delete social profile");
}

export function grantSocialConsent(profileId: string): Promise<{
  status: string;
  connection_state: string;
  message: string;
  next_steps: string[];
}> {
  return requestJson(`/profile/social-profiles/${encodeURIComponent(profileId)}/consent`, { method: "POST" }, "Failed to record consent");
}

export function fetchSkills(): Promise<SkillRecord[]> {
  return requestJson("/profile/skills", {}, "Failed to load skills");
}

export function addSkill(skill: Partial<SkillRecord>): Promise<SkillRecord> {
  return requestJson("/profile/skills", { method: "POST", ...jsonBody(skill) }, "Failed to add skill");
}

export function updateSkill(skillId: string, updates: Partial<SkillRecord>): Promise<SkillRecord> {
  return requestJson(`/profile/skills/${encodeURIComponent(skillId)}`, { method: "PUT", ...jsonBody(updates) }, "Failed to update skill");
}

export function deleteSkill(skillId: string): Promise<{ status: string; message: string }> {
  return requestJson(`/profile/skills/${encodeURIComponent(skillId)}`, { method: "DELETE" }, "Failed to delete skill");
}

// Location dataset
export async function fetchLocationTree(): Promise<LocationTree> {
  try {
    return await requestJson<LocationTree>("/locations/tree", {}, "Failed to load locations");
  } catch {
    return {};
  }
}

// Documents
export function fetchUserDocuments(): Promise<DocumentRecord[]> {
  return requestJson("/documents", {}, "Failed to load documents");
}

export function uploadDocument(file: File, docType: string = "cv"): Promise<DocumentRecord> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("document_type", docType);
  return requestJson("/documents/upload", { method: "POST", body: formData }, "Document upload failed");
}

export function deleteDocument(docId: string): Promise<{ message: string }> {
  return requestJson(`/documents/${encodeURIComponent(docId)}`, { method: "DELETE" }, "Failed to delete document");
}

/** Download a private document through the authenticated endpoint and hand it to the browser. */
export async function downloadDocument(doc: DocumentRecord): Promise<void> {
  let res: Response;
  try {
    res = await apiFetch(`${API_BASE}/documents/${encodeURIComponent(doc.id)}/download`, { headers: authHeaders() });
  } catch {
    throw new ApiError("Unable to reach the SavemyIT API.", 0);
  }
  if (!res.ok) throw new ApiError(await errorMessage(res, "Download failed"), res.status);
  const url = URL.createObjectURL(await res.blob());
  try {
    const link = document.createElement("a");
    link.href = url;
    link.download = doc.original_filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
  } finally {
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}

export function uploadCVFile(file: File): Promise<ExtractedCVReview> {
  const formData = new FormData();
  formData.append("file", file);
  return requestJson("/documents/parse-cv", { method: "POST", body: formData }, "Failed to parse CV");
}

// Opportunities & Matching
export function fetchOpportunities(params?: {
  query?: string;
  location?: string;
  industry?: string;
  category?: string;
  status?: string;
  strict_recency?: boolean;
  sort_by?: string;
  include_live?: boolean;
  include_closed?: boolean;
  include_unverified?: boolean;
  undergraduate_only?: boolean;
  source_type?: string;
}): Promise<OpportunityRecord[]> {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params || {})) {
    if (value === undefined || value === "") continue;
    search.set(key, String(value));
  }
  const qs = search.toString();
  return requestJson(`/opportunities${qs ? `?${qs}` : ""}`, {}, "Search request failed");
}

export function toggleSaveOpportunity(oppId: string): Promise<OpportunityRecord> {
  return requestJson(`/opportunities/${encodeURIComponent(oppId)}/save`, { method: "PUT" }, "Failed to save opportunity");
}

export function fetchOpportunityMatch(oppId: string): Promise<MatchResult> {
  return requestJson(`/matches/${encodeURIComponent(oppId)}`, {}, "Match assessment failed");
}

// Applications & Form Preparation
export function fetchApplications(): Promise<ApplicationRecord[]> {
  return requestJson("/applications", {}, "Failed to load applications");
}

export function prepareFormMapping(opportunityId: string): Promise<FormPreparationResult> {
  return requestJson(`/applications/prepare-form/${encodeURIComponent(opportunityId)}`, {}, "Form preparation failed");
}

/** Proposed form values from the user's saved profile. Nothing is stored until the form is saved. */
export function fetchApplicationAutofill(appId: string): Promise<FormPreparationResult> {
  return requestJson(`/applications/${encodeURIComponent(appId)}/form-autofill`, {}, "Could not load your profile details");
}

export function fetchApplication(appId: string): Promise<ApplicationRecord> {
  return requestJson(`/applications/${encodeURIComponent(appId)}`, {}, "Failed to load application");
}

export function createApplicationFromOpportunity(oppId: string): Promise<ApplicationRecord> {
  return requestJson(`/applications/from-opportunity/${encodeURIComponent(oppId)}`, { method: "POST" }, "Failed to create application draft");
}

export function updateApplication(appId: string, payload: ApplicationUpdatePayload): Promise<ApplicationRecord> {
  return requestJson(`/applications/${encodeURIComponent(appId)}`, { method: "PUT", ...jsonBody(payload) }, "Failed to update application");
}

// Approvals & Submission
/**
 * Approve exactly the content the user reviewed. The backend refuses (HTTP 409) if the
 * stored application no longer matches `contentHash`, e.g. after an edit in another tab.
 */
export function approveApplication(appId: string, contentHash: string) {
  return requestJson<{ message: string; content_hash: string; version: number }>(
    `/approvals/${encodeURIComponent(appId)}/approve`,
    { method: "POST", ...jsonBody({ confirmed: true, content_hash: contentHash }) },
    "Approval failed"
  );
}

/** Records that the user submitted the approved version on the employer's own site. Nothing is sent to the employer. */
export function recordExternalSubmission(appId: string) {
  return requestJson<{ message: string; external_application_url?: string | null }>(
    `/approvals/${encodeURIComponent(appId)}/submit`, { method: "POST" }, "Submission blocked"
  );
}

// Deterministic CV assistance (no external AI provider is used)
export async function fetchAIStatus() {
  try {
    return await requestJson<{ is_configured: boolean; provider: string }>("/cv/status", {}, "Status unavailable");
  } catch {
    return { is_configured: false, provider: "Deterministic Rules Engine" };
  }
}

export function generateAISummary(tone: string = "balanced") {
  return requestJson("/cv/generate-summary", { method: "POST", ...jsonBody({ tone }) }, "Failed to generate summary");
}

export function tailorCVForOpportunity(opportunityId: string) {
  return requestJson(`/cv/tailor-cv/${encodeURIComponent(opportunityId)}`, { method: "POST" }, "Failed to tailor CV for opportunity");
}

export function suggestQuestionAnswer(question: string, opportunityId?: string) {
  return requestJson("/cv/suggest-answer", { method: "POST", ...jsonBody({ question, opportunity_id: opportunityId }) }, "Failed to suggest question answer");
}
