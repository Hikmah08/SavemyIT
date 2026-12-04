"use client";

import React, { useState, useEffect, useCallback, useRef } from "react";
import {
  LayoutDashboard,
  User,
  Compass,
  FileText,
  Briefcase,
  ShieldCheck,
  Settings,
  Search,
  CheckCircle2,
  AlertTriangle,
  Upload,
  LogOut,
  MapPin,
  Plus,
  Menu,
  Trash2,
  Navigation,
  ExternalLink,
  ArrowUpRight,
  Award,
  Sun,
  Moon,
  RefreshCw,
  Eye,
  EyeOff,
  Link,
  Download,
  X
} from "lucide-react";
import {
  fetchCurrentUser,
  signInUser,
  registerUser,
  requestPasswordReset,
  confirmPasswordReset,
  signOutUser,
  fetchProfile,
  updateProfile,
  fetchLocationTree,
  fetchOpportunities,
  fetchOpportunityMatch,
  fetchApplications,
  prepareFormMapping,
  createApplicationFromOpportunity,
  updateApplication,
  approveApplication,
  recordExternalSubmission,
  uploadCVFile,
  uploadDocument,
  deleteDocument,
  downloadDocument,
  fetchUserDocuments,
  fetchApplicationAutofill,
  ApiError,
  DOCUMENT_TYPES,
  ApplicationAnswer,
  updateAccountSettings,
  fetchSkills,
  addSkill,
  updateSkill,
  deleteSkill,
  SkillRecord,
  fetchSocialProfiles,
  addSocialProfile,
  deleteSocialProfile,
  grantSocialConsent,
  SocialProfileLink,
  UserSummary,
  ProfileRecord,
  OpportunityRecord,
  ApplicationRecord,
  DocumentRecord,
  MatchResult,
  FormPreparationResult,
  ExtractedCVReview,
  LocationTree,
  SOCIAL_PLATFORM_OPTIONS,
} from "../services/api";
import Modal from "../components/Modal";
import { Badge, ChipButton, type BadgeTone } from "../components/Badge";
import MatchAssessment from "../components/MatchAssessment";
import ApplicationForm from "../components/ApplicationForm";
import { type FormFieldDefinition, normaliseFormValues, validateForm } from "../lib/applicationForm";
import { findNearestSupportedCity } from "../lib/geo";
import { computeProfileCompleteness } from "../lib/profileCompleteness";

const PLACEHOLDER_PATTERN = /\[(?:Add|Insert|Your)\b[^\]]*\]/i;

function hasPlaceholders(app: ApplicationRecord): boolean {
  return PLACEHOLDER_PATTERN.test(app.cover_letter || "") || (app.answers || []).some((a) => PLACEHOLDER_PATTERN.test(a.answer || ""));
}

const PROFICIENCY_TONES: Record<string, BadgeTone> = {
  Expert: "info",
  Advanced: "info",
  Intermediate: "accent",
  Beginner: "neutral",
};

function applicationStatusTone(app: ApplicationRecord): BadgeTone {
  if (app.status === "Submitted") return "success";
  if (app.is_approved) return "accent";
  if (["Rejected", "Withdrawn"].includes(app.status)) return "danger";
  if (["Interview", "Assessment", "Accepted"].includes(app.status)) return "info";
  return "neutral";
}

function applicationStatusLabel(app: ApplicationRecord): string {
  if (app.status === "Submitted" && app.submission_method === "user_reported_external") return "Submitted by you (external)";
  if (app.status === "Submitted") return "Submitted";
  if (app.is_approved) return "Approved · ready to submit on employer site";
  return app.status || "Draft";
}
const DISCIPLINES = [
  "All Disciplines",
  "Computer Science and Software Engineering",
  "Accounting and Finance",
  "Agriculture and Agricultural Economics",
  "Medicine, Nursing, Pharmacy and Public Health",
  "Engineering: Civil, Mechanical, Electrical, Chemical and Agricultural",
  "Law",
  "Business Administration and Management",
  "Mass Communication and Journalism",
  "Economics",
  "Architecture and Urban Planning",
  "Data Science and Statistics"
];

const availabilityLabels: Record<string, string> = {
  verified: "Verified employer sources",
  open: "Open · employer source",
  evergreen_program: "Evergreen programme",
  evergreen_portal: "Career portal · no live role claimed",
  closed: "Closed",
  unverified: "Unverified listing",
};

type OpportunitySummary = {
  discovery_metadata?: { availability_status?: string } | null;
};

const TAB_TITLES: Record<string, string> = {
  dashboard: "Dashboard",
  profile: "Professional Identity",
  opportunities: "Opportunity Finder",
  "opportunity-detail": "Opportunity Details",
  preferences: "Internship Preferences",
  documents: "Document Vault",
  applications: "Application Studio",
  "application-studio": "Application Studio",
  safety: "Approval & Safety Gate",
  settings: "Settings",
};

const AVAILABILITY_TONES: Record<string, BadgeTone> = {
  open: "success",
  evergreen_program: "info",
  evergreen_portal: "info",
  closed: "warning",
  unverified: "neutral",
};

function isSpecified(value: string | null | undefined): value is string {
  const v = (value || "").trim().toLowerCase();
  return Boolean(v) && v !== "not specified by source" && v !== "not provided by source";
}

function formatDeadline(deadline: string | null | undefined): string {
  if (!deadline || !/^\d{4}-\d{2}-\d{2}/.test(deadline)) return "No deadline stated";
  const date = new Date(`${deadline.slice(0, 10)}T00:00:00`);
  return `Closes ${date.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })}`;
}

function getAvailabilityStatus(opportunity: OpportunitySummary | null | undefined): string {
  const status = opportunity?.discovery_metadata?.availability_status;
  return typeof status === "string" && Object.hasOwn(availabilityLabels, status) ? status : "unverified";
}

function getErrorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

