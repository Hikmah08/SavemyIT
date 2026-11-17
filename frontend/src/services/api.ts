const API_BASE = (() => {
  const envUrl = process.env.NEXT_PUBLIC_API_URL;
  if (!envUrl) return "http://localhost:8000/api/v1";
  return envUrl.endsWith("/api/v1") ? envUrl : `${envUrl.replace(/\/+$/, "")}/api/v1`;
})();

function apiFetch(input: RequestInfo | URL, init: RequestInit = {}) {
  return fetch(input, { ...init, credentials: "include" });
}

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
export async function registerUser(payload: any) {
  const res = await apiFetch(`${API_BASE}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Registration failed");
  }
  return res.json();
}

export async function verifyEmail(token: string) {
  const res = await apiFetch(`${API_BASE}/auth/verify-email`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token }),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Verification failed");
  }
  const data = await res.json();
  if (data.access_token) {
    setAuthToken(data.access_token);
  }
  return data;
}

export async function requestPasswordReset(email: string) {
  const res = await apiFetch(`${API_BASE}/auth/password-reset-request`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Password reset request failed");
  }
  return res.json();
}

export async function confirmPasswordReset(payload: { token: string; new_password: string }) {
  const res = await apiFetch(`${API_BASE}/auth/password-reset-confirm`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Password reset failed");
  }
  return res.json();
}

export async function signInUser(payload: any) {
  try {
    const res = await apiFetch(`${API_BASE}/auth/sign-in`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      let errorMsg = "Sign-in failed";
      try {
        const err = await res.json();
        errorMsg = err.detail || errorMsg;
      } catch {
        errorMsg = `Server error (${res.status}): ${res.statusText}`;
      }
      throw new Error(errorMsg);
    }
    const data = await res.json();
    if (data.access_token) {
      setAuthToken(data.access_token);
    }
    return data;
  } catch (err: any) {
    if (err.message && err.message.includes("Failed to fetch")) {
      throw new Error("Unable to connect to the SavemyIT API server. Please ensure the backend is running at http://localhost:8000.");
    }
    throw err;
  }
}

export async function signOutUser() {
  setAuthToken(null);
  await apiFetch(`${API_BASE}/auth/sign-out`, { method: "POST" });
}

export async function fetchCurrentUser() {
  const res = await apiFetch(`${API_BASE}/auth/me`, {
    headers: { ...authHeaders() },
  });
  if (!res.ok) throw new Error("Unauthorized");
  return res.json();
}

export async function updateAccountSettings(payload: any) {
  const res = await apiFetch(`${API_BASE}/auth/account`, {
    method: "PUT",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Failed to update account");
  }
  return res.json();
}

// Profile
export async function fetchProfile() {
  const res = await apiFetch(`${API_BASE}/profile`, {
    headers: { ...authHeaders() },
  });
  if (!res.ok) throw new Error("Failed to load profile");
  return res.json();
}

export async function updateProfile(data: any) {
  const res = await apiFetch(`${API_BASE}/profile`, {
    method: "PUT",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error("Failed to update profile");
  return res.json();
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

export async function fetchSocialProfiles(): Promise<SocialProfileLink[]> {
  const res = await apiFetch(`${API_BASE}/profile/social-profiles`, {
    headers: { ...authHeaders() },
  });
  if (!res.ok) throw new Error("Failed to fetch social profiles");
  return res.json();
}

export async function addSocialProfile(payload: {
  platform: string;
  url: string;
  username?: string;
  display_label?: string;
}): Promise<SocialProfileLink> {
  const res = await apiFetch(`${API_BASE}/profile/social-profiles`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to add social profile");
  }
  return res.json();
}

export async function updateSocialProfile(
  profileId: string,
  updates: { url?: string; username?: string; display_label?: string; connection_state?: string }
): Promise<SocialProfileLink> {
  const res = await apiFetch(`${API_BASE}/profile/social-profiles/${profileId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify(updates),
  });
  if (!res.ok) throw new Error("Failed to update social profile");
  return res.json();
}

export async function deleteSocialProfile(profileId: string): Promise<{ status: string; message: string }> {
  const res = await apiFetch(`${API_BASE}/profile/social-profiles/${profileId}`, {
    method: "DELETE",
    headers: { ...authHeaders() },
  });
  if (!res.ok) throw new Error("Failed to delete social profile");
  return res.json();
}