export default function SavemyITApp() {
  const [user, setUser] = useState<UserSummary | null>(null);
  const [authView, setAuthView] = useState<"login" | "register" | "forgot" | "reset">("login");
  const [authSuccess, setAuthSuccess] = useState<string | null>(null);
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authFullName, setAuthFullName] = useState("");
  const [authDisplayName, setAuthDisplayName] = useState("");
  const [authUsername, setAuthUsername] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState<boolean>(false);
  const [resetTokenInput, setResetTokenInput] = useState("");
  const [newPasswordInput, setNewPasswordInput] = useState("");

  // Theme
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const [activeTab, setActiveTab] = useState<string>("dashboard");
  const [profile, setProfile] = useState<ProfileRecord | null>(null);
  const [opportunities, setOpportunities] = useState<OpportunityRecord[]>([]);
  const [applications, setApplications] = useState<ApplicationRecord[]>([]);
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [selectedOpp, setSelectedOpp] = useState<OpportunityRecord | null>(null);
  const [matchResult, setMatchResult] = useState<MatchResult | null>(null);
  const [matchLoading, setMatchLoading] = useState(false);
  const selectedOppIdRef = useRef<string | null>(null);
  const [formPrepResult, setFormPrepResult] = useState<FormPreparationResult | null>(null);
  const [selectedApp, setSelectedApp] = useState<ApplicationRecord | null>(null);
  const [locationTree, setLocationTree] = useState<LocationTree>({});
  const [notification, setNotification] = useState<{ type: string; message: string } | null>(null);

  useEffect(() => {
    const remaskPasswordOnViewportChange = () => setShowPassword(false);
    window.addEventListener("resize", remaskPasswordOnViewportChange);
    window.addEventListener("orientationchange", remaskPasswordOnViewportChange);
    return () => {
      window.removeEventListener("resize", remaskPasswordOnViewportChange);
      window.removeEventListener("orientationchange", remaskPasswordOnViewportChange);
    };
  }, []);
  
  // Search state
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedDiscipline, setSelectedDiscipline] = useState("All Disciplines");
  const [selectedCountry, setSelectedCountry] = useState<string>("");
  const [selectedRegion, setSelectedRegion] = useState<string>("");
  const [selectedCity, setSelectedCity] = useState<string>("");
  const [prefCountry, setPrefCountry] = useState<string>("");
  const [prefRegion, setPrefRegion] = useState<string>("");
  const [prefCity, setPrefCity] = useState<string>("");
  const searchRequestRef = useRef(0);
  const filtersInitialisedRef = useRef(false);
  const [geoStatus, setGeoStatus] = useState<string>("");
  const [searchLoading, setSearchLoading] = useState<boolean>(false);
  const [opportunitiesLoading, setOpportunitiesLoading] = useState<boolean>(true);
  const [opportunityError, setOpportunityError] = useState<string | null>(null);
  const [availabilityFilter, setAvailabilityFilter] = useState("verified");
  const [lastSearchTime, setLastSearchTime] = useState<string>("");

  // Extracted CV state
  const [extractedReview, setExtractedReview] = useState<ExtractedCVReview | null>(null);
  const [docUploadType, setDocUploadType] = useState<string>("cv");
  const [docBusy, setDocBusy] = useState<string | null>(null);
  const [appSaving, setAppSaving] = useState(false);
  const [creatingAppId, setCreatingAppId] = useState<string | null>(null);
  const [formDefs, setFormDefs] = useState<FormFieldDefinition[] | null>(null);
  const [formDefsError, setFormDefsError] = useState<string | null>(null);
  const [approvalPending, setApprovalPending] = useState<string | null>(null);

  // Settings State
  const [settingsDisplayName, setSettingsDisplayName] = useState("");
  const [settingsUsername, setSettingsUsername] = useState("");

  // Form creation helpers
  const [newEduInst, setNewEduInst] = useState("");
  const [newEduCourse, setNewEduCourse] = useState("");
  const [newEduYear, setNewEduYear] = useState("");
  const [newEduLevel, setNewEduLevel] = useState("");

  // Core Skills & Competencies state
  const [skillRecords, setSkillRecords] = useState<SkillRecord[]>([]);
  const [skillsLoading, setSkillsLoading] = useState(false);
  const [showSkillModal, setShowSkillModal] = useState(false);
  const [editingSkill, setEditingSkill] = useState<SkillRecord | null>(null);
  const [skillForm, setSkillForm] = useState({
    name: "",
    category: "Technical",
    proficiency: "Intermediate",
    years_of_experience: "",
    context_description: "",
    is_core: false,
    provenance_status: "self_reported"
  });
  const [skillFilter, setSkillFilter] = useState("All");
  const [skillSaving, setSkillSaving] = useState(false);


  // Social & Professional Profile Intelligence state (Issue 7)
  const [socialProfiles, setSocialProfiles] = useState<SocialProfileLink[]>([]);
  const [showSocialModal, setShowSocialModal] = useState(false);
  const [socialSaving, setSocialSaving] = useState(false);
  const [socialConsentPending, setSocialConsentPending] = useState<string | null>(null);
  const [socialForm, setSocialForm] = useState({
    platform: "LinkedIn",
    url: "",
    username: "",
    display_label: ""
  });

  // Opportunity Finder — undergraduate_only filter state (Issue 8)
  const [undergraduateOnly, setUndergraduateOnly] = useState(true);
  // Contextual profile completion (from opportunity view)
  const [showContextModal, setShowContextModal] = useState(false);
  const [contextModalType, setContextModalType] = useState<"skill" | "education" | "phone" | "availability" | "reusable">("skill");
  const [contextModalLabel, setContextModalLabel] = useState("");
  const [contextFieldValue, setContextFieldValue] = useState("");

  const toggleTheme = () => {
    const next = theme === "light" ? "dark" : "light";
    setTheme(next);
    localStorage.setItem("savemyit_theme", next);
    document.documentElement.classList.toggle("dark", next === "dark");
  };

  const showToast = useCallback((message: string, type: "success" | "error" = "success") => {
    setNotification({ message, type });
    setTimeout(() => setNotification(null), 5000);
  }, []);

  const loadUserData = useCallback(async () => {
    try {
      const [profData, oppsData, appsData, docsData, skillsData, socialData] = await Promise.all([
        fetchProfile().catch(() => null),
        fetchOpportunities({ include_live: true, undergraduate_only: true, include_unverified: false }).catch(() => null),
        fetchApplications().catch(() => []),
        fetchUserDocuments().catch(() => []),
        fetchSkills().catch(() => []),
        fetchSocialProfiles().catch(() => [])
      ]);
      if (profData) setProfile(profData);
      if (oppsData) {
        setOpportunities(oppsData);
        setOpportunityError(null);
      } else {
        setOpportunityError("The live sources could not be reached. Try again in a moment.");
      }
      setOpportunitiesLoading(false);
      if (appsData) setApplications(appsData);
      if (docsData) setDocuments(docsData);
      if (skillsData) setSkillRecords(skillsData);
      if (socialData) setSocialProfiles(socialData as SocialProfileLink[]);
    } catch {
      showToast("Error loading account data", "error");
    }
  }, [showToast]);

  useEffect(() => {
    // Theme initialization from local storage happens after hydration to avoid SSR mismatches.
    const savedTheme = localStorage.getItem("savemyit_theme") as "light" | "dark" | null;
    if (savedTheme) {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- Restore the persisted preference after hydration.
      setTheme(savedTheme);
      document.documentElement.classList.toggle("dark", savedTheme === "dark");
    }

    const authParams = new URLSearchParams(window.location.search);
    const resetToken = authParams.get("reset-password");
    if (resetToken) {
      setAuthView("reset");
      setResetTokenInput(resetToken);
      window.history.replaceState(null, "", "/");
    }

    fetchLocationTree().then(setLocationTree).catch(() => {});
    fetchCurrentUser()
      .then((currentUser) => {
        setUser(currentUser);
        setSettingsDisplayName(currentUser.display_name || currentUser.full_name);
        setSettingsUsername(currentUser.username || "");
        void loadUserData();
      })
      .catch(() => {
        setUser(null);
      });
  }, [loadUserData]);

  // Server-side inputs. Switching between "open" / "evergreen" only filters what is
  // already loaded; "closed", "all" and "unverified" need different data from the API.
  const searchLocation = selectedCity || selectedRegion || selectedCountry;
  const needsClosed = availabilityFilter === "closed";
  const needsUnverified = availabilityFilter === "all" || availabilityFilter === "unverified";

  const runOpportunitySearch = useCallback(async (announce: boolean) => {
    const requestId = ++searchRequestRef.current;
    setSearchLoading(true);
    setOpportunityError(null);
    setOpportunitiesLoading(true);
    try {
      const results = await fetchOpportunities({
        query: searchQuery.trim(),
        location: searchLocation,
        industry: selectedDiscipline === "All Disciplines" ? "" : selectedDiscipline,
        include_live: true,
        undergraduate_only: undergraduateOnly,
        include_closed: needsClosed,
        include_unverified: needsUnverified
      });
      // A slower, older request must never overwrite the results of a newer one.
      if (requestId !== searchRequestRef.current) return;
      setOpportunities(results);
      setLastSearchTime(new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }));
      if (announce) showToast(`Search completed: ${results.length} listing${results.length === 1 ? "" : "s"} found.`);
    } catch (err: unknown) {
      if (requestId !== searchRequestRef.current) return;
      setOpportunityError("The live sources could not be reached. Try again in a moment.");
      if (announce) showToast(`Error executing opportunity search: ${getErrorMessage(err, "Unknown error")}`, "error");
    } finally {
      if (requestId === searchRequestRef.current) {
        setSearchLoading(false);
        setOpportunitiesLoading(false);
      }
    }
  }, [searchQuery, searchLocation, selectedDiscipline, undergraduateOnly, needsClosed, needsUnverified, showToast]);

  const handleSearchOpportunities = () => runOpportunitySearch(true);
  const filtersActive = Boolean(
    searchQuery.trim() || searchLocation || selectedDiscipline !== "All Disciplines" ||
    availabilityFilter !== "verified" || !undergraduateOnly
  );

  // Apply filters as soon as they change (typing is debounced). The first run is
  // skipped because loadUserData already fetched the default results.
  useEffect(() => {
    if (!user) return;
    if (!filtersInitialisedRef.current) {
      filtersInitialisedRef.current = true;
      return;
    }
    const timer = setTimeout(() => void runOpportunitySearch(false), 400);
    return () => clearTimeout(timer);
  }, [user, runOpportunitySearch]);

  const visibleOpportunities = opportunities.filter((opportunity) =>
    availabilityFilter === "all" ||
    (availabilityFilter === "verified" && getAvailabilityStatus(opportunity) !== "unverified") ||
    getAvailabilityStatus(opportunity) === availabilityFilter
  );

  // Resetting the filters triggers the automatic search above.
  const handleClearFilters = () => {
    setSearchQuery("");
    setSelectedCountry("");
    setSelectedRegion("");
    setSelectedCity("");
    setSelectedDiscipline("All Disciplines");
    setAvailabilityFilter("verified");
    setUndergraduateOnly(true);
    setOpportunityError(null);
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthError(null);
    setAuthLoading(true);
    try {
      const data = await signInUser({
        email_or_username: authEmail.trim(),
        password: authPassword
      });
      setUser(data.user);
      setSettingsDisplayName(data.user.display_name || data.user.full_name);
      setSettingsUsername(data.user.username || "");
      showToast(`Welcome back, ${data.user.display_name || data.user.full_name}!`);
      loadUserData();
    } catch (err: unknown) {
      const msg = getErrorMessage(err, "Failed to sign in. Please verify your credentials.");
      setAuthError(msg);
      showToast(msg, "error");
    } finally {
      setAuthLoading(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const reg = await registerUser({
        email: authEmail,
        password: authPassword,
        full_name: authFullName,
        display_name: authDisplayName || authFullName,
        username: authUsername || undefined
      });
      // The backend signs the new account in immediately; reflect that instead of
      // showing a login form while a valid session already exists.
      setAuthPassword("");
      setAuthError(null);
      setUser(reg.user);
      setSettingsDisplayName(reg.user.display_name || reg.user.full_name);
      setSettingsUsername(reg.user.username || "");
      showToast(reg.message || "Account created successfully.");
      void loadUserData();
    } catch (err: unknown) {
      const msg = getErrorMessage(err, "Account registration failed.");
      setAuthError(msg);
      showToast(msg, "error");
    }
  };

  const handleForgotPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await requestPasswordReset(authEmail);
      if (res.dev_token) {
        setResetTokenInput(res.dev_token);
        setAuthView("reset");
      } else {
        setAuthView("login");
      }
      showToast("If the account exists, password reset instructions have been sent.");
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Password reset request failed."), "error");
    }
  };

  const handleConfirmReset = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await confirmPasswordReset({
        token: resetTokenInput,
        new_password: newPasswordInput
      });
      setAuthView("login");
      setNewPasswordInput("");
      setResetTokenInput("");
      setAuthSuccess("Password updated. All previous sessions were signed out; sign in with your new password.");
    } catch (err: unknown) {
      setAuthError(getErrorMessage(err, "Password reset failed."));
    }
  };

  const handleLogout = async () => {
    try {
      await signOutUser();
    } catch {
      // The local credential is cleared regardless; the server session expires on its own.
    }
    // Clear every piece of account data so the next user never sees it.
    setUser(null);
    setProfile(null);
    setApplications([]);
    setDocuments([]);
    setSkillRecords([]);
    setSocialProfiles([]);
    setSelectedApp(null);
    setSelectedOpp(null);
    setMatchResult(null);
    setFormPrepResult(null);
    setExtractedReview(null);
    setActiveTab("dashboard");
    setAuthPassword("");
    filtersInitialisedRef.current = false;
    searchRequestRef.current += 1; // discard any search still in flight for the previous user
    showToast("Signed out of all sessions.");
  };

  // Device Geolocation
  const handleUseCurrentLocation = () => {
    if (!navigator.geolocation) {
      setGeoStatus("Geolocation is not supported by your browser.");
      return;
    }
    setGeoStatus("Requesting device location coordinates...");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        // Resolved on this device against supported city centres; coordinates are not sent anywhere.
        const nearest = findNearestSupportedCity(pos.coords.latitude, pos.coords.longitude);
        const known = nearest && locationTree[nearest.country]?.[nearest.region]?.includes(nearest.city);
        if (!nearest || !known) {
          setGeoStatus("No supported city was found near your location. Choose a country, state and city below.");
          return;
        }
        setSelectedCountry(nearest.country);
        setSelectedRegion(nearest.region);
        setSelectedCity(nearest.city);
        setGeoStatus(`Nearest supported city: ${nearest.city}, ${nearest.country} (about ${Math.round(nearest.distanceKm)} km away). Change it below if this is wrong.`);
        showToast(`Location set to ${nearest.city}.`);
      },
      (err) => {
        setGeoStatus(`Location permission denied or timed out (${err.message})`);
        showToast("Could not access device location", "error");
      },
      { timeout: 10000 }
    );
  };

  const handleCountryChange = (c: string) => {
    setSelectedCountry(c);
    setSelectedRegion("");
    setSelectedCity("");
  };

  const handleRegionChange = (r: string) => {
    setSelectedRegion(r);
    setSelectedCity("");
  };

  const handleCityChange = (city: string) => {
    setSelectedCity(city);
  };

  // The Internship Preferences tab keeps its own selection; it used to share (and
  // silently change) the Opportunity Finder's location filter.
  const handlePrefCountryChange = (c: string) => {
    setPrefCountry(c);
    setPrefRegion("");
    setPrefCity("");
  };

  const handlePrefRegionChange = (r: string) => {
    setPrefRegion(r);
    setPrefCity("");
  };

  const handlePrefCityChange = (city: string) => {
    setPrefCity(city);
  };

  const loadAssessment = useCallback(async (oppId: string) => {
    selectedOppIdRef.current = oppId;
    setMatchLoading(true);
    const [match, formPrep] = await Promise.all([
      fetchOpportunityMatch(oppId).catch(() => null),
      prepareFormMapping(oppId).catch(() => null)
    ]);
    // Ignore responses for an opportunity the user has already navigated away from.
    if (selectedOppIdRef.current !== oppId) return;
    setMatchResult(match);
    setFormPrepResult(formPrep);
    setMatchLoading(false);
  }, []);

  const handleSelectOpportunity = async (opp: OpportunityRecord) => {
    setSelectedOpp(opp);
    setMatchResult(null);
    setFormPrepResult(null);
    setActiveTab("opportunity-detail");
    await loadAssessment(opp.id);
  };

  const handleCreateApp = async (oppId: string) => {
    if (creatingAppId) return;
    setCreatingAppId(oppId);
    try {
      const newApp = await createApplicationFromOpportunity(oppId);
      setApplications((prev) => [newApp, ...prev.filter((a) => a.id !== newApp.id)]);
      setSelectedApp(newApp);
      setActiveTab("application-studio");
      showToast("Application draft ready. Replace the bracketed placeholders with your own details.");
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Could not create an application draft."), "error");
    } finally {
      setCreatingAppId(null);
    }
  };

  const refreshApplications = async (focusId?: string) => {
    const updated = await fetchApplications();
    setApplications(updated);
    const focus = focusId ?? selectedApp?.id;
    if (focus) setSelectedApp(updated.find((a) => a.id === focus) ?? null);
    return updated;
  };

  const handleApprove = async (app: ApplicationRecord) => {
    if (!app.content_hash) return;
    if (hasPlaceholders(app)) {
      showToast("Replace the bracketed placeholders in the Application Studio before approving.", "error");
      return;
    }
    if (!confirm(`Approve version ${app.version} of your application to ${app.organization}? Any later edit will require a new approval.`)) return;
    setApprovalPending(app.id);
    try {
      await approveApplication(app.id, app.content_hash);
      await refreshApplications(app.id);
      showToast(`Version ${app.version} approved. Submit it on the employer's site, then record it here.`);
    } catch (err: unknown) {
      if (err instanceof ApiError && err.status === 409) {
        await refreshApplications(app.id).catch(() => undefined);
      }
      showToast(getErrorMessage(err, "Could not approve the application."), "error");
    } finally {
      setApprovalPending(null);
    }
  };

  const handleRecordSubmission = async (app: ApplicationRecord) => {
    if (!confirm("Confirm that you have submitted this approved version through the employer's own application page. SavemyIT does not send applications for you.")) return;
    setApprovalPending(app.id);
    try {
      const result = await recordExternalSubmission(app.id);
      await refreshApplications(app.id);
      showToast(result.message);
    } catch (err: unknown) {
      await refreshApplications(app.id).catch(() => undefined);
      showToast(getErrorMessage(err, "Could not record the submission."), "error");
    } finally {
      setApprovalPending(null);
    }
  };

  const handleSaveApplication = async (app: ApplicationRecord) => {
    const formValues = app.form_fields || {};
    const formErrors = formDefs ? validateForm(formValues, formDefs) : {};
    if (Object.keys(formErrors).length) {
      showToast(`Fix the highlighted application form fields before saving (${Object.keys(formErrors).length}).`, "error");
      document.getElementById(`form-field-${Object.keys(formErrors)[0]}`)?.focus();
      return;
    }
    setAppSaving(true);
    try {
      const updated = await updateApplication(app.id, {
        cover_letter: app.cover_letter,
        answers: app.answers,
        form_fields: normaliseFormValues(formValues),
      });
      await refreshApplications(updated.id);
      showToast(
        updated.is_approved
          ? "Saved."
          : app.is_approved
            ? "Saved. The earlier approval no longer applies; review and approve this version again."
            : "Draft saved."
      );
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Could not save the application."), "error");
    } finally {
      setAppSaving(false);
    }
  };

  // Load the application form's field definitions whenever a different draft is opened.
  const selectedAppId = selectedApp?.id ?? null;
  useEffect(() => {
    if (!selectedAppId) return;
    let cancelled = false;
    fetchApplicationAutofill(selectedAppId)
      .then((result) => {
        if (cancelled) return;
        setFormDefs(result.mapped_fields);
        setFormDefsError(null);
      })
      .catch((err: unknown) => {
        if (!cancelled) setFormDefsError(getErrorMessage(err, "The application form could not be loaded."));
      });
    return () => {
      cancelled = true;
      setFormDefs(null);
      setFormDefsError(null);
    };
  }, [selectedAppId]);

  const updateSelectedAnswer = (index: number, answer: string) => {
    if (!selectedApp) return;
    const answers: ApplicationAnswer[] = (selectedApp.answers || []).map((a, i) => (i === index ? { ...a, answer } : a));
    setSelectedApp({ ...selectedApp, answers });
  };

  const handleDocumentUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const input = e.target;
    const file = input.files?.[0];
    input.value = ""; // allow re-selecting the same file after an error
    if (!file) return;
    setDocBusy("upload");
    try {
      await uploadDocument(file, docUploadType);
      setDocuments(await fetchUserDocuments());
      const parseable = /\.(pdf|docx)$/i.test(file.name);
      if (docUploadType === "cv" && parseable) {
        try {
          setExtractedReview(await uploadCVFile(file));
          showToast("Document stored privately. Review the extracted details below.");
        } catch (err: unknown) {
          showToast(`Document stored, but its text could not be read: ${getErrorMessage(err, "unknown error")}`, "error");
        }
      } else {
        showToast("Document stored privately in your vault.");
      }
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Document upload failed."), "error");
    } finally {
      setDocBusy(null);
    }
  };

  const handleDownloadDocument = async (doc: DocumentRecord) => {
    setDocBusy(doc.id);
    try {
      await downloadDocument(doc);
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Download failed."), "error");
    } finally {
      setDocBusy(null);
    }
  };

  const handleDeleteDocument = async (doc: DocumentRecord) => {
    if (!confirm(`Delete "${doc.original_filename}" permanently? Applications that attach it will need to be approved again.`)) return;
    setDocBusy(doc.id);
    try {
      await deleteDocument(doc.id);
      setDocuments((prev) => prev.filter((d) => d.id !== doc.id));
      showToast("Document deleted.");
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Could not delete the document."), "error");
    } finally {
      setDocBusy(null);
    }
  };

  const handleAcceptExtractedSkills = async (skillsToAdd: string[]) => {
    if (!profile) return;
    const merged = Array.from(new Set([...(profile.skills || []), ...skillsToAdd]));
    try {
      const res = await updateProfile({ skills: merged });
      setProfile(res);
      setExtractedReview(null);
      showToast("Skills added to your profile as self-reported.");
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Error updating profile"), "error");
    }
  };

  const handleSavePersonalInfo = async () => {
    if (!profile) return;
    try {
      const res = await updateProfile({
        full_name: profile.full_name,
        phone: profile.phone,
        state_of_origin: profile.state_of_origin,
        lga_of_origin: profile.lga_of_origin,
        state_of_residence: profile.state_of_residence,
        nationality: profile.nationality
      });
      setProfile(res);
      showToast("Personal information saved.");
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Could not save personal information."), "error");
    }
  };

  const handleAddEducation = async () => {
    if (!profile) return;
    if (!newEduInst.trim() || !newEduCourse.trim()) {
      showToast("Institution and course of study are required.", "error");
      return;
    }
    const newEntry = {
      id: `edu_${Date.now()}`,
      institution: newEduInst.trim(),
      course: newEduCourse.trim(),
      level: newEduLevel.trim() || undefined,
      graduation_year: newEduYear.trim() || undefined,
      is_verified: false,
      provenance: "self_reported"
    };
    try {
      const res = await updateProfile({ education: [...(profile.education || []), newEntry] });
      setProfile(res);
      setNewEduInst("");
      setNewEduCourse("");
      setNewEduYear("");
      setNewEduLevel("");
      showToast("Academic record added.");
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Could not add the academic record."), "error");
    }
  };

  const handleAddPreferredLocation = async () => {
    if (!profile || !prefCountry) return;
    const newLoc = {
      country: prefCountry,
      region: prefRegion || undefined,
      city: prefCity || undefined
    };
    const existing = profile?.preferences?.locations || [];
    const isDup = existing.some((location) => location.country === newLoc.country && location.city === newLoc.city);
    if (isDup) {
      showToast("Location is already in your preferences list.", "error");
      return;
    }
    const updatedPrefs = {
      ...profile.preferences,
      locations: [...existing, newLoc],
      preferred_cities: prefCity ? Array.from(new Set([...(profile.preferences?.preferred_cities || []), prefCity])) : profile.preferences?.preferred_cities
    };
    try {
      const res = await updateProfile({ preferences: updatedPrefs });
      setProfile(res);
      showToast(`Added ${prefCity || prefCountry} to preferred locations.`);
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Could not save the location."), "error");
    }
  };

  const handleRemoveLocation = async (idx: number) => {
    if (!profile) return;
    const existing = [...(profile?.preferences?.locations || [])];
    const removed = existing.splice(idx, 1)[0];
    const updatedCities = (profile?.preferences?.preferred_cities || []).filter((c: string) => c !== removed.city);
    const updatedPrefs = {
      ...profile.preferences,
      locations: existing,
      preferred_cities: updatedCities
    };
    try {
      const res = await updateProfile({ preferences: updatedPrefs });
      setProfile(res);
      showToast("Removed location from target list.");
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Could not remove the location."), "error");
    }
  };

  // ── Core Skills & Competencies handlers ───────────────────────────────────
  const openAddSkillModal = (prefill: Partial<SkillRecord> = {}) => {
    setEditingSkill(null);
    setSkillForm({
      name: prefill.name || "",
      category: prefill.category || "Technical",
      proficiency: prefill.proficiency || "Intermediate",
      years_of_experience: prefill.years_of_experience?.toString() || "",
      context_description: prefill.context_description || "",
      is_core: prefill.is_core || false,
      provenance_status: "self_reported"
    });
    setShowSkillModal(true);
  };

  const openEditSkillModal = (skill: SkillRecord) => {
    setEditingSkill(skill);
    setSkillForm({
      name: skill.name,
      category: skill.category,
      proficiency: skill.proficiency,
      years_of_experience: skill.years_of_experience?.toString() || "",
      context_description: skill.context_description || "",
      is_core: skill.is_core,
      provenance_status: skill.provenance_status
    });
    setShowSkillModal(true);
  };

  const handleSaveSkill = async () => {
    if (!skillForm.name.trim()) {
      showToast("Skill name is required.", "error");
      return;
    }
    setSkillSaving(true);
    try {
      const payload: Partial<SkillRecord> = {
        name: skillForm.name.trim(),
        category: skillForm.category,
        proficiency: skillForm.proficiency,
        years_of_experience: skillForm.years_of_experience ? parseFloat(skillForm.years_of_experience) : undefined,
        context_description: skillForm.context_description || undefined,
        is_core: skillForm.is_core,
        provenance_status: "self_reported"
      };

      let saved: SkillRecord;
      if (editingSkill) {
        saved = await updateSkill(editingSkill.id, payload);
        setSkillRecords(prev => prev.map(s => s.id === saved.id ? saved : s));
        showToast(`"${saved.name}" updated successfully!`);
      } else {
        saved = await addSkill(payload);
        setSkillRecords(prev => {
          const exists = prev.find(s => s.id === saved.id);
          return exists ? prev.map(s => s.id === saved.id ? saved : s) : [...prev, saved];
        });
        showToast(`"${saved.name}" added to your skills!`);
      }
      // Refresh full profile so skill_records & skills string array stay in sync
      const updated = await fetchProfile().catch(() => null);
      if (updated) setProfile(updated);

      setShowSkillModal(false);
      setEditingSkill(null);
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Failed to save skill."), "error");
    } finally {
      setSkillSaving(false);
    }
  };

  const handleDeleteSkill = async (skillId: string) => {
    if (!confirm("Remove this skill from your profile?")) return;
    try {
      await deleteSkill(skillId);
      setSkillRecords(prev => prev.filter(s => s.id !== skillId));
      const updated = await fetchProfile().catch(() => null);
      if (updated) setProfile(updated);
      showToast("Skill removed from profile.");
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Failed to delete skill."), "error");
    }
  };

  // ── Contextual profile completion from opportunity ────────────────────────
  const openContextModal = (type: typeof contextModalType, label: string, prefillValue = "") => {
    setContextModalType(type);
    setContextModalLabel(label);
    setContextFieldValue(prefillValue);
    setShowContextModal(true);
    if (type === "skill") {
      openAddSkillModal({ name: label, category: "Technical" });
      setShowContextModal(false);
    }
  };

  const handleSaveContextField = async () => {
    if (!contextFieldValue.trim()) {
      showToast("Please enter a value.", "error");
      return;
    }
    try {
      let updatePayload: Partial<ProfileRecord> = {};
      if (contextModalType === "phone") updatePayload = { phone: contextFieldValue.trim() };
      else if (contextModalType === "availability") {
        updatePayload = { preferences: { ...profile?.preferences, availability_start: contextFieldValue.trim() } };
      } else if (contextModalType === "reusable") {
        updatePayload = { reusable_vault: { ...profile?.reusable_vault, [contextModalLabel]: contextFieldValue.trim() } };
      } else if (contextModalType === "education") {
        // handled via openAddSkillModal shortcut - for education use the existing education form
        setActiveTab("profile");
        setShowContextModal(false);
        return;
      }
      const updated = await updateProfile(updatePayload);
      setProfile(updated);
      setShowContextModal(false);
      showToast("Profile updated. Refreshing the fit assessment…");
      // Re-run match and form mapping for current opportunity
      if (selectedOpp) await loadAssessment(selectedOpp.id);
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Failed to save."), "error");
    }
  };

  const refreshOpportunityAssessment = async () => {
    if (!selectedOpp) return;
    setSkillsLoading(true);
    try {
      await loadAssessment(selectedOpp.id);
      showToast("Fit assessment refreshed.");
    } catch {
      showToast("Could not refresh assessment.", "error");
    } finally {
      setSkillsLoading(false);
    }
  };


  // ── Social Profile Intelligence handlers (Issue 7) ───────────────────────
  const handleAddSocialProfile = async () => {
    if (!socialForm.url.trim() || !socialForm.url.startsWith("http")) {
      showToast("Please enter a valid URL (starting with http:// or https://)", "error");
      return;
    }
    setSocialSaving(true);
    try {
      const created = await addSocialProfile({
        platform: socialForm.platform,
        url: socialForm.url.trim(),
        username: socialForm.username.trim() || undefined,
        display_label: socialForm.display_label.trim() || undefined
      });
      setSocialProfiles(prev => [...prev, created]);
      setShowSocialModal(false);
      setSocialForm({ platform: "LinkedIn", url: "", username: "", display_label: "" });
      showToast(`${socialForm.platform} profile link added.`);
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Failed to add social profile."), "error");
    } finally {
      setSocialSaving(false);
    }
  };

  const handleDeleteSocialProfile = async (profileId: string, platform: string) => {
    if (!confirm(`Remove your ${platform} profile link and all its insights?`)) return;
    try {
      await deleteSocialProfile(profileId);
      setSocialProfiles(prev => prev.filter(p => p.id !== profileId));
      showToast(`${platform} profile link removed.`);
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Failed to remove social profile."), "error");
    }
  };

  const handleGrantSocialConsent = async (profileId: string) => {
    setSocialConsentPending(profileId);
    try {
      const result = await grantSocialConsent(profileId);
      setSocialProfiles(prev => prev.map(p => p.id === profileId
        ? { ...p, connection_state: result.connection_state, consent_given: true, consent_given_at: new Date().toISOString() }
        : p
      ));
      showToast("Consent recorded. Analysis will begin when platform credentials are configured.");
    } catch (err: unknown) {
      showToast(getErrorMessage(err, "Failed to record consent."), "error");
    } finally {
      setSocialConsentPending(null);
    }
  };

  const socialConnectionStateBadge = (state: string) => {
    const map: Record<string, { label: string; tone: BadgeTone }> = {
      link_added: { label: "Link added", tone: "neutral" },
      awaiting_permission: { label: "Awaiting permission", tone: "warning" },
      connected: { label: "Connected", tone: "success" },
      analysis_complete: { label: "Analysis complete", tone: "info" },
      expired: { label: "Expired", tone: "danger" },
      unavailable: { label: "Unavailable", tone: "neutral" },
      disconnected: { label: "Disconnected", tone: "neutral" }
    };
    const info = map[state] || { label: state, tone: "neutral" as BadgeTone };
    return <Badge tone={info.tone} dot>{info.label}</Badge>;
  };


  // Auth screen if not logged in
  if (!user) {
    return (
      <div className={`min-h-screen ${theme === "dark" ? "bg-canvas text-on-accent" : "bg-canvas text-foreground"} flex items-center justify-center p-4`}>
        <div className={`max-w-md w-full ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"} rounded-2xl shadow-xl border p-8 space-y-6`}>
          <div className="flex justify-between items-center">
            <div className="flex items-center gap-3">
              <div className="h-10 w-10 rounded-xl bg-accent flex items-center justify-center font-bold text-lg text-on-accent shadow-md">
                S
              </div>
              <div>
                <h1 className="text-xl font-bold">SavemyIT</h1>
                <p className="text-xs text-muted">Personal Application Agent</p>
              </div>
            </div>
            <button type="button" onClick={toggleTheme} aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"} className="p-2 rounded-lg text-muted hover:text-foreground transition">
              {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
            </button>
          </div>

          {authSuccess && (
            <div className="text-xs p-3.5 rounded-lg border font-medium bg-accent-soft text-accent-text border-accent/30 flex items-start gap-2 animate-fadeIn">
              <CheckCircle2 size={15} className="shrink-0 mt-0.5 text-accent-text" />
              <div className="flex-1">
                <p>{authSuccess}</p>
              </div>
            </div>
          )}

          {authError && (
            <div className="text-xs p-3.5 rounded-lg border font-medium bg-danger-soft text-danger border-danger/30 flex items-start gap-2 animate-fadeIn">
              <AlertTriangle size={15} className="shrink-0 mt-0.5 text-danger" />
              <div className="flex-1">
                <p>{authError}</p>
              </div>
            </div>
          )}

          {authView === "login" && (
            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <label htmlFor="login-identifier" className="text-xs font-semibold block mb-1">Email or Username</label>
                <input
                  id="login-identifier"
                  type="text"
                  required
                  autoComplete="username"
                  value={authEmail}
                  onChange={(e) => {
                    setAuthEmail(e.target.value);
                    if (authError) setAuthError(null);
                  }}
                  placeholder="name@example.com or username"
                  className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                />
              </div>

              <div>
                <div className="flex justify-between items-center mb-1">
                  <label htmlFor="login-password" className="text-xs font-semibold">Password</label>
                  <button
                    type="button"
                    onClick={() => {
                      setAuthError(null);
                      setAuthView("forgot");
                    }}
                    className="text-xs text-accent-text hover:underline"
                  >
                    Forgot password?
                  </button>
                </div>
                <div className="relative">
                  <input
                    id="login-password"
                    type={showPassword ? "text" : "password"}
                    required
                    autoComplete="current-password"
                    value={authPassword}
                    onChange={(e) => {
                      setAuthPassword(e.target.value);
                      if (authError) setAuthError(null);
                    }}
                    placeholder="••••••••"
                    className={`w-full pl-3.5 pr-11 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    aria-pressed={showPassword}
                    className="absolute right-1 top-1/2 -translate-y-1/2 inline-flex h-8 w-8 items-center justify-center rounded-md text-muted hover:text-foreground"
                  >
                    {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
              </div>

              <button
                type="submit"
                disabled={authLoading}
                className="w-full bg-accent hover:bg-accent-hover disabled:opacity-60 text-on-accent py-2.5 rounded-lg text-sm font-semibold transition shadow-sm flex items-center justify-center gap-2 cursor-pointer"
              >
                {authLoading ? (
                  <>
                    <RefreshCw size={15} className="animate-spin" />
                    Authenticating...
                  </>
                ) : (
                  "Sign In to Your Workspace"
                )}
              </button>

              <div className="text-center pt-2">
                <button
                  type="button"
                  onClick={() => {
                    setAuthError(null);
                    setAuthView("register");
                  }}
                  className="text-xs text-muted hover:text-accent-text"
                >
                  Don&apos;t have an account? <span className="font-semibold text-accent-text">Create one</span>
                </button>
              </div>
            </form>
          )}

          {authView === "register" && (
            <form onSubmit={handleRegister} className="space-y-4">
              <div>
                <label htmlFor="register-full-name" className="text-xs font-semibold block mb-1">Full Legal Name</label>
                <input
                  id="register-full-name"
                  autoComplete="name"
                  type="text"
                  required
                  value={authFullName}
                  onChange={(e) => setAuthFullName(e.target.value)}
                  placeholder="e.g. Alex Morgan"
                  className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="register-display-name" className="text-xs font-semibold block mb-1">Profile Name</label>
                  <input
                    id="register-display-name"
                  autoComplete="nickname"
                  type="text"
                    value={authDisplayName}
                    onChange={(e) => setAuthDisplayName(e.target.value)}
                    placeholder="e.g. Alex"
                    className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                  />
                </div>
                <div>
                  <label htmlFor="register-username" className="text-xs font-semibold block mb-1">Username</label>
                  <input
                    id="register-username"
                  autoComplete="username"
                  type="text"
                    value={authUsername}
                    onChange={(e) => setAuthUsername(e.target.value)}
                    placeholder="alexm"
                    className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                  />
                </div>
              </div>

              <div>
                <label htmlFor="register-email" className="text-xs font-semibold block mb-1">Email Address</label>
                <input
                  id="register-email"
                  autoComplete="email"
                  type="email"
                  required
                  value={authEmail}
                  onChange={(e) => setAuthEmail(e.target.value)}
                  placeholder="name@example.com"
                  className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                />
              </div>

              <div>
                <label htmlFor="register-password" className="text-xs font-semibold block mb-1">Password (8+ characters)</label>
                <input
                  id="register-password"
                  type="password"
                  required
                  minLength={8}
                  autoComplete="new-password"
                  value={authPassword}
                  onChange={(e) => setAuthPassword(e.target.value)}
                  placeholder="••••••••"
                  className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                />
              </div>

              <button
                type="submit"
                className="w-full bg-accent hover:bg-accent-hover text-on-accent py-2.5 rounded-lg text-sm font-semibold transition shadow-sm"
              >
                Create Account
              </button>

              <div className="text-center pt-2">
                <button
                  type="button"
                  onClick={() => setAuthView("login")}
                  className="text-xs text-muted hover:text-accent-text"
                >
                  Already have an account? <span className="font-semibold text-accent-text">Sign In</span>
                </button>
              </div>
            </form>
          )}

          {authView === "forgot" && (
            <form onSubmit={handleForgotPassword} className="space-y-4">
              <h2 className="text-base font-bold">Reset Password</h2>
              <p className="text-xs text-muted">Enter your account email to receive reset instructions.</p>
              <div>
                <label htmlFor="forgot-email" className="text-xs font-semibold block mb-1">Account Email</label>
                <input
                  id="forgot-email"
                  autoComplete="email"
                  type="email"
                  required
                  value={authEmail}
                  onChange={(e) => setAuthEmail(e.target.value)}
                  placeholder="name@example.com"
                  className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                />
              </div>
              <button
                type="submit"
                className="w-full bg-accent hover:bg-accent-hover text-on-accent py-2.5 rounded-lg text-sm font-semibold transition"
              >
                Send Password Reset Email
              </button>
              <button
                type="button"
                onClick={() => setAuthView("login")}
                className="w-full text-xs text-muted hover:underline"
              >
                Back to Sign In
              </button>
            </form>
          )}

          {authView === "reset" && (
            <form onSubmit={handleConfirmReset} className="space-y-4">
              <h2 className="text-base font-bold">Set New Password</h2>
              <div>
                <label htmlFor="reset-password" className="text-xs font-semibold block mb-1">New Password (8+ characters)</label>
                <input
                  id="reset-password"
                  type="password"
                  required
                  minLength={8}
                  autoComplete="new-password"
                  value={newPasswordInput}
                  onChange={(e) => setNewPasswordInput(e.target.value)}
                  placeholder="••••••••"
                  className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                />
              </div>
              <button
                type="submit"
                className="w-full bg-accent hover:bg-accent-hover text-on-accent py-2.5 rounded-lg text-sm font-semibold transition"
              >
                Confirm New Password
              </button>
            </form>
          )}

          {notification && (
            <div
              role={notification.type === "error" ? "alert" : "status"}
              className={`text-xs p-3 rounded-lg border font-medium ${
                notification.type === "error"
                  ? "bg-danger-soft text-danger border-danger/30"
                  : "bg-accent-soft text-accent-text border-accent/30"
              }`}
            >
              {notification.message}
            </div>
          )}
        </div>
      </div>
    );
  }

  const displayName = user.display_name || user.full_name || "Scholar";
  const profileCompleteness = computeProfileCompleteness(profile, skillRecords);
  const userInitials = displayName.split(" ").map((n: string) => n[0]).join("").toUpperCase().slice(0, 2);

  return (
    <div className="flex h-dvh min-h-dvh font-sans antialiased overflow-hidden bg-canvas text-foreground">
      {mobileNavOpen && (
        <button
          type="button"
          aria-label="Close navigation menu"
          onClick={() => setMobileNavOpen(false)}
          className="fixed inset-0 z-40 bg-[var(--overlay)] lg:hidden"
        />
      )}
      {/* Sidebar Navigation */}
      <aside className={`fixed inset-y-0 left-0 z-50 w-64 ${mobileNavOpen ? "translate-x-0" : "-translate-x-full"} lg:relative lg:translate-x-0 ${theme === "dark" ? "bg-sidebar border-ui-border" : "bg-sidebar border-ui-border"} text-on-accent flex flex-col justify-between shrink-0 shadow-xl border-r transition-transform duration-200`}>
        <div className="min-h-0 overflow-y-auto">
          <div className="p-6 border-b border-ui-border flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="h-9 w-9 rounded-lg bg-accent flex items-center justify-center font-bold text-lg text-on-accent shadow-md">
                S
              </div>
              <div>
                <span className="font-bold text-lg tracking-tight block">SavemyIT</span>
                <span className="text-[11px] text-on-accent/70 uppercase font-semibold tracking-wider">Application Agent</span>
              </div>
            </div>
            <button
              type="button"
              onClick={toggleTheme}
              title="Toggle Theme"
              aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
              className="p-1.5 rounded-lg text-on-accent/70 hover:text-on-accent hover:bg-sidebar-hover transition"
            >
              {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            </button>
          </div>

          <nav className="p-4 space-y-1" onClickCapture={() => setMobileNavOpen(false)}>
            <button
              onClick={() => setActiveTab("dashboard")}
              aria-current={activeTab === "dashboard" ? "page" : undefined}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === "dashboard" ? "bg-accent text-on-accent" : "text-on-accent/75 hover:bg-sidebar-hover hover:text-on-accent"
              }`}
            >
              <LayoutDashboard size={18} />
              Dashboard
            </button>

            <button
              onClick={() => setActiveTab("profile")}
              aria-current={activeTab === "profile" ? "page" : undefined}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === "profile" ? "bg-accent text-on-accent" : "text-on-accent/75 hover:bg-sidebar-hover hover:text-on-accent"
              }`}
            >
              <User size={18} />
              Professional Identity
            </button>

            <button
              onClick={() => setActiveTab("opportunities")}
              aria-current={activeTab === "opportunities" || activeTab === "opportunity-detail" ? "page" : undefined}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === "opportunities" || activeTab === "opportunity-detail" ? "bg-accent text-on-accent" : "text-on-accent/75 hover:bg-sidebar-hover hover:text-on-accent"
              }`}
            >
              <Compass size={18} />
              Opportunity Finder
            </button>

            <button
              onClick={() => setActiveTab("preferences")}
              aria-current={activeTab === "preferences" ? "page" : undefined}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === "preferences" ? "bg-accent text-on-accent" : "text-on-accent/75 hover:bg-sidebar-hover hover:text-on-accent"
              }`}
            >
              <MapPin size={18} />
              Internship Preferences
            </button>

            <button
              onClick={() => setActiveTab("documents")}
              aria-current={activeTab === "documents" ? "page" : undefined}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === "documents" ? "bg-accent text-on-accent" : "text-on-accent/75 hover:bg-sidebar-hover hover:text-on-accent"
              }`}
            >
              <FileText size={18} />
              Document Vault
            </button>

            <button
              onClick={() => setActiveTab("applications")}
              aria-current={activeTab === "applications" || activeTab === "application-studio" ? "page" : undefined}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === "applications" || activeTab === "application-studio" ? "bg-accent text-on-accent" : "text-on-accent/75 hover:bg-sidebar-hover hover:text-on-accent"
              }`}
            >
              <Briefcase size={18} />
              Application Studio
            </button>

            <button
              onClick={() => setActiveTab("safety")}
              aria-current={activeTab === "safety" ? "page" : undefined}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === "safety" ? "bg-accent text-on-accent" : "text-on-accent/75 hover:bg-sidebar-hover hover:text-on-accent"
              }`}
            >
              <ShieldCheck size={18} />
              Approval & Safety Gate
            </button>

            <button
              onClick={() => setActiveTab("settings")}
              aria-current={activeTab === "settings" ? "page" : undefined}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === "settings" ? "bg-accent text-on-accent" : "text-on-accent/75 hover:bg-sidebar-hover hover:text-on-accent"
              }`}
            >
              <Settings size={18} />
              Settings
            </button>
          </nav>
        </div>

        {/* Display Name and User Profile Card */}
        <div className="p-4 border-t border-ui-border bg-sidebar-footer flex items-center justify-between">
          <div className="flex items-center gap-3 truncate">
            <div className="h-9 w-9 rounded-full bg-accent text-on-accent font-bold flex items-center justify-center text-xs shadow">
              {userInitials}
            </div>
            <div className="truncate text-xs">
              <p className="font-semibold text-on-accent truncate">{displayName}</p>
              <p className="text-on-accent/70 truncate">{user.username ? `@${user.username}` : user.email}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            title="Sign Out"
            aria-label="Sign out"
            className="text-on-accent/70 hover:text-on-accent hover:bg-sidebar-hover rounded-md transition p-1.5"
          >
            <LogOut size={16} />
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <main className="min-w-0 flex-1 flex flex-col overflow-y-auto">
        {/* Top Bar */}
        <header className={`sticky top-0 z-30 min-h-16 border-b px-3 sm:px-5 lg:px-8 flex items-center justify-between gap-3 shrink-0 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              aria-label="Open navigation menu"
              aria-expanded={mobileNavOpen}
              onClick={() => setMobileNavOpen(true)}
              className="lg:hidden inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-lg text-muted hover:bg-surface-inset"
            >
              <Menu size={20} />
            </button>
            <h1 className="text-base sm:text-lg font-semibold truncate">
              {TAB_TITLES[activeTab] ?? activeTab.replace("-", " ")}
            </h1>
            <span className="hidden sm:inline-flex"><Badge tone="success" dot>Account active</Badge></span>
          </div>

          <div className="flex items-center gap-2 sm:gap-4 min-w-0">
            {notification && (
              <div
                role={notification.type === "error" ? "alert" : "status"}
                className={`text-xs px-3 py-1.5 rounded-md border font-medium ${
                  notification.type === "error"
                    ? "bg-danger-soft text-danger border-danger/30"
                    : "bg-accent-soft text-accent-text border-accent/30"
                }`}
              >
                {notification.message}
              </div>
            )}
            <div className="hidden sm:flex items-center gap-2 text-xs font-semibold min-w-0">
              <span className="text-muted whitespace-nowrap">Signed in as:</span>
              <span className="text-accent-text font-bold truncate max-w-40">{displayName}</span>
            </div>
          </div>
        </header>

        {/* Tab View Container */}
        <div className="p-3 sm:p-5 lg:p-8 max-w-7xl w-full min-w-0 mx-auto space-y-5 sm:space-y-6">
          {/* TAB: DASHBOARD */}
          {activeTab === "dashboard" && (
            <div className="space-y-6">
              <div className={`rounded-xl p-4 sm:p-6 border shadow-sm flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                <div>
                  <h2 className="text-xl font-bold">Welcome back, {displayName}</h2>
                  <p className="text-sm text-muted mt-1">
                    Find internship and SIWES listings from employer sources, keep your professional identity current, and prepare applications that you approve and then submit on the employer&apos;s own site.
                  </p>
                </div>
                <button
                  onClick={() => setActiveTab("opportunities")}
                  className="shrink-0 whitespace-nowrap bg-accent hover:bg-accent-hover text-on-accent px-4 py-2 rounded-lg text-sm font-medium transition shadow-sm"
                >
                  Explore Live Opportunities
                </button>
              </div>

              {/* Metrics */}
              <div className="grid grid-cols-4 gap-4">
                <div className={`p-5 rounded-xl border shadow-sm ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                  <p className="text-xs font-semibold text-muted uppercase tracking-wider">Profile Status</p>
                  <p className="text-2xl font-bold mt-2">{profileCompleteness.percentage}%</p>
                  <p className="text-xs text-accent-text mt-1 font-medium">
                    {profileCompleteness.missing.length
                      ? `Missing: ${profileCompleteness.missing.slice(0, 3).join(", ")}${profileCompleteness.missing.length > 3 ? "…" : ""}`
                      : "Key sections completed"}
                  </p>
                </div>
                <div className={`p-5 rounded-xl border shadow-sm ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                  <p className="text-xs font-semibold text-muted uppercase tracking-wider">Discovered Roles</p>
                  <p className="text-2xl font-bold mt-2">{opportunities.length}</p>
                  <p className="text-xs text-muted mt-1">From the latest search</p>
                </div>
                <div className={`p-5 rounded-xl border shadow-sm ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                  <p className="text-xs font-semibold text-muted uppercase tracking-wider">Applications Prepared</p>
                  <p className="text-2xl font-bold mt-2">{applications.length}</p>
                  <p className="text-xs text-muted mt-1">Under strict user control</p>
                </div>
                <div className={`p-5 rounded-xl border shadow-sm ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                  <p className="text-xs font-semibold text-muted uppercase tracking-wider">Submitted</p>
                  <p className="text-2xl font-bold text-accent-text mt-2">
                    {applications.filter((a) => a.status === "Submitted").length}
                  </p>
                  <p className="text-xs text-accent-text mt-1 font-medium">Recorded by you after submitting externally</p>
                </div>
              </div>
            </div>
          )}

          {(activeTab === "profile" || activeTab === "preferences") && !profile && (
            <div role="alert" className="p-8 rounded-xl border border-ui-border bg-surface text-center space-y-3">
              <p className="text-sm font-semibold">Your profile could not be loaded.</p>
              <button
                type="button"
                onClick={() => void loadUserData()}
                className="bg-accent text-on-accent text-xs px-4 py-2 rounded-lg font-semibold"
              >
                Try again
              </button>
            </div>
          )}

          {/* TAB: PROFESSIONAL IDENTITY (EXPANDED FOR FORM AUTO-FILL) */}
          {activeTab === "profile" && profile && (
            <div className="space-y-6">
              <div className={`p-4 sm:p-6 rounded-xl border shadow-sm flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                <div>
                  <h2 className="text-lg font-bold">Expanded Professional Identity Profile</h2>
                  <p className="text-xs text-muted mt-0.5">
                    SavemyIT uses the details you save here to prepare form answers, cover letters and question drafts. Everything is self-reported unless you attach evidence.
                  </p>
                </div>
                <Badge tone={profileCompleteness.percentage === 100 ? "success" : "accent"} size="md" className="shrink-0">
                  Profile {profileCompleteness.percentage}% complete
                </Badge>
              </div>

              {/* Personal Information & Nigerian-Specific Identifiers */}
              <div className={`p-4 sm:p-6 rounded-xl border shadow-sm space-y-4 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                <h3 className="text-sm font-bold uppercase tracking-wider">A. Personal & Nigerian Identifiers</h3>
                <div className="grid grid-cols-3 gap-4 text-xs">
                  <label className="block">
                    <span className="font-semibold text-muted block mb-1">Full Legal Name</span>
                    <input
                      type="text"
                      value={profile.full_name || ""}
                      onChange={(e) => setProfile({ ...profile, full_name: e.target.value })}
                      className={`w-full px-3 py-1.5 border rounded ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                    />
                  </label>
                  <label className="block">
                    <span className="font-semibold text-muted block mb-1">State of Origin (Optional)</span>
                    <input
                      type="text"
                      placeholder="e.g. Ogun State"
                      value={profile.state_of_origin || ""}
                      onChange={(e) => setProfile({ ...profile, state_of_origin: e.target.value })}
                      className={`w-full px-3 py-1.5 border rounded ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                    />
                  </label>
                  <label className="block">
                    <span className="font-semibold text-muted block mb-1">LGA of Origin</span>
                    <input
                      type="text"
                      placeholder="e.g. Abeokuta South"
                      value={profile.lga_of_origin || ""}
                      onChange={(e) => setProfile({ ...profile, lga_of_origin: e.target.value })}
                      className={`w-full px-3 py-1.5 border rounded ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                    />
                  </label>
                  <label className="block">
                    <span className="font-semibold text-muted block mb-1">Current State of Residence</span>
                    <input
                      type="text"
                      value={profile.state_of_residence || ""}
                      onChange={(e) => setProfile({ ...profile, state_of_residence: e.target.value })}
                      className={`w-full px-3 py-1.5 border rounded ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                    />
                  </label>
                  <label className="block">
                    <span className="font-semibold text-muted block mb-1">WhatsApp / Phone Number</span>
                    <input
                      type="text"
                      value={profile.phone || ""}
                      onChange={(e) => setProfile({ ...profile, phone: e.target.value })}
                      className={`w-full px-3 py-1.5 border rounded ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                    />
                  </label>
                  <label className="block">
                    <span className="font-semibold text-muted block mb-1">Nationality</span>
                    <input
                      type="text"
                      placeholder="e.g. Nigerian"
                      value={profile.nationality || ""}
                      onChange={(e) => setProfile({ ...profile, nationality: e.target.value })}
                      className={`w-full px-3 py-1.5 border rounded ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                    />
                  </label>
                </div>
                <button
                  type="button"
                  onClick={handleSavePersonalInfo}
                  className="bg-accent text-on-accent text-xs px-3.5 py-1.5 rounded font-medium hover:bg-accent-hover transition"
                >
                  Save Personal Info
                </button>
              </div>

              {/* Academic Credentials */}
              <div className={`p-4 sm:p-6 rounded-xl border shadow-sm space-y-4 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                <h3 className="text-sm font-bold uppercase tracking-wider">B. Academic Information & CGPA</h3>
                <div className="space-y-2">
                  {(profile.education || []).map((edu) => (
                    <div key={edu.id} className={`p-3 rounded-lg border flex justify-between items-center text-xs ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface-inset border-ui-border"}`}>
                      <div>
                        <p className="font-bold">{edu.institution}</p>
                        <p className="text-muted">{edu.course}{edu.level ? ` • ${edu.level}` : ""} • Graduation: {edu.graduation_year || "Not stated"} • CGPA: {edu.gpa || "Not stated"}</p>
                      </div>
                      <Badge tone={edu.is_verified ? "info" : "neutral"} className="shrink-0">
                        {edu.is_verified ? "Verified" : edu.provenance === "self_reported" || !edu.provenance ? "Self-reported" : edu.provenance.replace(/_/g, " ")}
                      </Badge>
                    </div>
                  ))}
                </div>

                <div className={`p-4 rounded-lg border space-y-3 ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface-inset border-ui-border"}`}>
                  <p className="text-xs font-bold text-muted">Add Academic Record:</p>
                  <div className="grid grid-cols-2 gap-3">
                    <input
                      type="text"
                      aria-label="Institution"
                      placeholder="Institution (e.g. University of Lagos)"
                      value={newEduInst}
                      onChange={(e) => setNewEduInst(e.target.value)}
                      className={`px-3 py-1.5 border rounded text-xs ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}
                    />
                    <input
                      type="text"
                      aria-label="Course of study"
                      placeholder="Course of Study (e.g. Accounting)"
                      value={newEduCourse}
                      onChange={(e) => setNewEduCourse(e.target.value)}
                      className={`px-3 py-1.5 border rounded text-xs ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}
                    />
                    <input
                      type="text"
                      aria-label="Current level"
                      placeholder="Level (e.g. 300 Level, Undergraduate, HND)"
                      value={newEduLevel}
                      onChange={(e) => setNewEduLevel(e.target.value)}
                      className={`px-3 py-1.5 border rounded text-xs ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}
                    />
                    <input
                      type="text"
                      aria-label="Graduation year"
                      inputMode="numeric"
                      placeholder="Graduation Year (e.g. 2026)"
                      value={newEduYear}
                      onChange={(e) => setNewEduYear(e.target.value)}
                      className={`px-3 py-1.5 border rounded text-xs ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}
                    />
                  </div>
                  <button
                    onClick={handleAddEducation}
                    className="bg-sidebar text-on-accent text-xs px-3 py-1.5 rounded font-medium hover:bg-sidebar-hover transition"
                  >
                    Add Academic Record
                  </button>
                </div>
              </div>


              {/* Skills Section - Core Skills & Competencies Manager */}
              <div className={`p-4 sm:p-6 rounded-xl border shadow-sm space-y-4 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h3 className="text-sm font-bold uppercase tracking-wider">C. Core Skills &amp; Competencies</h3>
                  <button onClick={() => openAddSkillModal()} className="flex items-center gap-1.5 bg-accent text-on-accent text-xs px-3.5 py-1.5 rounded-lg font-semibold hover:bg-accent-hover transition shadow-sm"><Plus size={13} /> Add Skill</button>
                </div>
                {skillRecords.length > 0 && (<div className="flex flex-wrap gap-1.5">{["All","Technical","Digital","Professional","Soft","Industry-specific","Languages","Other"].map(cat => (<ChipButton key={cat} selected={skillFilter === cat} onClick={() => setSkillFilter(cat)}>{cat}</ChipButton>))}</div>)}
                {skillRecords.length === 0 ? (
                  <div className={`text-center py-10 rounded-xl border-2 border-dashed ${theme === "dark" ? "border-ui-border text-muted" : "border-ui-border text-muted"}`}>
                    <Award size={32} className="mx-auto mb-2 opacity-30" />
                    <p className="text-sm font-medium">No skills added yet</p>
                    <p className="text-xs mt-1 mb-3">Add technical, professional and soft skills to improve opportunity matching</p>
                    <button onClick={() => openAddSkillModal()} className="bg-accent text-on-accent text-xs px-4 py-2 rounded-lg font-semibold hover:bg-accent-hover transition">+ Add Your First Skill</button>
                  </div>
                ) : (
                  <div className="space-y-2">
                    {skillRecords.filter(s => skillFilter === "All" || s.category === skillFilter).map(skill => (
                      <div key={skill.id} className={`flex items-start justify-between p-3 rounded-lg border group transition ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface-inset border-ui-border"}`}>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="text-sm font-semibold">{skill.name}</span>
                            {skill.is_core && <Badge tone="accent">Core</Badge>}
                            <Badge tone={PROFICIENCY_TONES[skill.proficiency] ?? "neutral"}>{skill.proficiency}</Badge>
                            <Badge tone="outline">{skill.category}</Badge>
                          </div>
                          {skill.context_description && <p className="text-[11px] text-muted mt-1 truncate">{skill.context_description}</p>}
                          <div className="flex items-center gap-2 mt-1">
                            <Badge tone={skill.provenance_status === "evidence_uploaded" ? "warning" : skill.provenance_status === "verified" ? "info" : "neutral"}>{skill.provenance_status === "self_reported" ? "Self-reported" : skill.provenance_status === "evidence_uploaded" ? "Evidence attached" : skill.provenance_status === "verified" ? "Verified" : skill.provenance_status}</Badge>
                            {skill.years_of_experience != null && <span className="text-[11px] text-muted">{skill.years_of_experience}yr{skill.years_of_experience !== 1 ? "s" : ""}</span>}
                          </div>
                        </div>
                        <div className="flex items-center gap-1 ml-2 sm:opacity-0 sm:group-hover:opacity-100 sm:group-focus-within:opacity-100 transition">
                          <button onClick={() => openEditSkillModal(skill)} className="text-xs text-muted hover:text-accent-text px-2 py-1 rounded">Edit</button>
                          <button onClick={() => handleDeleteSkill(skill.id)} aria-label={`Remove skill ${skill.name}`} className="text-xs text-muted hover:text-danger px-2 py-1 rounded"><Trash2 size={12} /></button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
                <div className="pt-2"><p className="text-[11px] text-muted font-medium mb-2">Quick-add common skills:</p><div className="flex flex-wrap gap-1.5">{["Python","SQL","Excel","Communication","Leadership","Teamwork","Problem-solving","Microsoft Office","Data Analysis","Research","Project Management","Financial Modeling","AutoCAD","Legal Research","Public Health"].map(suggestion => { const already = skillRecords.some(s => s.name.toLowerCase() === suggestion.toLowerCase()); return (<ChipButton key={suggestion} onClick={() => openAddSkillModal({ name: suggestion })} disabled={already} tone={already ? "accent" : "neutral"} ariaLabel={already ? `${suggestion} is already in your profile` : `Add ${suggestion}`}>{already ? "✓ " : "+ "}{suggestion}</ChipButton>); })}</div></div>
              </div>

              {/* D. Social & Professional Profile Intelligence */}
              <div className={`p-4 sm:p-6 rounded-xl border shadow-sm space-y-4 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="text-sm font-bold uppercase tracking-wider">D. Social &amp; Professional Profiles</h3>
                    <p className="text-[11px] text-muted mt-0.5">Link your professional profiles. SavemyIT will request your permission before analysing any profile.</p>
                  </div>
                  <button onClick={() => setShowSocialModal(true)} className="flex items-center gap-1.5 bg-accent text-on-accent text-xs px-3.5 py-1.5 rounded-lg font-semibold hover:bg-accent-hover transition shadow-sm">
                    <Plus size={13} /> Add Profile
                  </button>
                </div>

                {socialProfiles.length === 0 ? (
                  <div className={`text-center py-10 rounded-xl border-2 border-dashed ${theme === "dark" ? "border-ui-border text-muted" : "border-ui-border text-muted"}`}>
                    <Link size={28} className="mx-auto mb-2 opacity-30" />
                    <p className="text-sm font-medium">No social profiles linked</p>
                    <p className="text-xs mt-1 mb-3">Link your LinkedIn, GitHub, or other profiles to help SavemyIT understand your professional background.</p>
                    <button onClick={() => setShowSocialModal(true)} className="bg-accent text-on-accent text-xs px-4 py-2 rounded-lg font-semibold hover:bg-accent-hover transition">+ Link Your First Profile</button>
                  </div>
                ) : (
                  <div className="space-y-2">
                    {socialProfiles.map(sp => (
                      <div key={sp.id} className={`flex items-start justify-between p-3 rounded-lg border group transition ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface-inset border-ui-border"}`}>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="text-sm font-semibold">{sp.platform}</span>
                            {socialConnectionStateBadge(sp.connection_state)}
                            {sp.username && <span className="text-[11px] text-muted">@{sp.username}</span>}
                          </div>
                          <a href={sp.url} target="_blank" rel="noopener noreferrer" className="touch-target text-[11px] text-accent-text hover:underline truncate block mt-0.5 leading-10 sm:leading-normal">{sp.url}</a>
                          {sp.consent_given && sp.consent_given_at && (
                            <p className="text-[11px] text-muted mt-1">Consent granted {new Date(sp.consent_given_at).toLocaleDateString()}</p>
                          )}
                          {sp.connection_state === "awaiting_permission" && (
                            <p className="text-[11px] text-warning mt-1 bg-warning-soft px-2 py-1 rounded">Analysis requires platform API credentials. You will be notified when this becomes available.</p>
                          )}
                        </div>
                        <div className="flex items-center gap-1 ml-3 shrink-0">
                          {!sp.consent_given && (
                            <button
                              onClick={() => handleGrantSocialConsent(sp.id)}
                              disabled={socialConsentPending === sp.id}
                              className="text-[11px] bg-warning-soft text-warning border border-warning/30 px-2 py-1 rounded font-medium hover:bg-warning-soft transition"
                            >
                              {socialConsentPending === sp.id ? "..." : "Grant Consent"}
                            </button>
                          )}
                          <button onClick={() => handleDeleteSocialProfile(sp.id, sp.platform)} aria-label={`Remove ${sp.platform} profile link`} className="sm:opacity-0 sm:group-hover:opacity-100 focus:opacity-100 text-xs text-muted hover:text-danger px-2 py-1 rounded transition">
                            <Trash2 size={12} />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
                <p className="text-[11px] text-muted border-t pt-3">
                  SavemyIT never stores your social media passwords. Analysis only begins after you grant explicit consent and platform API access is configured.
                </p>
              </div>
            </div>
          )}

          {/* TAB: OPPORTUNITY FINDER (FIXED REAL SEARCH BUTTON, DISCIPLINE FILTER & LOCATION DROPDOWNS) */}
          {activeTab === "opportunities" && (
            <div className="space-y-6">
              <div className={`p-5 rounded-xl border shadow-sm space-y-4 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-2">
                    <MapPin className="text-accent-text" size={18} />
                    <span className="text-sm font-bold">Nigeria & Global Multi-Disciplinary Search</span>
                  </div>
                  <button
                    onClick={handleUseCurrentLocation}
                    className="text-xs bg-accent-soft text-accent-text border border-accent/40 hover:bg-accent hover:text-foreground px-3 py-1.5 rounded-lg font-semibold transition flex items-center gap-1.5 shadow-sm"
                  >
                    <Navigation size={13} /> Use My Current Location
                  </button>
                </div>

                {geoStatus && (
                  <p className="text-[11px] text-muted bg-surface-inset p-2 rounded border border-ui-border">
                    {geoStatus}
                  </p>
                )}

                {/* Search Bar + Discipline Selector */}
                <div className="grid grid-cols-2 gap-3">
                  <div className="relative">
                    <Search className="absolute left-3.5 top-2.5 text-muted" size={16} />
                    <input
                      type="text"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      aria-label="Search by role title or company"
                      placeholder="Role title or company (e.g. Advisory, Agronomy, Engineering)..."
                      className={`w-full pl-10 pr-4 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                    />
                  </div>

                  <div>
                    <select
                      aria-label="Discipline"
                      value={selectedDiscipline}
                      onChange={(e) => setSelectedDiscipline(e.target.value)}
                      className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                    >
                      {DISCIPLINES.map((d) => (
                        <option key={d} value={d}>{d}</option>
                      ))}
                    </select>
                  </div>
                </div>

                {/* Dependent Cascading Location Dropdowns */}
                <div className="grid grid-cols-3 gap-3">
                  <div>
                    <label htmlFor="finder-country" className="text-[11px] font-semibold text-muted block mb-1">Country</label>
                    <select
                      id="finder-country"
                      value={selectedCountry}
                      onChange={(e) => handleCountryChange(e.target.value)}
                      className={`w-full px-3 py-1.5 border rounded-lg text-xs ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                    >
                      <option value="">All Countries</option>
                      {Object.keys(locationTree).map((c) => (
                        <option key={c} value={c}>{c}</option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label htmlFor="finder-region" className="text-[11px] font-semibold text-muted block mb-1">State / Region</label>
                    <select
                      id="finder-region"
                      value={selectedRegion}
                      disabled={!selectedCountry}
                      onChange={(e) => handleRegionChange(e.target.value)}
                      className={`w-full px-3 py-1.5 border rounded-lg text-xs disabled:opacity-50 ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                    >
                      <option value="">All Regions</option>
                      {selectedCountry &&
                        Object.keys(locationTree[selectedCountry] || {}).map((r) => (
                          <option key={r} value={r}>{r}</option>
                        ))}
                    </select>
                  </div>

                  <div>
                    <label htmlFor="finder-city" className="text-[11px] font-semibold text-muted block mb-1">City</label>
                    <select
                      id="finder-city"
                      value={selectedCity}
                      disabled={!selectedRegion}
                      onChange={(e) => handleCityChange(e.target.value)}
                      className={`w-full px-3 py-1.5 border rounded-lg text-xs disabled:opacity-50 ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                    >
                      <option value="">All Cities</option>
                      {selectedCountry &&
                        selectedRegion &&
                        (locationTree[selectedCountry]?.[selectedRegion] || []).map((city: string) => (
                          <option key={city} value={city}>{city}</option>
                        ))}
                    </select>
                  </div>
                </div>

                {/* WORKING SEARCH BUTTON TRIGGER */}

                {/* Undergraduate-only filter toggle (Issue 8) */}
                <div className="flex flex-col items-start gap-1 sm:flex-row sm:items-center sm:gap-3 py-2 px-3 rounded-lg bg-accent-soft border border-accent/30">
                  <button
                    type="button"
                    role="switch"
                    aria-checked={undergraduateOnly}
                    onClick={() => setUndergraduateOnly(v => !v)}
                    className="flex items-center gap-2 cursor-pointer select-none"
                  >
                    <span
                      aria-hidden="true"
                      className={`relative inline-flex h-5 w-9 items-center rounded-full transition-colors ${undergraduateOnly ? "bg-accent" : "bg-surface-inset"}`}
                    >
                      <span className={`inline-block h-3.5 w-3.5 transform rounded-full bg-surface shadow transition-transform ${undergraduateOnly ? "translate-x-5" : "translate-x-1"}`} />
                    </span>
                    <span className="text-xs font-semibold text-accent-text">Undergraduate Internships Only</span>
                  </button>
                  <span className="text-[11px] text-muted sm:flex-1">Restrict results to SIWES placements and undergraduate internships. Toggle off to see all opportunity types.</span>
                </div>
                <div className="grid grid-cols-2 gap-3 items-end">
                  <label className="text-xs font-semibold">
                    Listing status
                    <select
                      value={availabilityFilter}
                      onChange={(e) => setAvailabilityFilter(e.target.value)}
                      className={`mt-1 w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                    >
                      <option value="verified">Verified employer sources</option>
                      <option value="all">All records, including unverified</option>
                      <option value="open">Currently open</option>
                      <option value="evergreen_program">Evergreen programmes</option>
                      <option value="evergreen_portal">Career portals</option>
                      <option value="closed">Closed programmes</option>
                      <option value="unverified">Unverified listings</option>
                    </select>
                  </label>
                  <p className="text-xs text-muted pb-2">Open roles and evergreen sources are labeled separately. Confirm eligibility and availability on the employer page.</p>
                </div>
                <div className="flex justify-between items-center pt-2 border-t border-ui-border">
                  <div className="text-xs text-muted">
                    {lastSearchTime && `Last search executed at ${lastSearchTime}`}
                  </div>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={handleClearFilters}
                      disabled={!filtersActive}
                      title={filtersActive ? undefined : "No filters to clear"}
                      className="px-3 py-1.5 border rounded-lg text-xs hover:bg-surface-inset transition disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                      Clear Filters
                    </button>
                    <button
                      onClick={handleSearchOpportunities}
                      disabled={searchLoading}
                      className="bg-accent hover:bg-accent-hover text-on-accent text-xs px-5 py-2 rounded-lg font-semibold transition flex items-center gap-1.5 shadow-sm"
                    >
                      {searchLoading ? (
                        <>
                          <RefreshCw className="animate-spin" size={13} /> Searching Live Feeds...
                        </>
                      ) : (
                        <>
                          <Search size={13} /> Search Opportunities
                        </>
                      )}
                    </button>
                  </div>
                </div>
              </div>

              {/* Opportunities Grid / Empty States */}
              {opportunitiesLoading ? (
                <div role="status" className={`p-8 rounded-xl border text-center text-sm text-muted ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                  Checking official employer pages and live opportunity sources…
                </div>
              ) : opportunityError ? (
                <div role="alert" className={`p-8 rounded-xl border text-center space-y-3 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                  <AlertTriangle className="mx-auto text-warning" size={28} />
                  <h3 className="text-base font-bold">Opportunity sources are unavailable</h3>
                  <p className="text-xs text-muted">{opportunityError} Saved source links remain in your account; no sample listings are substituted.</p>
                  <button onClick={handleSearchOpportunities} className="bg-accent text-on-accent text-xs px-4 py-2 rounded-lg font-semibold">Try again</button>
                </div>
              ) : visibleOpportunities.length === 0 ? (
                <div className={`p-12 rounded-xl border text-center space-y-3 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                  <AlertTriangle className="mx-auto text-warning" size={32} />
                  <h3 className="text-base font-bold">{availabilityFilter === "all" ? "No source listings found for your search." : `No ${availabilityLabels[availabilityFilter]?.toLowerCase() || "matching"} records found.`}</h3>
                  <p className="text-xs text-muted max-w-md mx-auto">
                    The source may have no matching listings right now. Broaden your search or clear location constraints. SavemyIT does not substitute demo records for unavailable feeds.
                  </p>
                  <button
                    onClick={handleClearFilters}
                    className="bg-sidebar text-on-accent text-xs px-4 py-2 rounded-lg font-semibold hover:bg-sidebar-hover transition"
                  >
                    Reset All Filters
                  </button>
                </div>
              ) : (
                <div className="grid grid-cols-2 gap-4">
                  {visibleOpportunities.map((opp) => {
                    const status = getAvailabilityStatus(opp);
                    const industry = isSpecified(opp.industry) ? opp.industry : null;
                    return (
                    <article
                      key={opp.id}
                      className="min-w-0 p-4 sm:p-6 rounded-xl border border-ui-border bg-surface shadow-sm flex flex-col justify-between gap-4 hover:border-accent/50 transition-colors"
                    >
                      <div className="min-w-0 space-y-3">
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div className="flex flex-wrap gap-1.5 min-w-0">
                            <Badge tone={AVAILABILITY_TONES[status] ?? "neutral"} dot>{availabilityLabels[status]}</Badge>
                            {opp.category && opp.category !== "Opportunity" && <Badge tone="outline">{opp.category}</Badge>}
                            {industry && <Badge tone="accent">{industry}</Badge>}
                          </div>
                          <span className="text-xs text-muted font-medium whitespace-nowrap">{formatDeadline(opp.deadline)}</span>
                        </div>
                        <div className="min-w-0">
                          <h3 className="text-base font-bold leading-snug break-words">{opp.title}</h3>
                          <p className="text-sm font-medium text-muted mt-1 break-words">{opp.organization} • {opp.location}</p>
                          <a href={opp.discovery_metadata?.original_post_url || opp.url} target="_blank" rel="noreferrer" className="touch-target inline-flex items-center gap-1 mt-1 text-xs font-semibold text-accent-text hover:underline break-all">{opp.source || "Original source"} <ExternalLink size={12} className="shrink-0" /></a>
                        </div>
                        <p className="text-xs text-muted line-clamp-3 leading-relaxed break-words">{opp.description}</p>
                        <dl className="text-xs space-y-1">
                          <div className="flex flex-wrap gap-x-1">
                            <dt className="font-semibold text-foreground">Eligibility:</dt>
                            <dd className="text-muted">{opp.eligible_levels?.length ? opp.eligible_levels.join(", ") : "Check the employer listing"}</dd>
                          </div>
                          {opp.requirements?.length ? (
                            <div className="flex flex-wrap gap-x-1">
                              <dt className="font-semibold text-foreground">Employer requirements:</dt>
                              <dd className="text-muted line-clamp-2">{opp.requirements.slice(0, 2).join(" ")}</dd>
                            </div>
                          ) : null}
                        </dl>
                        {(opp.preferred_skills || []).length > 0 && (
                          <div className="flex flex-wrap gap-1.5" aria-label="Skills listed by the source">
                            {(opp.preferred_skills || []).slice(0, 4).map((s: string) => <Badge key={s}>{s}</Badge>)}
                          </div>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center justify-between gap-3 pt-4 border-t border-ui-border">
                        <span className="text-xs font-medium text-muted">{opp.compensation || "Compensation not stated"}</span>
                        {(() => {
                          const externalUrl = status.startsWith("evergreen_")
                            ? opp.url
                            : (opp.discovery_metadata?.original_post_url || opp.url);
                          const externalLabel = status === "evergreen_portal"
                            ? "Open careers portal"
                            : opp.url.includes("forms.office.com")
                              ? "Open official application form"
                              : status === "unverified"
                                ? "Review original listing"
                                : "Open original listing";
                          return (
                            <div className="flex flex-wrap items-center gap-2">
                              {status === "closed" ? (
                                <span className="text-xs text-muted">Applications closed</span>
                              ) : (
                                <>
                                  <button
                                    type="button"
                                    onClick={() => handleSelectOpportunity(opp)}
                                    className="inline-flex min-h-10 items-center justify-center rounded-lg border border-ui-border px-3 py-2 text-xs font-semibold text-foreground hover:bg-surface-inset hover:border-accent/50 transition"
                                  >
                                    Inspect
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => void handleCreateApp(opp.id)}
                                    disabled={creatingAppId === opp.id}
                                    className="inline-flex min-h-10 items-center justify-center gap-1.5 rounded-lg bg-sidebar hover:bg-sidebar-hover disabled:opacity-60 text-on-accent px-3.5 py-2 text-xs font-semibold transition"
                                  >
                                    <Briefcase size={13} aria-hidden="true" />
                                    {creatingAppId === opp.id ? "Opening…" : "Application Studio"}
                                  </button>
                                </>
                              )}
                              <a
                                href={externalUrl}
                                target="_blank"
                                rel="noopener noreferrer"
                                aria-label={externalLabel}
                                title={externalLabel}
                                className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-ui-border text-muted hover:text-accent-text hover:border-accent/60 hover:bg-surface-inset transition"
                              >
                                <ArrowUpRight size={17} aria-hidden="true" />
                              </a>
                            </div>
                          );
                        })()}
                      </div>
                    </article>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* TAB: OPPORTUNITY DETAIL & APPLICATION FORM AUTO-FILL ASSISTANT */}
          {activeTab === "opportunity-detail" && selectedOpp && (
            <div className="space-y-6">
              <button
                onClick={() => setActiveTab("opportunities")}
                className="text-xs text-muted hover:text-foreground font-medium flex items-center gap-1"
              >
                ← Back to Opportunity Finder
              </button>

              <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
                <div className={`xl:col-span-2 min-w-0 p-4 sm:p-6 rounded-xl border shadow-sm space-y-6 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                  <div>
                    <span className="text-xs font-semibold text-accent-text uppercase">{selectedOpp.organization}</span>
                    <h2 className="text-xl font-bold mt-1">{selectedOpp.title}</h2>
                    <p className="text-sm text-muted mt-1">
                      {selectedOpp.location}{selectedOpp.duration ? ` • ${selectedOpp.duration}` : ""} • {formatDeadline(selectedOpp.deadline)}
                    </p>
                  </div>

                  <div>
                    <h4 className="text-xs font-semibold text-muted uppercase tracking-wider mb-2">Description</h4>
                    <p className="text-sm leading-relaxed text-muted">{selectedOpp.description}</p>
                  </div>

                  {/* AUTOMATIC APPLICATION FORM MAPPING ASSISTANT */}
                  {/* AUTOMATIC APPLICATION FORM MAPPING ASSISTANT - with contextual Add to Profile */}
                  <div className="p-4 rounded-xl border border-ui-border bg-surface-inset space-y-3">
                    <div className="flex flex-wrap justify-between items-center gap-2">
                      <h4 className="text-xs font-bold uppercase tracking-wider text-accent-text">Application Readiness</h4>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold text-accent-text">{formPrepResult ? `${formPrepResult.completeness_percentage}% of required fields filled` : matchLoading ? "Checking…" : "Unavailable"}</span>
                        <button onClick={refreshOpportunityAssessment} disabled={skillsLoading} className="text-[11px] text-muted hover:text-accent-text flex items-center gap-1 transition"><RefreshCw size={10} className={skillsLoading ? "animate-spin" : ""} /> Refresh</button>
                      </div>
                    </div>
                    <div className="space-y-2 text-xs">
                      {formPrepResult?.mapped_fields?.map((field) => (
                        <div key={field.field_name} className={`p-2.5 rounded-lg border ${field.is_missing ? "bg-danger-soft border-danger/30" : "bg-surface border-ui-border"}`}>
                          <div className="flex flex-wrap justify-between items-start gap-2">
                            <div className="flex-1 min-w-0 break-words">
                              <span className="font-semibold block">{field.field_label}</span>
                              <span className="text-muted font-mono text-[11px]">{field.prefilled_value || <em className="not-italic text-danger">Missing from profile</em>}</span>
                            </div>
                            {field.is_missing ? (
                              <button
                                onClick={() => {
                                  if (field.field_name === "skills") { openAddSkillModal({}); }
                                  else if (field.field_name === "phone") { openContextModal("phone", "Phone Number"); }
                                  else if (field.field_name === "availability") { openContextModal("availability", "availability_start"); }
                                  else if (["institution","course","graduation_year","current_level"].includes(field.field_name)) { openContextModal("education", field.field_label); }
                                  else { setActiveTab("profile"); }
                                }}
                                className="text-xs bg-accent text-on-accent px-3 py-1.5 rounded-md font-semibold hover:bg-accent-hover transition max-w-full text-left"
                              >+ Add {field.field_label}</button>
                            ) : (
                              field.prefilled_value
                                ? <Badge tone="success">{field.source_provenance}</Badge>
                                : <Badge tone="outline">Optional · not in profile</Badge>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="pt-2 flex flex-wrap items-center gap-3">
                    <button
                      type="button"
                      onClick={() => void handleCreateApp(selectedOpp.id)}
                      disabled={creatingAppId === selectedOpp.id}
                      className="inline-flex min-h-10 items-center gap-2 bg-accent hover:bg-accent-hover disabled:opacity-60 text-on-accent px-5 py-2.5 rounded-lg text-sm font-semibold transition shadow-sm"
                    >
                      <Briefcase size={15} aria-hidden="true" />
                      {creatingAppId === selectedOpp.id ? "Opening Application Studio…" : "Open in Application Studio"}
                    </button>
                    <a
                      href={selectedOpp.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      aria-label="Open original listing"
                      title="Open original listing"
                      className="inline-flex h-10 w-10 shrink-0 items-center justify-center border border-ui-border rounded-lg text-muted hover:text-accent-text hover:border-accent/60 hover:bg-surface-inset transition"
                    >
                      <ArrowUpRight size={17} aria-hidden="true" />
                    </a>
                  </div>
                </div>

                {/* Match Evaluation with Missing Skills Add-to-Profile */}
                <div className={`p-4 sm:p-6 rounded-xl border shadow-sm space-y-5 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                  <h3 className="text-sm font-bold uppercase tracking-wider">Algorithmic Fit Assessment</h3>
                  <MatchAssessment
                    match={matchResult}
                    loading={matchLoading}
                    onAddSkill={(skill) => openAddSkillModal({ name: skill, category: "Technical" })}
                  />
                </div>
              </div>
            </div>
          )}

          {/* TAB: INTERNSHIP PREFERENCES (MULTI-LOCATION REMOVABLE CHIPS) */}
          {activeTab === "preferences" && profile && (
            <div className={`p-4 sm:p-6 rounded-xl border shadow-sm space-y-6 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
              <div>
                <h2 className="text-lg font-bold">Internship Multi-Location Preferences</h2>
                <p className="text-xs text-muted mt-0.5">
                  Configure multiple target locations (e.g. resident in Abeokuta, targeting Lagos/London, open to remote and relocation).
                </p>
              </div>

              {/* Removable Location Chips */}
              <div className="space-y-2">
                <p className="text-xs font-bold">Active Internship Targets:</p>
                <div className="flex flex-wrap gap-2">
                  {(profile.preferences?.locations || []).length === 0 && (
                    <p className="text-xs text-muted">No preferred locations yet. Add one below.</p>
                  )}
                  {(profile.preferences?.locations || []).map((loc, idx) => {
                    const label = [loc.city, loc.region, loc.country].filter(Boolean).join(", ");
                    return (
                      <span
                        key={`${label}-${idx}`}
                        className="inline-flex max-w-full items-center gap-1 rounded-md border border-accent/25 bg-accent-soft pl-2.5 text-xs font-medium text-accent-text"
                      >
                        <MapPin size={12} aria-hidden="true" className="shrink-0" />
                        <span className="min-w-0 break-words py-1">{label}</span>
                        <button
                          type="button"
                          onClick={() => handleRemoveLocation(idx)}
                          aria-label={`Remove ${label}`}
                          className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-r-md hover:bg-danger-soft hover:text-danger transition-colors"
                        >
                          <X size={13} />
                        </button>
                      </span>
                    );
                  })}
                </div>
              </div>

              {/* Add Location Selector */}
              <div className={`p-4 rounded-lg border space-y-3 ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface-inset border-ui-border"}`}>
                <p className="text-xs font-bold text-muted">Add Preferred Location:</p>
                <div className="grid grid-cols-3 gap-3">
                  <select
                    value={prefCountry}
                    aria-label="Preferred country"
                    onChange={(e) => handlePrefCountryChange(e.target.value)}
                    className={`px-3 py-1.5 border rounded text-xs ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}
                  >
                    <option value="">Select Country</option>
                    {Object.keys(locationTree).map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>

                  <select
                    value={prefRegion}
                    disabled={!prefCountry}
                    aria-label="Preferred state or region"
                    onChange={(e) => handlePrefRegionChange(e.target.value)}
                    className={`px-3 py-1.5 border rounded text-xs disabled:opacity-50 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}
                  >
                    <option value="">Select State / Region</option>
                    {prefCountry &&
                      Object.keys(locationTree[prefCountry] || {}).map((r) => (
                        <option key={r} value={r}>{r}</option>
                      ))}
                  </select>

                  <select
                    value={prefCity}
                    disabled={!prefRegion}
                    aria-label="Preferred city"
                    onChange={(e) => handlePrefCityChange(e.target.value)}
                    className={`px-3 py-1.5 border rounded text-xs disabled:opacity-50 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}
                  >
                    <option value="">Select City</option>
                    {prefCountry &&
                      prefRegion &&
                      (locationTree[prefCountry]?.[prefRegion] || []).map((city: string) => (
                        <option key={city} value={city}>{city}</option>
                      ))}
                  </select>
                </div>
                <button
                  type="button"
                  onClick={handleAddPreferredLocation}
                  disabled={!prefCountry}
                  aria-describedby={!prefCountry ? "pref-location-hint" : undefined}
                  className="bg-sidebar text-on-accent text-xs px-3.5 py-1.5 rounded-lg font-medium hover:bg-sidebar-hover transition disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  Add Target Location
                </button>
                {!prefCountry && <p id="pref-location-hint" className="text-[11px] text-muted">Choose at least a country to add a location.</p>}
              </div>
            </div>
          )}

          {/* TAB: SETTINGS (CORRECTED: NO EXPOSED PASSWORDS) */}
          {activeTab === "settings" && (
            <div className={`p-4 sm:p-6 rounded-xl border shadow-sm space-y-6 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
              <div>
                <h2 className="text-lg font-bold">Account & Appearance Settings</h2>
                <p className="text-xs text-muted mt-0.5">
                  Manage display preferences, profile names, and interface theme.
                </p>
              </div>

              {/* Appearance Controls */}
              <div className="space-y-3 max-w-lg border-b border-ui-border pb-6">
                <h3 className="text-xs font-bold text-muted uppercase tracking-wider">Appearance & Theme</h3>
                <div className="flex gap-3">
                  <button
                    onClick={() => {
                      setTheme("light");
                      localStorage.setItem("savemyit_theme", "light");
                      document.documentElement.classList.remove("dark");
                    }}
                    className={`flex-1 py-2 px-3 rounded-lg border text-xs font-semibold flex items-center justify-center gap-2 ${theme === "light" ? "border-accent text-accent-text bg-accent-soft" : "border-ui-border"}`}
                  >
                    <Sun size={15} /> Light Theme
                  </button>
                  <button
                    onClick={() => {
                      setTheme("dark");
                      localStorage.setItem("savemyit_theme", "dark");
                      document.documentElement.classList.add("dark");
                    }}
                    className={`flex-1 py-2 px-3 rounded-lg border text-xs font-semibold flex items-center justify-center gap-2 ${theme === "dark" ? "border-accent text-accent-text bg-accent-soft" : "border-ui-border"}`}
                  >
                    <Moon size={15} /> Dark Theme
                  </button>
                </div>
              </div>

              {/* Profile Name & Username */}
              <div className="space-y-4 max-w-lg border-b border-ui-border pb-6">
                <h3 className="text-xs font-bold text-muted uppercase tracking-wider">Profile Identity</h3>
                <div>
                  <label className="text-xs font-semibold block mb-1">Display / Profile Name</label>
                  <input
                    type="text"
                    value={settingsDisplayName}
                    onChange={(e) => setSettingsDisplayName(e.target.value)}
                    className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold block mb-1">Username</label>
                  <input
                    type="text"
                    value={settingsUsername}
                    onChange={(e) => setSettingsUsername(e.target.value)}
                    className={`w-full px-3.5 py-2 border rounded-lg text-sm font-mono ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                  />
                </div>
                <button
                  onClick={async () => {
                    try {
                      const res = await updateAccountSettings({
                        display_name: settingsDisplayName,
                        username: settingsUsername
                      });
                      setUser(res.user);
                      showToast("Account display settings updated!");
                    } catch (err: unknown) {
                      showToast(getErrorMessage(err, "Could not save account settings."), "error");
                    }
                  }}
                  className="bg-accent hover:bg-accent-hover text-on-accent text-xs px-4 py-2 rounded-lg font-semibold transition"
                >
                  Save Profile Settings
                </button>
              </div>

              {/* Security & Sessions Overview (Corrected design: password changes happen via Forgot password flow) */}
              <div className="space-y-3 max-w-lg">
                <h3 className="text-xs font-bold text-muted uppercase tracking-wider">Security & Sessions</h3>
                <div className="p-3 bg-surface-inset rounded-lg text-xs space-y-1">
                  <p className="font-semibold">Sign-in email: {user.email}</p>
                  <p className="text-muted">SavemyIT does not verify email ownership. Password changes use the Forgot password flow on the sign-in screen, which signs out every session.</p>
                </div>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="bg-danger-soft hover:bg-surface-inset text-danger border border-danger/30 text-xs px-4 py-2 rounded-lg font-semibold transition"
                >
                  Sign Out of All Sessions
                </button>
              </div>
            </div>
          )}

          {/* TAB: DOCUMENTS & VAULT */}
          {activeTab === "documents" && (
            <div className={`p-4 sm:p-6 rounded-xl border shadow-sm space-y-6 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
              <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
                <div className="min-w-0">
                  <h2 className="text-lg font-bold">Secure Document Vault</h2>
                  <p className="text-xs text-muted mt-0.5">
                    Privately stored CVs, transcripts and certificates (PDF, DOCX, PNG or JPG, up to 10 MB). Only you can list, download or delete your documents.
                  </p>
                </div>
                <div className="flex flex-wrap items-end gap-2">
                  <label className="text-xs font-semibold w-full sm:w-auto">
                    Document type
                    <select
                      value={docUploadType}
                      onChange={(e) => setDocUploadType(e.target.value)}
                      className="mt-1 block w-full sm:w-64 max-w-full px-3 py-2 border border-ui-border rounded-lg text-xs bg-surface"
                    >
                      {DOCUMENT_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
                    </select>
                  </label>
                  <label className={`bg-accent hover:bg-accent-hover text-on-accent text-xs font-semibold px-4 py-2 rounded-lg cursor-pointer transition shadow-sm flex items-center gap-2 focus-within:ring-2 focus-within:ring-[var(--focus-ring)] ${docBusy === "upload" ? "opacity-60 pointer-events-none" : ""}`}>
                    <Upload size={14} /> {docBusy === "upload" ? "Uploading…" : "Upload Document"}
                    <input
                      type="file"
                      accept=".pdf,.docx,.png,.jpg,.jpeg"
                      onChange={handleDocumentUpload}
                      disabled={docBusy === "upload"}
                      className="sr-only"
                    />
                  </label>
                </div>
              </div>

              {extractedReview && (
                <section className="rounded-xl border border-info/30 bg-info/10 p-4 space-y-3" aria-labelledby="cv-review-heading">
                  <div>
                    <h3 id="cv-review-heading" className="text-sm font-semibold">Review CV extraction</h3>
                    <p className="text-xs text-muted mt-1">
                      {extractedReview.source_document}: extracted details need your review. Nothing is treated as verified automatically.
                    </p>
                  </div>
                  {extractedReview.extracted_data.skills_found.length > 0 ? (
                    <div className="flex flex-wrap gap-2" aria-label="Skills found in the CV">
                      {extractedReview.extracted_data.skills_found.map((skill) => (
                        <Badge key={skill} tone="info">{skill}</Badge>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-muted">No matching skills were detected. You can still review your uploaded document in the vault.</p>
                  )}
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      disabled={extractedReview.extracted_data.skills_found.length === 0}
                      onClick={() => void handleAcceptExtractedSkills(extractedReview.extracted_data.skills_found)}
                      className="rounded-lg bg-accent px-3 py-2 text-xs font-semibold text-on-accent hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      Add listed skills as self-reported
                    </button>
                    <button type="button" onClick={() => setExtractedReview(null)} className="rounded-lg border border-ui-border px-3 py-2 text-xs font-semibold text-muted hover:bg-surface-inset">
                      Dismiss review
                    </button>
                  </div>
                </section>
              )}

              {documents.length === 0 ? (
                <div className="text-center py-12 text-xs text-muted">
                  No documents in your vault yet. Choose a document type and upload your CV, transcript or certificates. CVs in PDF or DOCX are also scanned for details you can review.
                </div>
              ) : (
                <div className="divide-y divide-ui-border/40">
                  {documents.map((doc) => (
                    <div key={doc.id} className="py-3 flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
                      <div className="flex items-center gap-3 min-w-0 flex-1 basis-56">
                        <FileText className="text-accent-text shrink-0" size={20} />
                        <div className="min-w-0">
                          <p className="text-xs font-bold break-all line-clamp-2" title={doc.original_filename}>{doc.original_filename}</p>
                          <p className="text-[11px] text-muted">
                            Type: {DOCUMENT_TYPES.find((t) => t.value === doc.document_type)?.label ?? doc.document_type} • Size: {(doc.file_size / 1024).toFixed(1)} KB • {doc.provenance === "user_upload" ? "Uploaded by you" : doc.provenance}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <Badge tone="neutral">Private</Badge>
                        <button
                          type="button"
                          onClick={() => void handleDownloadDocument(doc)}
                          disabled={docBusy === doc.id}
                          aria-label={`Download ${doc.original_filename}`}
                          className="p-1.5 rounded text-muted hover:text-accent-text disabled:opacity-50"
                        >
                          <Download size={14} />
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDeleteDocument(doc)}
                          disabled={docBusy === doc.id}
                          aria-label={`Delete ${doc.original_filename}`}
                          className="p-1.5 rounded text-muted hover:text-danger disabled:opacity-50"
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* TAB: APPROVAL & SAFETY GATE */}
          {activeTab === "safety" && (
            <div className="space-y-6">
              <div className={`p-4 sm:p-6 rounded-xl border shadow-sm space-y-4 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                <div className="flex items-center gap-3">
                  <ShieldCheck className="text-accent-text shrink-0" size={28} aria-hidden="true" />
                  <div>
                    <h2 className="text-lg font-bold">Agent Approval & Submission Safety Gate</h2>
                    <p className="text-xs text-muted mt-0.5">
                      You approve an exact version of each application; its SHA-256 hash records what you approved, and any later edit (letter, answers or attachments) cancels the approval. SavemyIT never sends applications to employers: after approving, submit on the employer&apos;s page and record it here.
                    </p>
                  </div>
                </div>
              </div>

              {applications.length === 0 ? (
                <div className="p-8 rounded-xl border text-center text-xs text-muted">
                  No applications prepared yet. Go to Opportunity Finder to initialize an application.
                </div>
              ) : (
                applications.map((app) => (
                  <div key={app.id} className={`p-4 sm:p-6 rounded-xl border shadow-sm space-y-4 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                    <div className="flex flex-wrap items-start justify-between gap-3 border-b border-ui-border pb-4">
                      <div className="min-w-0">
                        <h3 className="font-bold text-base break-words">{app.opportunity_title}</h3>
                        <p className="text-xs text-muted">{app.organization} • Version {app.version}</p>
                      </div>
                      <Badge tone={app.status === "Submitted" || app.is_approved ? applicationStatusTone(app) : "warning"} dot size="md" className="shrink-0">
                        {app.status === "Submitted" || app.is_approved ? applicationStatusLabel(app) : "Awaiting your approval"}
                      </Badge>
                    </div>

                    <div className="grid grid-cols-2 gap-4 text-xs font-mono bg-surface-inset p-4 rounded-lg border border-ui-border">
                      <div>
                        <span className="text-muted font-sans block font-semibold mb-1">Current SHA-256 Hash:</span>
                        <span className="break-all">{app.content_hash || "Uncalculated"}</span>
                      </div>
                      <div>
                        <span className="text-muted font-sans block font-semibold mb-1">Sealed Approval Hash:</span>
                        <span className="break-all">{app.approved_hash || "None"}</span>
                      </div>
                    </div>

                    {!app.is_approved && app.status !== "Submitted" && hasPlaceholders(app) && (
                      <p role="note" className="text-xs text-warning bg-warning-soft border border-warning/30 rounded-lg p-3">
                        This draft still contains bracketed placeholders. Replace them with your own accurate details in the Application Studio before approving.
                      </p>
                    )}
                    <div className="flex flex-wrap justify-end gap-3 pt-2">
                      {!app.is_approved && app.status !== "Submitted" && (
                        <button
                          type="button"
                          onClick={() => void handleApprove(app)}
                          disabled={approvalPending === app.id || hasPlaceholders(app)}
                          className="bg-accent hover:bg-accent-hover disabled:opacity-50 disabled:cursor-not-allowed text-on-accent text-xs px-4 py-2 rounded-lg font-semibold transition"
                        >
                          {approvalPending === app.id ? "Approving…" : `Approve Version ${app.version}`}
                        </button>
                      )}
                      {app.is_approved && app.status !== "Submitted" && (
                        <>
                          {app.opportunity_url && (
                            <a
                              href={app.opportunity_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="border border-ui-border text-xs px-4 py-2 rounded-lg font-semibold flex items-center gap-1.5 hover:bg-surface-inset transition"
                            >
                              Open employer application page <ExternalLink size={12} />
                            </a>
                          )}
                          <button
                            type="button"
                            onClick={() => void handleRecordSubmission(app)}
                            disabled={approvalPending === app.id}
                            className="bg-sidebar hover:bg-sidebar-hover disabled:opacity-50 text-on-accent text-xs px-4 py-2 rounded-lg font-semibold transition"
                          >
                            I submitted this version on the employer&apos;s site
                          </button>
                        </>
                      )}
                      {app.status === "Submitted" && (
                        <span className="text-xs font-semibold text-accent-text flex items-center gap-1.5">
                          <CheckCircle2 size={16} /> Recorded as submitted by you{app.submission_date ? ` on ${app.submission_date}` : ""}. SavemyIT did not send it.
                        </span>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {/* TAB: APPLICATION STUDIO / APPLICATIONS LIST */}
          {(activeTab === "applications" || activeTab === "application-studio") && (
            <div className="space-y-6">
              {selectedApp ? (
                <>
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div>
                      <button
                        onClick={() => setSelectedApp(null)}
                        className="text-xs text-muted hover:text-accent-text flex items-center gap-1 mb-1 font-medium transition"
                      >
                        ← Back to All Applications
                      </button>
                      <h2 className="text-xl font-bold">{selectedApp.opportunity_title}</h2>
                      <p className="text-xs text-muted mt-0.5">{selectedApp.organization} • Version {selectedApp.version}</p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        onClick={() => setActiveTab("safety")}
                        className="bg-sidebar text-on-accent hover:bg-sidebar-hover text-xs px-4 py-2 rounded-lg font-medium transition shadow-sm"
                      >
                        Proceed to Safety Gate →
                      </button>
                    </div>
                  </div>

                  <div className={`p-5 sm:p-6 rounded-xl border shadow-sm space-y-4 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-ui-border pb-3">
                      <div>
                        <h3 className="text-sm font-bold uppercase tracking-wider">Tailored Cover Letter</h3>
                        <p className="text-xs text-muted mt-0.5">Replace every bracketed placeholder with your own accurate details. Saving a change cancels any earlier approval.</p>
                      </div>
                      <Badge tone={applicationStatusTone(selectedApp)} dot size="md" className="self-start sm:self-auto">
                        {applicationStatusLabel(selectedApp)}
                      </Badge>
                    </div>
                    <textarea
                      rows={12}
                      aria-label="Cover letter"
                      readOnly={selectedApp.status === "Submitted"}
                      value={selectedApp.cover_letter}
                      onChange={(e) => setSelectedApp({ ...selectedApp, cover_letter: e.target.value })}
                      className={`w-full p-4 border rounded-lg text-sm font-mono leading-relaxed focus:outline-none focus:ring-2 focus:ring-accent ${theme === "dark" ? "bg-canvas border-ui-border text-foreground" : "bg-surface border-ui-border text-foreground"}`}
                      placeholder="Write or refine your tailored cover letter..."
                    />
                    <div className="flex flex-col sm:flex-row items-center justify-between gap-3 pt-2">
                      <span className="text-[11px] text-muted font-mono break-all self-start sm:self-auto">
                        Hash: {selectedApp.content_hash ? `${selectedApp.content_hash.slice(0, 16)}...` : "Uncalculated"}
                      </span>
                      <button
                        type="button"
                        onClick={() => void handleSaveApplication(selectedApp)}
                        disabled={appSaving || selectedApp.status === "Submitted"}
                        className="w-full sm:w-auto bg-accent disabled:opacity-60 text-on-accent text-xs px-5 py-2.5 rounded-lg font-medium hover:bg-accent-hover transition shadow-sm"
                      >
                        {appSaving ? "Saving…" : "Save Changes"}
                      </button>
                    </div>
                    {(selectedApp.answers || []).length > 0 && (
                      <div className="space-y-3 border-t border-ui-border pt-4">
                        <h3 className="text-sm font-bold uppercase tracking-wider">Application Questions</h3>
                        {(selectedApp.answers || []).map((answer, index) => (
                          <label key={`${index}-${answer.question}`} className="block text-xs">
                            <span className="font-semibold block mb-1">{answer.question}</span>
                            <textarea
                              rows={4}
                              value={answer.answer}
                              readOnly={selectedApp.status === "Submitted"}
                              onChange={(e) => updateSelectedAnswer(index, e.target.value)}
                              className="w-full p-3 border border-ui-border rounded-lg text-sm bg-surface leading-relaxed focus:outline-none focus:ring-2 focus:ring-accent"
                            />
                          </label>
                        ))}
                        <p className="text-[11px] text-muted">Answers and the application form are saved together with your cover letter and are covered by your approval.</p>
                      </div>
                    )}
                    <div className="border-t border-ui-border pt-4">
                      <ApplicationForm
                        definitions={formDefs}
                        definitionsError={formDefsError}
                        values={selectedApp.form_fields || {}}
                        readOnly={selectedApp.status === "Submitted"}
                        employerUrl={selectedApp.opportunity_url}
                        loadProposals={async () => (await fetchApplicationAutofill(selectedApp.id)).mapped_fields}
                        onChange={(form_fields) => setSelectedApp((prev) => (prev ? { ...prev, form_fields } : prev))}
                      />
                    </div>
                    <div className="flex justify-end border-t border-ui-border pt-4">
                      <button
                        type="button"
                        onClick={() => void handleSaveApplication(selectedApp)}
                        disabled={appSaving || selectedApp.status === "Submitted"}
                        className="w-full sm:w-auto min-h-10 bg-accent disabled:opacity-60 text-on-accent text-xs px-5 py-2.5 rounded-lg font-semibold hover:bg-accent-hover transition shadow-sm"
                      >
                        {appSaving ? "Saving…" : "Save letter, answers and form"}
                      </button>
                    </div>
                  </div>
                </>
              ) : (
                <div className="space-y-6">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div>
                      <h2 className="text-xl font-bold">Application Studio</h2>
                      <p className="text-xs text-muted mt-0.5">Manage, review, and refine your customized opportunity applications.</p>
                    </div>
                    <button
                      onClick={() => setActiveTab("opportunities")}
                      className="w-full sm:w-auto bg-accent hover:bg-accent-hover text-on-accent text-xs font-semibold px-4 py-2.5 rounded-lg transition shadow-sm flex items-center justify-center gap-2"
                    >
                      <Compass size={14} /> Browse Opportunities
                    </button>
                  </div>

                  {applications.length === 0 ? (
                    <div className={`p-8 sm:p-12 rounded-xl border text-center space-y-3 ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}>
                      <Briefcase className="mx-auto text-muted" size={36} />
                      <h3 className="text-base font-bold">No Applications Created Yet</h3>
                      <p className="text-xs text-muted max-w-md mx-auto leading-relaxed">
                        Find a relevant internship or industrial training opportunity in the Opportunity Finder, click &quot;Inspect &amp; Prepare&quot;, and your application draft will appear here.
                      </p>
                      <button
                        onClick={() => setActiveTab("opportunities")}
                        className="bg-accent text-on-accent text-xs font-semibold px-5 py-2.5 rounded-lg hover:bg-accent-hover transition shadow-sm"
                      >
                        Find an Opportunity
                      </button>
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      {applications.map((app) => (
                        <div
                          key={app.id}
                          className={`p-5 rounded-xl border shadow-sm flex flex-col justify-between space-y-4 hover:border-accent/60 transition ${theme === "dark" ? "bg-surface border-ui-border" : "bg-surface border-ui-border"}`}
                        >
                          <div className="space-y-2">
                            <div className="flex items-start justify-between gap-2">
                              <span className="text-xs font-semibold text-accent-text break-words min-w-0">
                                {app.organization}
                              </span>
                              <Badge tone={applicationStatusTone(app)} dot className="shrink-0">{app.status === "Submitted" ? "Submitted by you" : app.is_approved ? "Approved" : "Draft"}</Badge>
                            </div>
                            <h3 className="font-bold text-base line-clamp-1">{app.opportunity_title}</h3>
                            <p className="text-xs text-muted line-clamp-3 leading-relaxed">
                              {app.cover_letter ? app.cover_letter.slice(0, 160) + "..." : "No cover letter draft yet."}
                            </p>
                          </div>
                          <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-ui-border">
                            <span className="text-[11px] text-muted">Version {app.version}</span>
                            <div className="flex items-center gap-2">
                              <button
                                onClick={() => {
                                  setSelectedApp(app);
                                  setActiveTab("application-studio");
                                }}
                                className="bg-sidebar hover:bg-sidebar-hover text-on-accent text-xs px-3.5 py-1.5 rounded-lg font-medium transition"
                              >
                                Edit Draft
                              </button>
                              <button
                                onClick={() => setActiveTab("safety")}
                                className="border border-ui-border hover:bg-surface-inset text-xs px-3 py-1.5 rounded-lg font-medium transition"
                              >
                                Safety Gate
                              </button>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </main>

      {/* ── Skill Add/Edit Modal ───────────────────────────────────────────── */}
      {showSkillModal && (
        <Modal title={editingSkill ? "Edit Skill" : "Add Skill or Competency"} onClose={() => setShowSkillModal(false)}>
            <div className="grid grid-cols-2 gap-3">
              <div className="col-span-2">
                <label htmlFor="skill-name" className="text-xs font-semibold text-muted block mb-1">Skill / Competency Name *</label>
                <input id="skill-name" type="text" value={skillForm.name} onChange={e => setSkillForm(f => ({...f, name: e.target.value}))} placeholder="e.g. Python, Financial Modeling, Teamwork" className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border text-on-accent" : "bg-surface-inset border-ui-border"}`} />
              </div>
              <div>
                <label htmlFor="skill-category" className="text-xs font-semibold text-muted block mb-1">Category</label>
                <select id="skill-category" value={skillForm.category} onChange={e => setSkillForm(f => ({...f, category: e.target.value}))} className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border text-on-accent" : "bg-surface-inset border-ui-border"}`}>
                  {["Technical","Digital","Professional","Soft","Industry-specific","Languages","Other"].map(c => <option key={c}>{c}</option>)}
                </select>
              </div>
              <div>
                <label htmlFor="skill-proficiency" className="text-xs font-semibold text-muted block mb-1">Proficiency Level</label>
                <select id="skill-proficiency" value={skillForm.proficiency} onChange={e => setSkillForm(f => ({...f, proficiency: e.target.value}))} className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border text-on-accent" : "bg-surface-inset border-ui-border"}`}>
                  {["Beginner","Intermediate","Advanced","Expert"].map(p => <option key={p}>{p}</option>)}
                </select>
              </div>
              <div>
                <label htmlFor="skill-years" className="text-xs font-semibold text-muted block mb-1">Years of Experience (optional)</label>
                <input id="skill-years" type="number" min="0" max="50" step="0.5" value={skillForm.years_of_experience} onChange={e => setSkillForm(f => ({...f, years_of_experience: e.target.value}))} placeholder="e.g. 2" className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border text-on-accent" : "bg-surface-inset border-ui-border"}`} />
              </div>
              <div className="flex items-center gap-2 pt-5">
                <input type="checkbox" id="isCore" checked={skillForm.is_core} onChange={e => setSkillForm(f => ({...f, is_core: e.target.checked}))} className="rounded border-ui-border text-accent-text" />
                <label htmlFor="isCore" className="text-xs font-semibold text-muted">Mark as Core Competency</label>
              </div>
              <div className="col-span-2">
                <label htmlFor="skill-context" className="text-xs font-semibold text-muted block mb-1">Practical Context / Description (optional)</label>
                <textarea id="skill-context" value={skillForm.context_description} onChange={e => setSkillForm(f => ({...f, context_description: e.target.value}))} placeholder="Briefly describe how you use this skill or where you gained it" rows={2} className={`w-full px-3 py-2 border rounded-lg text-sm resize-none ${theme === "dark" ? "bg-canvas border-ui-border text-on-accent" : "bg-surface-inset border-ui-border"}`} />
              </div>
            </div>
            <div className={`text-xs p-2.5 rounded-lg border ${theme === "dark" ? "bg-canvas border-ui-border text-muted" : "bg-surface-inset border-ui-border text-muted"}`}>
              <strong>Provenance:</strong> Skills you add are saved as <em>Self-reported</em>. Upload supporting documents in the Document Vault to attach evidence. Verified status requires independent confirmation.
            </div>
            <div className="flex gap-3 pt-1">
              <button onClick={handleSaveSkill} disabled={skillSaving} className="flex-1 bg-accent text-on-accent py-2.5 rounded-lg text-sm font-semibold hover:bg-accent-hover transition disabled:opacity-60">
                {skillSaving ? "Saving..." : editingSkill ? "Update Skill" : "Add to Professional Identity"}
              </button>
              <button onClick={() => setShowSkillModal(false)} className={`px-5 py-2.5 rounded-lg text-sm font-semibold border transition ${theme === "dark" ? "border-ui-border text-muted hover:bg-surface-inset" : "border-ui-border text-muted hover:bg-surface-inset"}`}>Cancel</button>
            </div>
        </Modal>
      )}

      {/* ── Context Field Modal (phone, availability, etc.) ───────────────── */}
      {showContextModal && (
        <Modal
          title={`Add ${contextModalType === "availability" ? "availability start date" : contextModalLabel}`}
          onClose={() => setShowContextModal(false)}
          maxWidthClass="max-w-sm"
        >
            <p className="text-xs text-muted">This information will be saved to your Professional Identity and used to improve your application readiness.</p>
            {contextModalType === "education" ? (
              <p className="text-xs text-accent-text font-medium">To add an academic record, go to Professional Identity &rarr; Academic Information section.</p>
            ) : (
              <input aria-label={contextModalType === "availability" ? "Availability start date" : contextModalLabel} type={contextModalType === "availability" ? "date" : "text"} value={contextFieldValue} onChange={e => setContextFieldValue(e.target.value)} placeholder={contextModalLabel} className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border text-on-accent" : "bg-surface-inset border-ui-border"}`} />
            )}
            <div className="flex gap-3">
              <button onClick={handleSaveContextField} className="flex-1 bg-accent text-on-accent py-2 rounded-lg text-sm font-semibold hover:bg-accent-hover transition">Save &amp; Refresh Assessment</button>
              <button onClick={() => setShowContextModal(false)} className={`px-4 py-2 rounded-lg text-sm font-semibold border transition ${theme === "dark" ? "border-ui-border text-muted" : "border-ui-border text-muted"}`}>Cancel</button>
            </div>
        </Modal>
      )}

      {/* Social Profile Add Modal */}
      {showSocialModal && (
        <Modal
          title="Link a Professional Profile"
          description="SavemyIT will request your permission before analysing any profile."
          onClose={() => setShowSocialModal(false)}
          maxWidthClass="max-w-md"
        >

            <div className="space-y-4">
              <div>
                <label htmlFor="social-platform" className="text-xs font-semibold text-muted mb-1 block">Platform</label>
                <select
                  id="social-platform"
                  value={socialForm.platform}
                  onChange={e => setSocialForm(f => ({ ...f, platform: e.target.value }))}
                  className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                >
                  {SOCIAL_PLATFORM_OPTIONS.map(p => <option key={p} value={p}>{p}</option>)}
                </select>
              </div>

              <div>
                <label htmlFor="social-url" className="text-xs font-semibold text-muted mb-1 block">Profile URL *</label>
                <input
                  id="social-url"
                  type="url"
                  value={socialForm.url}
                  onChange={e => setSocialForm(f => ({ ...f, url: e.target.value }))}
                  placeholder="https://linkedin.com/in/yourname"
                  className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                />
              </div>

              <div>
                <label htmlFor="social-username" className="text-xs font-semibold text-muted mb-1 block">Username (optional)</label>
                <input
                  id="social-username"
                  type="text"
                  value={socialForm.username}
                  onChange={e => setSocialForm(f => ({ ...f, username: e.target.value }))}
                  placeholder="@yourhandle"
                  className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-canvas border-ui-border" : "bg-surface border-ui-border"}`}
                />
              </div>

              <div className="bg-warning-soft border border-warning/30 rounded-lg p-3 text-xs text-warning space-y-1">
                <p className="font-semibold">What happens next?</p>
                <p>Your profile link will be saved. SavemyIT will ask for your explicit consent before reading any data from this profile. No passwords are ever requested or stored.</p>
              </div>
            </div>

            <div className="flex gap-3 pt-2">
              <button
                onClick={() => setShowSocialModal(false)}
                className={`flex-1 py-2.5 rounded-lg text-sm font-semibold border transition ${theme === "dark" ? "border-ui-border text-muted" : "border-ui-border text-muted"}`}
              >
                Cancel
              </button>
              <button
                onClick={handleAddSocialProfile}
                disabled={socialSaving || !socialForm.url.trim()}
                className="flex-1 bg-accent hover:bg-accent-hover disabled:opacity-50 text-on-accent py-2.5 rounded-lg text-sm font-semibold transition shadow-sm"
              >
                {socialSaving ? "Saving..." : "Add Profile Link"}
              </button>
            </div>
        </Modal>
      )}
    </div>
  );
}