export async function grantSocialConsent(profileId: string): Promise<{
  status: string;
  connection_state: string;
  message: string;
  next_steps: string[];
}> {
  const res = await apiFetch(`${API_BASE}/profile/social-profiles/${profileId}/consent`, {
    method: "POST",
    headers: { ...authHeaders() },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to record consent");
  }
  return res.json();
}

export async function fetchSkills(): Promise<SkillRecord[]> {
  const res = await apiFetch(`${API_BASE}/profile/skills`, {
    headers: { ...authHeaders() },
  });
  if (!res.ok) throw new Error("Failed to load skills");
  return res.json();
}

export async function addSkill(skill: Partial<SkillRecord>): Promise<SkillRecord> {
  const res = await apiFetch(`${API_BASE}/profile/skills`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify(skill),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Failed to add skill");
  }
  return res.json();
}

export async function updateSkill(skillId: string, updates: Partial<SkillRecord>): Promise<SkillRecord> {
  const res = await apiFetch(`${API_BASE}/profile/skills/${skillId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify(updates),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Failed to update skill");
  }
  return res.json();
}

export async function deleteSkill(skillId: string): Promise<{ status: string; message: string }> {
  const res = await apiFetch(`${API_BASE}/profile/skills/${skillId}`, {
    method: "DELETE",
    headers: { ...authHeaders() },
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Failed to delete skill");
  }
  return res.json();
}

// Location dataset
export async function fetchLocationTree() {
  const res = await apiFetch(`${API_BASE}/locations/tree`);
  if (!res.ok) return {};
  return res.json();
}

// Documents
export async function fetchUserDocuments() {
  const res = await apiFetch(`${API_BASE}/documents`, {
    headers: { ...authHeaders() },
  });
  if (!res.ok) throw new Error("Failed to load documents");
  return res.json();
}

export async function uploadDocument(file: File, docType: string = "cv") {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("document_type", docType);
  const res = await apiFetch(`${API_BASE}/documents/upload`, {
    method: "POST",
    headers: { ...authHeaders() },
    body: formData,
  });
  if (!res.ok) throw new Error("Document upload failed");
  return res.json();
}

export async function uploadCVFile(file: File) {
  const formData = new FormData();
  formData.append("file", file);
  const res = await apiFetch(`${API_BASE}/documents/parse-cv`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) throw new Error("Failed to parse CV");
  return res.json();
}

// Opportunities & Matching
export async function fetchOpportunities(params?: {
  query?: string;
  location?: string;
  industry?: string;
  category?: string;
  status?: string;
  strict_recency?: boolean;
  sort_by?: string;
  include_live?: boolean;
  undergraduate_only?: boolean;
  source_type?: string;
}) {
  const url = new URL(`${API_BASE}/opportunities`);
  if (params?.query) url.searchParams.set("query", params.query);
  if (params?.location) url.searchParams.set("location", params.location);
  if (params?.industry) url.searchParams.set("industry", params.industry);
  if (params?.category) url.searchParams.set("category", params.category);
  if (params?.status) url.searchParams.set("status", params.status);
  if (params?.strict_recency !== undefined) url.searchParams.set("strict_recency", String(params.strict_recency));
  if (params?.sort_by) url.searchParams.set("sort_by", params.sort_by);
  if (params?.include_live !== undefined) url.searchParams.set("include_live", String(params.include_live));
  if (params?.undergraduate_only !== undefined) url.searchParams.set("undergraduate_only", String(params.undergraduate_only));
  if (params?.source_type) url.searchParams.set("source_type", params.source_type);
  const res = await apiFetch(url.toString(), {
    headers: { ...authHeaders() },
  });
  if (!res.ok) throw new Error("Search request failed");
  return res.json();
}

export async function toggleSaveOpportunity(oppId: string) {
  const res = await apiFetch(`${API_BASE}/opportunities/${oppId}/save`, {
    method: "PUT",
    headers: { ...authHeaders() },
  });
  return res.json();
}

export async function fetchOpportunityMatch(oppId: string) {
  const res = await apiFetch(`${API_BASE}/matches/${oppId}`, {
    headers: { ...authHeaders() },
  });
  return res.json();
}

// Applications & Form Preparation
export async function fetchApplications() {
  const res = await apiFetch(`${API_BASE}/applications`, {
    headers: { ...authHeaders() },
  });
  return res.json();
}

export async function prepareFormMapping(opportunityId: string) {
  const res = await apiFetch(`${API_BASE}/applications/prepare-form/${opportunityId}`, {
    headers: { ...authHeaders() },
  });
  if (!res.ok) throw new Error("Form preparation failed");
  return res.json();
}

export async function fetchApplication(appId: string) {
  const res = await apiFetch(`${API_BASE}/applications/${appId}`, {
    headers: { ...authHeaders() },
  });
  return res.json();
}

export async function createApplicationFromOpportunity(oppId: string) {
  const res = await apiFetch(`${API_BASE}/applications/from-opportunity/${oppId}`, {
    method: "POST",
    headers: { ...authHeaders() },
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Failed to create application draft");
  }
  return res.json();
}

export async function updateApplication(appId: string, payload: any) {
  const res = await apiFetch(`${API_BASE}/applications/${appId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to update application");
  return res.json();
}

// Approvals & Submission
export async function approveApplication(appId: string, confirmed: boolean) {
  const res = await apiFetch(`${API_BASE}/approvals/${appId}/approve`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ confirmed }),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Approval failed");
  }
  return res.json();
}

export async function submitApplication(appId: string) {
  const res = await apiFetch(`${API_BASE}/approvals/${appId}/submit`, {
    method: "POST",
    headers: { ...authHeaders() },
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "Submission blocked");
  }
  return res.json();
}

// AI Service & CV Intelligence
export async function fetchAIStatus() {
  const res = await apiFetch(`${API_BASE}/cv/status`, {
    headers: { ...authHeaders() },
  });
  if (!res.ok) return { is_configured: false, provider: "Deterministic Engine" };
  return res.json();
}

export async function generateAISummary(tone: string = "balanced") {
  const res = await apiFetch(`${API_BASE}/cv/generate-summary`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ tone }),
  });
  if (!res.ok) throw new Error("Failed to generate summary");
  return res.json();
}

export async function tailorCVForOpportunity(opportunityId: string) {
  const res = await apiFetch(`${API_BASE}/cv/tailor-cv/${opportunityId}`, {
    method: "POST",
    headers: { ...authHeaders() },
  });
  if (!res.ok) throw new Error("Failed to tailor CV for opportunity");
  return res.json();
}

export async function suggestQuestionAnswer(question: string, opportunity?: any) {
  const res = await apiFetch(`${API_BASE}/cv/suggest-answer`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ question, opportunity }),
  });
  if (!res.ok) throw new Error("Failed to suggest question answer");
  return res.json();
}
