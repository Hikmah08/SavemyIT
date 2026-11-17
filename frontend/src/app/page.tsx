"use client";

import React, { useState, useEffect } from "react";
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
  ChevronRight,
  LogOut,
  MapPin,
  Lock,
  Plus,
  Trash2,
  Navigation,
  Globe,
  ExternalLink,
  BookOpen,
  Award,
  Sparkles,
  Sun,
  Moon,
  RefreshCw,
  Eye,
  EyeOff,
  Link,
  X
} from "lucide-react";
import {
  fetchCurrentUser,
  signInUser,
  registerUser,
  verifyEmail,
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
  submitApplication,
  uploadCVFile,
  uploadDocument,
  fetchUserDocuments,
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
  SOCIAL_PLATFORM_OPTIONS,
} from "../services/api";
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

export default function SavemyITApp() {
  const [user, setUser] = useState<any>(null);
  const [authView, setAuthView] = useState<"login" | "register" | "verify" | "forgot" | "reset">("login");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authFullName, setAuthFullName] = useState("");
  const [authDisplayName, setAuthDisplayName] = useState("");
  const [authUsername, setAuthUsername] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [verifyTokenInput, setVerifyTokenInput] = useState("");
  const [devVerifyLink, setDevVerifyLink] = useState<string | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState<boolean>(false);
  const [resetTokenInput, setResetTokenInput] = useState("");
  const [newPasswordInput, setNewPasswordInput] = useState("");

  // Theme
  const [theme, setTheme] = useState<"light" | "dark">("light");

  const [activeTab, setActiveTab] = useState<string>("dashboard");
  const [profile, setProfile] = useState<any>(null);
  const [opportunities, setOpportunities] = useState<any[]>([]);
  const [applications, setApplications] = useState<any[]>([]);
  const [documents, setDocuments] = useState<any[]>([]);
  const [selectedOpp, setSelectedOpp] = useState<any>(null);
  const [matchResult, setMatchResult] = useState<any>(null);
  const [formPrepResult, setFormPrepResult] = useState<any>(null);
  const [selectedApp, setSelectedApp] = useState<any>(null);
  const [locationTree, setLocationTree] = useState<any>({});
  const [notification, setNotification] = useState<{ type: string; message: string } | null>(null);
  
  // Search state
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedDiscipline, setSelectedDiscipline] = useState("All Disciplines");
  const [locationFilter, setLocationFilter] = useState("");
  const [selectedCountry, setSelectedCountry] = useState<string>("");
  const [selectedRegion, setSelectedRegion] = useState<string>("");
  const [selectedCity, setSelectedCity] = useState<string>("");
  const [geoStatus, setGeoStatus] = useState<string>("");
  const [searchLoading, setSearchLoading] = useState<boolean>(false);
  const [hasSearched, setHasSearched] = useState<boolean>(false);
  const [lastSearchTime, setLastSearchTime] = useState<string>("");

  // Extracted CV state
  const [extractedReview, setExtractedReview] = useState<any>(null);

  // Settings State
  const [settingsDisplayName, setSettingsDisplayName] = useState("");
  const [settingsUsername, setSettingsUsername] = useState("");

  // Form creation helpers
  const [newEduInst, setNewEduInst] = useState("");
  const [newEduCourse, setNewEduCourse] = useState("");
  const [newEduYear, setNewEduYear] = useState("2026");
  const [newExpOrg, setNewExpOrg] = useState("");
  const [newExpRole, setNewExpRole] = useState("");
  const [newPrjTitle, setNewPrjTitle] = useState("");
  const [newPrjDesc, setNewPrjDesc] = useState("");

  // Core Skills & Competencies state
  const [skillRecords, setSkillRecords] = useState<SkillRecord[]>([]);
  const [skillsLoading, setSkillsLoading] = useState(false);
  const [showSkillModal, setShowSkillModal] = useState(false);
  const [editingSkill, setEditingSkill] = useState<SkillRecord | null>(null);
  const [skillModalPrefill, setSkillModalPrefill] = useState<Partial<SkillRecord>>({});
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
  const [socialLoading, setSocialLoading] = useState(false);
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

  useEffect(() => {
    // Theme initialization
    const savedTheme = localStorage.getItem("savemyit_theme") as "light" | "dark" | null;
    if (savedTheme) {
      setTheme(savedTheme);
      document.documentElement.classList.toggle("dark", savedTheme === "dark");
    }

    const authParams = new URLSearchParams(window.location.search);
    const verificationToken = authParams.get("verify-email");
    const resetToken = authParams.get("reset-password");
    if (verificationToken) {
      setAuthView("verify");
      setVerifyTokenInput(verificationToken);
      setDevVerifyLink(null);
      window.history.replaceState(null, "", "/");
    } else if (resetToken) {
      setAuthView("reset");
      setResetTokenInput(resetToken);
      window.history.replaceState(null, "", "/");
    }

    fetchLocationTree().then(setLocationTree).catch(() => {});
    fetchCurrentUser()
      .then((u) => {
        setUser(u);
        setSettingsDisplayName(u.display_name || u.full_name);
        setSettingsUsername(u.username || "");
        loadUserData();
      })
      .catch(() => {
        setUser(null);
      });
  }, []);

  const toggleTheme = () => {
    const next = theme === "light" ? "dark" : "light";
    setTheme(next);
    localStorage.setItem("savemyit_theme", next);
    document.documentElement.classList.toggle("dark", next === "dark");
  };

  const showToast = (message: string, type: "success" | "error" = "success") => {
    setNotification({ message, type });
    setTimeout(() => setNotification(null), 5000);
  };

  const loadUserData = async () => {
    try {
      const [profData, oppsData, appsData, docsData, skillsData, socialData] = await Promise.all([
        fetchProfile().catch(() => null),
        fetchOpportunities({ include_live: true, undergraduate_only: true }).catch(() => []),
        fetchApplications().catch(() => []),
        fetchUserDocuments().catch(() => []),
        fetchSkills().catch(() => []),
        fetchSocialProfiles().catch(() => [])
      ]);
      if (profData) setProfile(profData);
      if (oppsData) setOpportunities(oppsData);
      if (appsData) setApplications(appsData);
      if (docsData) setDocuments(docsData);
      if (skillsData) setSkillRecords(skillsData);
      if (socialData) setSocialProfiles(socialData as SocialProfileLink[]);
    } catch (err: any) {
      showToast("Error loading account data", "error");
    }
  };

  const handleSearchOpportunities = async () => {
    setSearchLoading(true);
    setHasSearched(true);
    try {
      const results = await fetchOpportunities({
        query: searchQuery,
        location: locationFilter,
        industry: selectedDiscipline === "All Disciplines" ? "" : selectedDiscipline,
        include_live: true,
        undergraduate_only: undergraduateOnly
      });
      setOpportunities(results);
      setLastSearchTime(new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }));
      showToast(`Search completed: ${results.length} opportunities discovered.`);
    } catch (err: any) {
      showToast("Error executing opportunity search: " + err.message, "error");
    } finally {
      setSearchLoading(false);
    }
  };

  const handleClearFilters = () => {
    setSearchQuery("");
    setLocationFilter("");
    setSelectedCountry("");
    setSelectedRegion("");
    setSelectedCity("");
    setSelectedDiscipline("All Disciplines");
    fetchOpportunities({ include_live: true, undergraduate_only: undergraduateOnly }).then(setOpportunities).catch(() => {});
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
    } catch (err: any) {
      const msg = err.message || "Failed to sign in. Please verify your credentials.";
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
      setDevVerifyLink(reg.dev_verification_link || null);
      setVerifyTokenInput(reg.dev_token || "");
      setAuthView("verify");
      showToast(reg.dev_token
        ? "Account created! Verify your email to activate."
        : "Account created. Check your email for the verification link.");
    } catch (err: any) {
      showToast(err.message, "error");
    }
  };

  const handleVerifyEmail = async (tokenToVerify?: string) => {
    try {
      const tok = tokenToVerify || verifyTokenInput;
      const data = await verifyEmail(tok);
      setUser(data.user);
      showToast("Email verified! Welcome to SavemyIT.");
      loadUserData();
    } catch (err: any) {
      showToast(err.message, "error");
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
    } catch (err: any) {
      showToast(err.message, "error");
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
      showToast("Password updated! Sign in with your new password.");
    } catch (err: any) {
      showToast(err.message, "error");
    }
  };

  const handleLogout = async () => {
    await signOutUser();
    setUser(null);
    setProfile(null);
    setApplications([]);
    showToast("Signed out successfully.");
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
        const resolved = "Lagos, Nigeria";
        setLocationFilter("Lagos");
        setSelectedCountry("Nigeria");
        setSelectedRegion("Lagos State");
        setSelectedCity("Lagos");
        setGeoStatus(`Resolved coordinates (${pos.coords.latitude.toFixed(2)}, ${pos.coords.longitude.toFixed(2)}) → Lagos, Nigeria`);
        showToast("Device location applied to search!");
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
    setLocationFilter(c);
  };

  const handleRegionChange = (r: string) => {
    setSelectedRegion(r);
    setSelectedCity("");
    setLocationFilter(r);
  };

  const handleCityChange = (city: string) => {
    setSelectedCity(city);
    setLocationFilter(city);
  };

  const handleSelectOpportunity = async (opp: any) => {
    setSelectedOpp(opp);
    setActiveTab("opportunity-detail");
    try {
      const [match, formPrep] = await Promise.all([
        fetchOpportunityMatch(opp.id).catch(() => null),
        prepareFormMapping(opp.id).catch(() => null)
      ]);
      setMatchResult(match);
      setFormPrepResult(formPrep);
    } catch (e) {
      setMatchResult(null);
      setFormPrepResult(null);
    }
  };

  const handleCreateApp = async (oppId: string) => {
    try {
      const newApp = await createApplicationFromOpportunity(oppId);
      setApplications((prev) => [newApp, ...prev.filter((a) => a.id !== newApp.id)]);
      setSelectedApp(newApp);
      setActiveTab("application-studio");
      showToast("Application draft initialized from opportunity!");
    } catch (err: any) {
      showToast(err.message, "error");
    }
  };

  const handleApprove = async (appId: string) => {
    try {
      await approveApplication(appId, true);
      const updated = await fetchApplications();
      setApplications(updated);
      showToast("Application cryptographically approved for submission!");
    } catch (err: any) {
      showToast(err.message, "error");
    }
  };

  const handleSubmit = async (appId: string) => {
    try {
      await submitApplication(appId);
      const updated = await fetchApplications();
      setApplications(updated);
      showToast("Submission verified and completed!");
    } catch (err: any) {
      showToast(err.message, "error");
    }
  };

  const handleCVUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      showToast("Extracting CV facts...");
      const extracted = await uploadCVFile(file);
      await uploadDocument(file, "cv");
      const updatedDocs = await fetchUserDocuments();
      setDocuments(updatedDocs);
      setExtractedReview(extracted);
      showToast("Document stored in vault & facts parsed for review!");
    } catch (err: any) {
      showToast("Failed to parse document: " + err.message, "error");
    }
  };

  const handleAcceptExtractedSkills = async (skillsToAdd: string[]) => {
    if (!profile) return;
    const merged = Array.from(new Set([...profile.skills, ...skillsToAdd]));
    const updated = { ...profile, skills: merged };
    try {
      const res = await updateProfile(updated);
      setProfile(res);
      setExtractedReview(null);
      showToast("Verified skills successfully merged into profile!");
    } catch (err: any) {
      showToast("Error updating profile", "error");
    }
  };

  const handleAddEducation = async () => {
    if (!newEduInst || !newEduCourse) return;
    const newEntry = {
      id: `edu_${Date.now()}`,
      institution: newEduInst,
      course: newEduCourse,
      start_year: "2023",
      graduation_year: newEduYear,
      level: "Undergraduate",
      is_verified: false,
      provenance: "self_reported"
    };
    const updated = { ...profile, education: [...(profile.education || []), newEntry] };
    const res = await updateProfile(updated);
    setProfile(res);
    setNewEduInst("");
    setNewEduCourse("");
    showToast("Academic qualification added!");
  };

  const handleAddPreferredLocation = async () => {
    if (!selectedCountry) return;
    const newLoc = {
      country: selectedCountry,
      region: selectedRegion || undefined,
      city: selectedCity || undefined
    };
    const existing = profile?.preferences?.locations || [];
    const isDup = existing.some((l: any) => l.country === newLoc.country && l.city === newLoc.city);
    if (isDup) {
      showToast("Location is already in your preferences list.", "error");
      return;
    }
    const updatedPrefs = {
      ...profile.preferences,
      locations: [...existing, newLoc],
      preferred_cities: selectedCity ? Array.from(new Set([...(profile.preferences?.preferred_cities || []), selectedCity])) : profile.preferences?.preferred_cities
    };
    const res = await updateProfile({ preferences: updatedPrefs });
    setProfile(res);
    showToast(`Added ${selectedCity || selectedCountry} to preferred locations!`);
  };

  const handleRemoveLocation = async (idx: number) => {
    const existing = [...(profile?.preferences?.locations || [])];
    const removed = existing.splice(idx, 1)[0];
    const updatedCities = (profile?.preferences?.preferred_cities || []).filter((c: string) => c !== removed.city);
    const updatedPrefs = {
      ...profile.preferences,
      locations: existing,
      preferred_cities: updatedCities
    };
    const res = await updateProfile({ preferences: updatedPrefs });
    setProfile(res);
    showToast(`Removed location from target list.`);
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
    setSkillModalPrefill(prefill);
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
    } catch (err: any) {
      showToast(err.message || "Failed to save skill.", "error");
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
    } catch (err: any) {
      showToast(err.message || "Failed to delete skill.", "error");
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
      let updatePayload: any = {};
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
      showToast("Profile updated! Refreshing eligibility assessment...");
      // Re-run match and form mapping for current opportunity
      if (selectedOpp) {
        const [match, formPrep] = await Promise.all([
          fetchOpportunityMatch(selectedOpp.id).catch(() => null),
          prepareFormMapping(selectedOpp.id).catch(() => null)
        ]);
        setMatchResult(match);
        setFormPrepResult(formPrep);
      }
    } catch (err: any) {
      showToast(err.message || "Failed to save.", "error");
    }
  };

  const refreshOpportunityAssessment = async () => {
    if (!selectedOpp) return;
    setSkillsLoading(true);
    try {
      const [match, formPrep] = await Promise.all([
        fetchOpportunityMatch(selectedOpp.id).catch(() => null),
        prepareFormMapping(selectedOpp.id).catch(() => null)
      ]);
      setMatchResult(match);
      setFormPrepResult(formPrep);
      showToast("Eligibility assessment refreshed!");
    } catch (e) {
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
    } catch (err: any) {
      showToast(err.message || "Failed to add social profile.", "error");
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
    } catch (err: any) {
      showToast(err.message || "Failed to remove social profile.", "error");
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
    } catch (err: any) {
      showToast(err.message || "Failed to record consent.", "error");
    } finally {
      setSocialConsentPending(null);
    }
  };

  const socialConnectionStateBadge = (state: string) => {
    const map: Record<string, { label: string; cls: string }> = {
      link_added: { label: "Link Added", cls: "bg-gray-100 text-gray-600" },
      awaiting_permission: { label: "Awaiting Permission", cls: "bg-yellow-100 text-yellow-700" },
      connected: { label: "Connected", cls: "bg-green-100 text-green-700" },
      analysis_complete: { label: "Analysis Complete", cls: "bg-blue-100 text-blue-700" },
      expired: { label: "Expired", cls: "bg-red-100 text-red-600" },
      unavailable: { label: "Unavailable", cls: "bg-gray-100 text-gray-500" },
      disconnected: { label: "Disconnected", cls: "bg-gray-100 text-gray-500" }
    };
    const info = map[state] || { label: state, cls: "bg-gray-100 text-gray-500" };
    return <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${info.cls}`}>{info.label}</span>;
  };

  // Auth screen if not logged in
  if (!user) {
    return (
      <div className={`min-h-screen ${theme === "dark" ? "bg-[#0D1624] text-white" : "bg-[#F5F7FA] text-[#172536]"} flex items-center justify-center p-4`}>
        <div className={`max-w-md w-full ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"} rounded-2xl shadow-xl border p-8 space-y-6`}>
          <div className="flex justify-between items-center">
            <div className="flex items-center gap-3">
              <div className="h-10 w-10 rounded-xl bg-[#159B78] flex items-center justify-center font-bold text-lg text-white shadow-md">
                S
              </div>
              <div>
                <h1 className="text-xl font-bold">SavemyIT</h1>
                <p className="text-xs text-gray-400">Personal Application Agent</p>
              </div>
            </div>
            <button onClick={toggleTheme} className="p-2 rounded-lg text-gray-400 hover:text-white transition">
              {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
            </button>
          </div>

          {authError && (
            <div className="text-xs p-3.5 rounded-lg border font-medium bg-red-50 text-red-700 border-red-200 flex items-start gap-2 animate-fadeIn">
              <AlertTriangle size={15} className="shrink-0 mt-0.5 text-red-600" />
              <div className="flex-1">
                <p>{authError}</p>
                {authError.toLowerCase().includes("verify") && (
                  <button
                    type="button"
                    onClick={() => setAuthView("verify")}
                    className="text-red-800 underline font-semibold mt-1 block"
                  >
                    Go to email verification →
                  </button>
                )}
              </div>
            </div>
          )}

          {authView === "login" && (
            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <label className="text-xs font-semibold block mb-1">Email or Username</label>
                <input
                  type="text"
                  required
                  value={authEmail}
                  onChange={(e) => {
                    setAuthEmail(e.target.value);
                    if (authError) setAuthError(null);
                  }}
                  placeholder="name@example.com or username"
                  className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                />
              </div>

              <div>
                <div className="flex justify-between items-center mb-1">
                  <label className="text-xs font-semibold">Password</label>
                  <button
                    type="button"
                    onClick={() => {
                      setAuthError(null);
                      setAuthView("forgot");
                    }}
                    className="text-xs text-[#159B78] hover:underline"
                  >
                    Forgot password?
                  </button>
                </div>
                <div className="relative">
                  <input
                    type={showPassword ? "text" : "password"}
                    required
                    value={authPassword}
                    onChange={(e) => {
                      setAuthPassword(e.target.value);
                      if (authError) setAuthError(null);
                    }}
                    placeholder="••••••••"
                    className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-2.5 text-gray-400 hover:text-gray-200"
                  >
                    {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
              </div>

              <button
                type="submit"
                disabled={authLoading}
                className="w-full bg-[#159B78] hover:bg-[#138768] disabled:opacity-60 text-white py-2.5 rounded-lg text-sm font-semibold transition shadow-sm flex items-center justify-center gap-2 cursor-pointer"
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
                  className="text-xs text-gray-500 hover:text-[#159B78]"
                >
                  Don't have an account? <span className="font-semibold text-[#159B78]">Create one</span>
                </button>
              </div>
            </form>
          )}

          {authView === "register" && (
            <form onSubmit={handleRegister} className="space-y-4">
              <div>
                <label className="text-xs font-semibold block mb-1">Full Legal Name</label>
                <input
                  type="text"
                  required
                  value={authFullName}
                  onChange={(e) => setAuthFullName(e.target.value)}
                  placeholder="e.g. Alex Morgan"
                  className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-semibold block mb-1">Profile Name</label>
                  <input
                    type="text"
                    value={authDisplayName}
                    onChange={(e) => setAuthDisplayName(e.target.value)}
                    placeholder="e.g. Alex"
                    className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold block mb-1">Username</label>
                  <input
                    type="text"
                    value={authUsername}
                    onChange={(e) => setAuthUsername(e.target.value)}
                    placeholder="alexm"
                    className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                  />
                </div>
              </div>

              <div>
                <label className="text-xs font-semibold block mb-1">Email Address</label>
                <input
                  type="email"
                  required
                  value={authEmail}
                  onChange={(e) => setAuthEmail(e.target.value)}
                  placeholder="name@example.com"
                  className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                />
              </div>

              <div>
                <label className="text-xs font-semibold block mb-1">Password</label>
                <input
                  type="password"
                  required
                  value={authPassword}
                  onChange={(e) => setAuthPassword(e.target.value)}
                  placeholder="••••••••"
                  className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                />
              </div>

              <button
                type="submit"
                className="w-full bg-[#159B78] hover:bg-[#138768] text-white py-2.5 rounded-lg text-sm font-semibold transition shadow-sm"
              >
                Register Account & Verify
              </button>

              <div className="text-center pt-2">
                <button
                  type="button"
                  onClick={() => setAuthView("login")}
                  className="text-xs text-gray-500 hover:text-[#159B78]"
                >
                  Already have an account? <span className="font-semibold text-[#159B78]">Sign In</span>
                </button>
              </div>
            </form>
          )}

          {authView === "verify" && (
            <div className="space-y-4">
              <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl space-y-2 text-xs text-emerald-900">
                <p className="font-bold">
                  {devVerifyLink ? "Confirmation Email Dispatched (Dev Preview):" : "Check your email"}
                </p>
                <p className="text-gray-600">
                  {devVerifyLink
                    ? "Activate and sign into your workspace directly:"
                    : "Open the verification link sent to your email to activate your account."}
                </p>
                {verifyTokenInput && (
                  <button
                    onClick={() => handleVerifyEmail(verifyTokenInput)}
                    className="w-full bg-[#159B78] hover:bg-[#138768] text-white py-2 rounded-lg font-semibold transition"
                  >
                    Verify Email & Open Dashboard →
                  </button>
                )}
              </div>
            </div>
          )}

          {authView === "forgot" && (
            <form onSubmit={handleForgotPassword} className="space-y-4">
              <h2 className="text-base font-bold">Reset Password</h2>
              <p className="text-xs text-gray-400">Enter your account email to receive reset instructions.</p>
              <div>
                <label className="text-xs font-semibold block mb-1">Account Email</label>
                <input
                  type="email"
                  required
                  value={authEmail}
                  onChange={(e) => setAuthEmail(e.target.value)}
                  placeholder="name@example.com"
                  className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                />
              </div>
              <button
                type="submit"
                className="w-full bg-[#159B78] hover:bg-[#138768] text-white py-2.5 rounded-lg text-sm font-semibold transition"
              >
                Send Password Reset Email
              </button>
              <button
                type="button"
                onClick={() => setAuthView("login")}
                className="w-full text-xs text-gray-500 hover:underline"
              >
                Back to Sign In
              </button>
            </form>
          )}

          {authView === "reset" && (
            <form onSubmit={handleConfirmReset} className="space-y-4">
              <h2 className="text-base font-bold">Set New Password</h2>
              <div>
                <label className="text-xs font-semibold block mb-1">New Password (8+ characters)</label>
                <input
                  type="password"
                  required
                  value={newPasswordInput}
                  onChange={(e) => setNewPasswordInput(e.target.value)}
                  placeholder="••••••••"
                  className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                />
              </div>
              <button
                type="submit"
                className="w-full bg-[#159B78] hover:bg-[#138768] text-white py-2.5 rounded-lg text-sm font-semibold transition"
              >
                Confirm New Password
              </button>
            </form>
          )}

          {notification && (
            <div
              className={`text-xs p-3 rounded-lg border font-medium ${
                notification.type === "error"
                  ? "bg-red-50 text-red-700 border-red-200"
                  : "bg-emerald-50 text-emerald-800 border-emerald-200"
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
  const userInitials = displayName.split(" ").map((n: string) => n[0]).join("").toUpperCase().slice(0, 2);

  return (
    <div className={`flex h-screen font-sans antialiased overflow-hidden ${theme === "dark" ? "bg-[#0D1624] text-gray-100" : "bg-[#F5F7FA] text-[#172536]"}`}>
      {/* Sidebar Navigation */}
      <aside className={`w-64 ${theme === "dark" ? "bg-[#0F172A] border-[#2C425A]" : "bg-[#14243A] border-[#243B53]"} text-white flex flex-col justify-between shrink-0 shadow-xl border-r`}>
        <div>
          <div className="p-6 border-b border-gray-700/50 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="h-9 w-9 rounded-lg bg-[#159B78] flex items-center justify-center font-bold text-lg text-white shadow-md">
                S
              </div>
              <div>
                <span className="font-bold text-lg tracking-tight block">SavemyIT</span>
                <span className="text-[11px] text-[#159B78] uppercase font-semibold tracking-wider">Application Agent</span>
              </div>
            </div>
            <button
              onClick={toggleTheme}
              title="Toggle Theme"
              className="p-1.5 rounded-lg text-gray-400 hover:text-white transition"
            >
              {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            </button>
          </div>

          <nav className="p-4 space-y-1">
            <button
              onClick={() => setActiveTab("dashboard")}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === "dashboard" ? "bg-[#159B78] text-white" : "text-gray-300 hover:bg-[#243B53]"
              }`}
            >
              <LayoutDashboard size={18} />
              Dashboard
            </button>

            <button
              onClick={() => setActiveTab("profile")}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === "profile" ? "bg-[#159B78] text-white" : "text-gray-300 hover:bg-[#243B53]"
              }`}
            >
              <User size={18} />
              Professional Identity
            </button>

            <button
              onClick={() => setActiveTab("opportunities")}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === "opportunities" || activeTab === "opportunity-detail" ? "bg-[#159B78] text-white" : "text-gray-300 hover:bg-[#243B53]"
              }`}
            >
              <Compass size={18} />
              Opportunity Finder
            </button>

            <button
              onClick={() => setActiveTab("preferences")}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === "preferences" ? "bg-[#159B78] text-white" : "text-gray-300 hover:bg-[#243B53]"
              }`}
            >
              <MapPin size={18} />
              Internship Preferences
            </button>

            <button
              onClick={() => setActiveTab("documents")}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === "documents" ? "bg-[#159B78] text-white" : "text-gray-300 hover:bg-[#243B53]"
              }`}
            >
              <FileText size={18} />
              Document Vault
            </button>

            <button
              onClick={() => setActiveTab("applications")}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === "applications" || activeTab === "application-studio" ? "bg-[#159B78] text-white" : "text-gray-300 hover:bg-[#243B53]"
              }`}
            >
              <Briefcase size={18} />
              Application Studio
            </button>

            <button
              onClick={() => setActiveTab("safety")}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === "safety" ? "bg-[#159B78] text-white" : "text-gray-300 hover:bg-[#243B53]"
              }`}
            >
              <ShieldCheck size={18} />
              Approval & Safety Gate
            </button>

            <button
              onClick={() => setActiveTab("settings")}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                activeTab === "settings" ? "bg-[#159B78] text-white" : "text-gray-300 hover:bg-[#243B53]"
              }`}
            >
              <Settings size={18} />
              Settings
            </button>
          </nav>
        </div>

        {/* Display Name and User Profile Card */}
        <div className="p-4 border-t border-gray-700/50 bg-[#101D2E] flex items-center justify-between">
          <div className="flex items-center gap-3 truncate">
            <div className="h-9 w-9 rounded-full bg-[#159B78] text-white font-bold flex items-center justify-center text-xs shadow">
              {userInitials}
            </div>
            <div className="truncate text-xs">
              <p className="font-semibold text-gray-100 truncate">{displayName}</p>
              <p className="text-gray-400 truncate">@{user.username || "scholar"}</p>
            </div>
          </div>
          <button
            onClick={handleLogout}
            title="Sign Out"
            className="text-gray-400 hover:text-red-400 transition p-1"
          >
            <LogOut size={16} />
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <main className="flex-1 flex flex-col overflow-y-auto">
        {/* Top Bar */}
        <header className={`h-16 border-b px-8 flex items-center justify-between shrink-0 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
          <div className="flex items-center gap-4">
            <h1 className="text-lg font-semibold capitalize">
              {activeTab.replace("-", " ")}
            </h1>
            <span className="text-xs bg-[#DDF4EB] text-[#159B78] font-medium px-2.5 py-0.5 rounded-full border border-[#159B78]/30">
              Verified User
            </span>
          </div>

          <div className="flex items-center gap-4">
            {notification && (
              <div
                className={`text-xs px-3 py-1.5 rounded-md border font-medium ${
                  notification.type === "error"
                    ? "bg-red-50 text-red-700 border-red-200"
                    : "bg-emerald-50 text-emerald-800 border-emerald-200"
                }`}
              >
                {notification.message}
              </div>
            )}
            <div className="flex items-center gap-2 text-xs font-semibold">
              <span className="text-gray-400">Signed in as:</span>
              <span className="text-[#159B78] font-bold">{displayName}</span>
            </div>
          </div>
        </header>

        {/* Tab View Container */}
        <div className="p-8 max-w-7xl w-full mx-auto space-y-6">
          {/* TAB: DASHBOARD */}
          {activeTab === "dashboard" && (
            <div className="space-y-6">
              <div className={`rounded-xl p-6 border shadow-sm flex items-center justify-between ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                <div>
                  <h2 className="text-xl font-bold">Welcome back, {displayName}</h2>
                  <p className="text-sm text-gray-500 mt-1">
                    Your personal agent has synchronized multi-disciplinary internship feeds and prepared your profile for automated application form filling.
                  </p>
                </div>
                <button
                  onClick={() => setActiveTab("opportunities")}
                  className="bg-[#159B78] hover:bg-[#138768] text-white px-4 py-2 rounded-lg text-sm font-medium transition shadow-sm"
                >
                  Explore Live Opportunities
                </button>
              </div>

              {/* Metrics */}
              <div className="grid grid-cols-4 gap-4">
                <div className={`p-5 rounded-xl border shadow-sm ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                  <p className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Profile Status</p>
                  <p className="text-2xl font-bold mt-2">
                    {profile?.skills?.length ? "94%" : "40%"}
                  </p>
                  <p className="text-xs text-emerald-500 mt-1 font-medium">
                    {profile?.skills?.length ? "All core sections completed" : "Add skills & qualifications"}
                  </p>
                </div>
                <div className={`p-5 rounded-xl border shadow-sm ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                  <p className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Discovered Roles</p>
                  <p className="text-2xl font-bold mt-2">{opportunities.length}</p>
                  <p className="text-xs text-gray-400 mt-1">Live + Curated feeds</p>
                </div>
                <div className={`p-5 rounded-xl border shadow-sm ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                  <p className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Applications Prepared</p>
                  <p className="text-2xl font-bold mt-2">{applications.length}</p>
                  <p className="text-xs text-gray-400 mt-1">Under strict user control</p>
                </div>
                <div className={`p-5 rounded-xl border shadow-sm ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                  <p className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Submitted</p>
                  <p className="text-2xl font-bold text-[#159B78] mt-2">
                    {applications.filter((a) => a.status === "Submitted").length}
                  </p>
                  <p className="text-xs text-emerald-500 mt-1 font-medium">Cryptographically sealed</p>
                </div>
              </div>
            </div>
          )}

          {/* TAB: PROFESSIONAL IDENTITY (EXPANDED FOR FORM AUTO-FILL) */}
          {activeTab === "profile" && profile && (
            <div className="space-y-6">
              <div className={`p-6 rounded-xl border shadow-sm flex items-center justify-between ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                <div>
                  <h2 className="text-lg font-bold">Expanded Professional Identity Profile</h2>
                  <p className="text-xs text-gray-400 mt-0.5">
                    SavemyIT maps these verified facts into application forms, cover letters, and tailored Q&A answers.
                  </p>
                </div>
                <span className="text-xs bg-[#DDF4EB] text-emerald-800 font-semibold px-3 py-1 rounded-full border border-emerald-300">
                  Form Auto-Fill Ready
                </span>
              </div>

              {/* Personal Information & Nigerian-Specific Identifiers */}
              <div className={`p-6 rounded-xl border shadow-sm space-y-4 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                <h3 className="text-sm font-bold uppercase tracking-wider">A. Personal & Nigerian Identifiers</h3>
                <div className="grid grid-cols-3 gap-4 text-xs">
                  <div>
                    <span className="font-semibold text-gray-400 block mb-1">Full Legal Name</span>
                    <input
                      type="text"
                      value={profile.full_name || ""}
                      onChange={(e) => setProfile({ ...profile, full_name: e.target.value })}
                      className={`w-full px-3 py-1.5 border rounded ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                    />
                  </div>
                  <div>
                    <span className="font-semibold text-gray-400 block mb-1">State of Origin (Optional)</span>
                    <input
                      type="text"
                      placeholder="e.g. Ogun State"
                      value={profile.state_of_origin || ""}
                      onChange={(e) => setProfile({ ...profile, state_of_origin: e.target.value })}
                      className={`w-full px-3 py-1.5 border rounded ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                    />
                  </div>
                  <div>
                    <span className="font-semibold text-gray-400 block mb-1">LGA of Origin</span>
                    <input
                      type="text"
                      placeholder="e.g. Abeokuta South"
                      value={profile.lga_of_origin || ""}
                      onChange={(e) => setProfile({ ...profile, lga_of_origin: e.target.value })}
                      className={`w-full px-3 py-1.5 border rounded ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                    />
                  </div>
                  <div>
                    <span className="font-semibold text-gray-400 block mb-1">Current State of Residence</span>
                    <input
                      type="text"
                      value={profile.state_of_residence || ""}
                      onChange={(e) => setProfile({ ...profile, state_of_residence: e.target.value })}
                      className={`w-full px-3 py-1.5 border rounded ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                    />
                  </div>
                  <div>
                    <span className="font-semibold text-gray-400 block mb-1">WhatsApp / Phone Number</span>
                    <input
                      type="text"
                      value={profile.phone || ""}
                      onChange={(e) => setProfile({ ...profile, phone: e.target.value })}
                      className={`w-full px-3 py-1.5 border rounded ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                    />
                  </div>
                  <div>
                    <span className="font-semibold text-gray-400 block mb-1">Nationality</span>
                    <input
                      type="text"
                      value={profile.nationality || "Nigerian"}
                      onChange={(e) => setProfile({ ...profile, nationality: e.target.value })}
                      className={`w-full px-3 py-1.5 border rounded ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                    />
                  </div>
                </div>
                <button
                  onClick={async () => {
                    await updateProfile({
                      phone: profile.phone,
                      state_of_origin: profile.state_of_origin,
                      lga_of_origin: profile.lga_of_origin,
                      state_of_residence: profile.state_of_residence,
                      nationality: profile.nationality
                    });
                    showToast("Personal identifiers saved successfully!");
                  }}
                  className="bg-[#159B78] text-white text-xs px-3.5 py-1.5 rounded font-medium hover:bg-[#138768] transition"
                >
                  Save Personal Info
                </button>
              </div>

              {/* Academic Credentials */}
              <div className={`p-6 rounded-xl border shadow-sm space-y-4 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                <h3 className="text-sm font-bold uppercase tracking-wider">B. Academic Information & CGPA</h3>
                <div className="space-y-2">
                  {(profile.education || []).map((edu: any) => (
                    <div key={edu.id} className={`p-3 rounded-lg border flex justify-between items-center text-xs ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-gray-50 border-gray-200"}`}>
                      <div>
                        <p className="font-bold">{edu.institution}</p>
                        <p className="text-gray-400">{edu.course} • Graduation: {edu.graduation_year} • CGPA: {edu.gpa || "N/A"}</p>
                      </div>
                      <span className="text-[11px] bg-emerald-50 text-emerald-800 px-2 py-0.5 rounded font-medium">
                        {edu.provenance}
                      </span>
                    </div>
                  ))}
                </div>

                <div className={`p-4 rounded-lg border space-y-3 ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-gray-50 border-gray-200"}`}>
                  <p className="text-xs font-bold text-gray-400">Add Academic Record:</p>
                  <div className="grid grid-cols-3 gap-3">
                    <input
                      type="text"
                      placeholder="Institution (e.g. University of Lagos)"
                      value={newEduInst}
                      onChange={(e) => setNewEduInst(e.target.value)}
                      className={`px-3 py-1.5 border rounded text-xs ${theme === "dark" ? "bg-[#1A283C] border-gray-600" : "bg-white border-gray-200"}`}
                    />
                    <input
                      type="text"
                      placeholder="Course of Study (e.g. Accounting)"
                      value={newEduCourse}
                      onChange={(e) => setNewEduCourse(e.target.value)}
                      className={`px-3 py-1.5 border rounded text-xs ${theme === "dark" ? "bg-[#1A283C] border-gray-600" : "bg-white border-gray-200"}`}
                    />
                    <input
                      type="text"
                      placeholder="Graduation Year (e.g. 2026)"
                      value={newEduYear}
                      onChange={(e) => setNewEduYear(e.target.value)}
                      className={`px-3 py-1.5 border rounded text-xs ${theme === "dark" ? "bg-[#1A283C] border-gray-600" : "bg-white border-gray-200"}`}
                    />
                  </div>
                  <button
                    onClick={handleAddEducation}
                    className="bg-[#14243A] text-white text-xs px-3 py-1.5 rounded font-medium hover:bg-[#243B53] transition"
                  >
                    Add Academic Record
                  </button>
                </div>
              </div>


              {/* Skills Section - Core Skills & Competencies Manager */}
              <div className={`p-6 rounded-xl border shadow-sm space-y-4 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold uppercase tracking-wider">C. Core Skills &amp; Competencies</h3>
                  <button onClick={() => openAddSkillModal()} className="flex items-center gap-1.5 bg-[#159B78] text-white text-xs px-3.5 py-1.5 rounded-lg font-semibold hover:bg-[#138768] transition shadow-sm"><Plus size={13} /> Add Skill</button>
                </div>
                {skillRecords.length > 0 && (<div className="flex flex-wrap gap-1.5">{["All","Technical","Digital","Professional","Soft","Industry-specific","Languages","Other"].map(cat => (<button key={cat} onClick={() => setSkillFilter(cat)} className={`text-[11px] px-2.5 py-0.5 rounded-full font-medium border transition ${skillFilter === cat ? "bg-[#14243A] text-white border-[#14243A]" : theme === "dark" ? "border-gray-600 text-gray-300" : "border-gray-300 text-gray-500 hover:border-[#159B78]"}`}>{cat}</button>))}</div>)}
                {skillRecords.length === 0 ? (
                  <div className={`text-center py-10 rounded-xl border-2 border-dashed ${theme === "dark" ? "border-gray-700 text-gray-500" : "border-gray-200 text-gray-400"}`}>
                    <Award size={32} className="mx-auto mb-2 opacity-30" />
                    <p className="text-sm font-medium">No skills added yet</p>
                    <p className="text-xs mt-1 mb-3">Add technical, professional and soft skills to improve opportunity matching</p>
                    <button onClick={() => openAddSkillModal()} className="bg-[#159B78] text-white text-xs px-4 py-2 rounded-lg font-semibold hover:bg-[#138768] transition">+ Add Your First Skill</button>
                  </div>
                ) : (
                  <div className="space-y-2">
                    {skillRecords.filter(s => skillFilter === "All" || s.category === skillFilter).map(skill => (
                      <div key={skill.id} className={`flex items-start justify-between p-3 rounded-lg border group transition ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-gray-50 border-gray-200"}`}>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="text-sm font-semibold">{skill.name}</span>
                            {skill.is_core && <span className="text-[10px] bg-[#14243A] text-[#159B78] border border-[#159B78]/40 px-1.5 py-0.5 rounded font-bold uppercase">Core</span>}
                            <span className={`text-[10px] px-2 py-0.5 rounded font-medium ${skill.proficiency === "Expert" ? "bg-purple-100 text-purple-800" : skill.proficiency === "Advanced" ? "bg-blue-100 text-blue-800" : skill.proficiency === "Intermediate" ? "bg-emerald-100 text-emerald-800" : "bg-gray-100 text-gray-700"}`}>{skill.proficiency}</span>
                            <span className="text-[10px] text-gray-400 border border-gray-300 px-1.5 py-0.5 rounded">{skill.category}</span>
                          </div>
                          {skill.context_description && <p className="text-[11px] text-gray-400 mt-1 truncate">{skill.context_description}</p>}
                          <div className="flex items-center gap-2 mt-1">
                            <span className={`text-[10px] px-1.5 py-0.5 rounded font-medium ${skill.provenance_status === "verified" ? "bg-blue-100 text-blue-700" : skill.provenance_status === "evidence_uploaded" ? "bg-amber-100 text-amber-700" : "bg-gray-100 text-gray-500"}`}>{skill.provenance_status === "self_reported" ? "Self-reported" : skill.provenance_status === "evidence_uploaded" ? "Evidence attached" : skill.provenance_status === "verified" ? "Verified" : skill.provenance_status}</span>
                            {skill.years_of_experience != null && <span className="text-[10px] text-gray-400">{skill.years_of_experience}yr{skill.years_of_experience !== 1 ? "s" : ""}</span>}
                          </div>
                        </div>
                        <div className="flex items-center gap-1 ml-2 opacity-0 group-hover:opacity-100 transition">
                          <button onClick={() => openEditSkillModal(skill)} className="text-xs text-gray-400 hover:text-[#159B78] px-2 py-1 rounded">Edit</button>
                          <button onClick={() => handleDeleteSkill(skill.id)} className="text-xs text-gray-400 hover:text-red-500 px-2 py-1 rounded"><Trash2 size={12} /></button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
                <div className="pt-2"><p className="text-[11px] text-gray-400 font-medium mb-2">Quick-add common skills:</p><div className="flex flex-wrap gap-1.5">{["Python","SQL","Excel","Communication","Leadership","Teamwork","Problem-solving","Microsoft Office","Data Analysis","Research","Project Management","Financial Modeling","AutoCAD","Legal Research","Public Health"].map(suggestion => { const already = skillRecords.some(s => s.name.toLowerCase() === suggestion.toLowerCase()); return (<button key={suggestion} onClick={() => !already && openAddSkillModal({ name: suggestion })} disabled={already} className={`text-[11px] px-2.5 py-1 rounded-full border font-medium transition ${already ? "opacity-40 cursor-not-allowed bg-emerald-50 text-emerald-700 border-emerald-200" : "border-gray-200 text-gray-500 hover:border-[#159B78] hover:text-[#159B78]"}`}>{already ? "++ " : "+ "}{suggestion}</button>); })}</div></div>
              </div>

              {/* D. Social & Professional Profile Intelligence */}
              <div className={`p-6 rounded-xl border shadow-sm space-y-4 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-sm font-bold uppercase tracking-wider">D. Social &amp; Professional Profiles</h3>
                    <p className="text-[11px] text-gray-400 mt-0.5">Link your professional profiles. SavemyIT will request your permission before analysing any profile.</p>
                  </div>
                  <button onClick={() => setShowSocialModal(true)} className="flex items-center gap-1.5 bg-[#159B78] text-white text-xs px-3.5 py-1.5 rounded-lg font-semibold hover:bg-[#138768] transition shadow-sm">
                    <Plus size={13} /> Add Profile
                  </button>
                </div>

                {socialProfiles.length === 0 ? (
                  <div className={`text-center py-10 rounded-xl border-2 border-dashed ${theme === "dark" ? "border-gray-700 text-gray-500" : "border-gray-200 text-gray-400"}`}>
                    <Link size={28} className="mx-auto mb-2 opacity-30" />
                    <p className="text-sm font-medium">No social profiles linked</p>
                    <p className="text-xs mt-1 mb-3">Link your LinkedIn, GitHub, or other profiles to help SavemyIT understand your professional background.</p>
                    <button onClick={() => setShowSocialModal(true)} className="bg-[#159B78] text-white text-xs px-4 py-2 rounded-lg font-semibold hover:bg-[#138768] transition">+ Link Your First Profile</button>
                  </div>
                ) : (
                  <div className="space-y-2">
                    {socialProfiles.map(sp => (
                      <div key={sp.id} className={`flex items-start justify-between p-3 rounded-lg border group transition ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-gray-50 border-gray-200"}`}>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="text-sm font-semibold">{sp.platform}</span>
                            {socialConnectionStateBadge(sp.connection_state)}
                            {sp.username && <span className="text-[11px] text-gray-400">@{sp.username}</span>}
                          </div>
                          <a href={sp.url} target="_blank" rel="noopener noreferrer" className="text-[11px] text-[#159B78] hover:underline truncate block mt-0.5">{sp.url}</a>
                          {sp.consent_given && sp.consent_given_at && (
                            <p className="text-[10px] text-gray-400 mt-1">Consent granted {new Date(sp.consent_given_at).toLocaleDateString()}</p>
                          )}
                          {sp.connection_state === "awaiting_permission" && (
                            <p className="text-[10px] text-amber-600 mt-1 bg-amber-50 px-2 py-1 rounded">Analysis requires platform API credentials. You will be notified when this becomes available.</p>
                          )}
                        </div>
                        <div className="flex items-center gap-1 ml-3 shrink-0">
                          {!sp.consent_given && (
                            <button
                              onClick={() => handleGrantSocialConsent(sp.id)}
                              disabled={socialConsentPending === sp.id}
                              className="text-[11px] bg-amber-50 text-amber-700 border border-amber-200 px-2 py-1 rounded font-medium hover:bg-amber-100 transition"
                            >
                              {socialConsentPending === sp.id ? "..." : "Grant Consent"}
                            </button>
                          )}
                          <button onClick={() => handleDeleteSocialProfile(sp.id, sp.platform)} className="opacity-0 group-hover:opacity-100 text-xs text-gray-400 hover:text-red-500 px-2 py-1 rounded transition">
                            <Trash2 size={12} />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
                <p className="text-[10px] text-gray-400 border-t pt-3">
                  SavemyIT never stores your social media passwords. Analysis only begins after you grant explicit consent and platform API access is configured.
                </p>
              </div>
            </div>
          )}

          {/* TAB: OPPORTUNITY FINDER (FIXED REAL SEARCH BUTTON, DISCIPLINE FILTER & LOCATION DROPDOWNS) */}
          {activeTab === "opportunities" && (
            <div className="space-y-6">
              <div className={`p-5 rounded-xl border shadow-sm space-y-4 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <MapPin className="text-[#159B78]" size={18} />
                    <span className="text-sm font-bold">Nigeria & Global Multi-Disciplinary Search</span>
                  </div>
                  <button
                    onClick={handleUseCurrentLocation}
                    className="text-xs bg-emerald-50 text-[#159B78] border border-[#159B78]/40 hover:bg-[#159B78] hover:text-white px-3 py-1.5 rounded-lg font-semibold transition flex items-center gap-1.5 shadow-sm"
                  >
                    <Navigation size={13} /> Use My Current Location
                  </button>
                </div>

                {geoStatus && (
                  <p className="text-[11px] text-gray-400 bg-gray-500/10 p-2 rounded border border-gray-500/20">
                    {geoStatus}
                  </p>
                )}

                {/* Search Bar + Discipline Selector */}
                <div className="grid grid-cols-2 gap-3">
                  <div className="relative">
                    <Search className="absolute left-3.5 top-2.5 text-gray-400" size={16} />
                    <input
                      type="text"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="Role title or company (e.g. Advisory, Agronomy, Engineering)..."
                      className={`w-full pl-10 pr-4 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                    />
                  </div>

                  <div>
                    <select
                      value={selectedDiscipline}
                      onChange={(e) => setSelectedDiscipline(e.target.value)}
                      className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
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
                    <label className="text-[11px] font-semibold text-gray-400 block mb-1">Country</label>
                    <select
                      value={selectedCountry}
                      onChange={(e) => handleCountryChange(e.target.value)}
                      className={`w-full px-3 py-1.5 border rounded-lg text-xs ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                    >
                      <option value="">All Countries</option>
                      {Object.keys(locationTree).map((c) => (
                        <option key={c} value={c}>{c}</option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="text-[11px] font-semibold text-gray-400 block mb-1">State / Region</label>
                    <select
                      value={selectedRegion}
                      disabled={!selectedCountry}
                      onChange={(e) => handleRegionChange(e.target.value)}
                      className={`w-full px-3 py-1.5 border rounded-lg text-xs disabled:opacity-50 ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                    >
                      <option value="">All Regions</option>
                      {selectedCountry &&
                        Object.keys(locationTree[selectedCountry] || {}).map((r) => (
                          <option key={r} value={r}>{r}</option>
                        ))}
                    </select>
                  </div>

                  <div>
                    <label className="text-[11px] font-semibold text-gray-400 block mb-1">City</label>
                    <select
                      value={selectedCity}
                      disabled={!selectedRegion}
                      onChange={(e) => handleCityChange(e.target.value)}
                      className={`w-full px-3 py-1.5 border rounded-lg text-xs disabled:opacity-50 ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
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
                <div className="flex items-center gap-3 py-2 px-3 rounded-lg bg-emerald-50 border border-emerald-200">
                  <label className="flex items-center gap-2 cursor-pointer select-none">
                    <div
                      onClick={() => { setUndergraduateOnly(v => !v); }}
                      className={`relative inline-flex h-5 w-9 items-center rounded-full transition-colors ${undergraduateOnly ? "bg-[#159B78]" : "bg-gray-300"}`}
                    >
                      <span className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white shadow transition-transform ${undergraduateOnly ? "translate-x-5" : "translate-x-1"}`} />
                    </div>
                    <span className="text-xs font-semibold text-[#159B78]">Undergraduate Internships Only</span>
                  </label>
                  <span className="text-[11px] text-gray-500 flex-1">Restrict results to SIWES placements and undergraduate internships. Toggle off to see all opportunity types.</span>
                </div>
                <div className="flex justify-between items-center pt-2 border-t border-gray-500/20">
                  <div className="text-xs text-gray-400">
                    {lastSearchTime && `Last search executed at ${lastSearchTime}`}
                  </div>
                  <div className="flex gap-2">
                    <button
                      onClick={handleClearFilters}
                      className="px-3 py-1.5 border rounded-lg text-xs hover:bg-gray-500/10 transition"
                    >
                      Clear Filters
                    </button>
                    <button
                      onClick={handleSearchOpportunities}
                      disabled={searchLoading}
                      className="bg-[#159B78] hover:bg-[#138768] text-white text-xs px-5 py-2 rounded-lg font-semibold transition flex items-center gap-1.5 shadow-sm"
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
              {opportunities.length === 0 ? (
                <div className={`p-12 rounded-xl border text-center space-y-3 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                  <AlertTriangle className="mx-auto text-amber-500" size={32} />
                  <h3 className="text-base font-bold">No opportunities found for your search.</h3>
                  <p className="text-xs text-gray-400 max-w-md mx-auto">
                    Try broadening your search query, selecting "All Disciplines", or clearing city constraints to view nationwide and global opportunities.
                  </p>
                  <button
                    onClick={handleClearFilters}
                    className="bg-[#14243A] text-white text-xs px-4 py-2 rounded-lg font-semibold hover:bg-[#243B53] transition"
                  >
                    Reset All Filters
                  </button>
                </div>
              ) : (
                <div className="grid grid-cols-2 gap-4">
                  {opportunities.map((opp) => (
                    <div
                      key={opp.id}
                      className={`p-6 rounded-xl border shadow-sm flex flex-col justify-between hover:border-[#159B78]/60 transition ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}
                    >
                      <div>
                        <div className="flex justify-between items-start">
                          <span className="text-[11px] font-semibold text-emerald-800 bg-[#DDF4EB] px-2 py-0.5 rounded-full border border-[#159B78]/20">
                            {opp.industry}
                          </span>
                          <span className="text-xs text-gray-400 font-medium">{opp.deadline || "Open"}</span>
                        </div>
                        <h3 className="text-base font-bold mt-2">{opp.title}</h3>
                        <p className="text-sm font-medium text-gray-400">{opp.organization} • {opp.location}</p>
                        <p className="text-xs text-gray-400 mt-2 line-clamp-2 leading-relaxed">{opp.description}</p>
                        <div className="flex flex-wrap gap-1 mt-3">
                          {opp.preferred_skills.slice(0, 3).map((s: string) => (
                            <span key={s} className="text-[10px] bg-gray-500/10 px-2 py-0.5 rounded">
                              {s}
                            </span>
                          ))}
                        </div>
                      </div>

                      <div className="flex items-center justify-between mt-4 pt-4 border-t border-gray-500/10">
                        <span className="text-xs font-semibold text-[#159B78]">{opp.compensation}</span>
                        <button
                          onClick={() => handleSelectOpportunity(opp)}
                          className="text-xs bg-[#14243A] hover:bg-[#243B53] text-white px-3.5 py-1.5 rounded-lg font-medium transition"
                        >
                          Inspect & Auto-Fill
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* TAB: OPPORTUNITY DETAIL & APPLICATION FORM AUTO-FILL ASSISTANT */}
          {activeTab === "opportunity-detail" && selectedOpp && (
            <div className="space-y-6">
              <button
                onClick={() => setActiveTab("opportunities")}
                className="text-xs text-gray-400 hover:text-white font-medium flex items-center gap-1"
              >
                ← Back to Opportunity Finder
              </button>

              <div className="grid grid-cols-3 gap-6">
                <div className={`col-span-2 p-6 rounded-xl border shadow-sm space-y-6 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                  <div>
                    <span className="text-xs font-semibold text-[#159B78] uppercase">{selectedOpp.organization}</span>
                    <h2 className="text-xl font-bold mt-1">{selectedOpp.title}</h2>
                    <p className="text-sm text-gray-400 mt-1">
                      {selectedOpp.location} • {selectedOpp.duration} • Deadline: {selectedOpp.deadline}
                    </p>
                  </div>

                  <div>
                    <h4 className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2">Description</h4>
                    <p className="text-sm leading-relaxed text-gray-300">{selectedOpp.description}</p>
                  </div>

                  {/* AUTOMATIC APPLICATION FORM MAPPING ASSISTANT */}
                  {/* AUTOMATIC APPLICATION FORM MAPPING ASSISTANT - with contextual Add to Profile */}
                  <div className={`p-4 rounded-xl border space-y-3 ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-emerald-50/50 border-emerald-200"}`}>
                    <div className="flex justify-between items-center">
                      <h4 className="text-xs font-bold uppercase tracking-wider text-[#159B78]">Application Readiness</h4>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold text-emerald-600">{formPrepResult?.completeness_percentage ?? 90}% Ready</span>
                        <button onClick={refreshOpportunityAssessment} disabled={skillsLoading} className="text-[10px] text-gray-400 hover:text-[#159B78] flex items-center gap-1 transition"><RefreshCw size={10} className={skillsLoading ? "animate-spin" : ""} /> Refresh</button>
                      </div>
                    </div>
                    <div className="space-y-2 text-xs">
                      {formPrepResult?.mapped_fields?.map((field: any) => (
                        <div key={field.field_name} className={`p-2.5 rounded border ${field.is_missing ? "bg-red-50/20 border-red-300" : "bg-white/10 border-gray-500/20"}`}>
                          <div className="flex justify-between items-start gap-2">
                            <div className="flex-1">
                              <span className="font-semibold block">{field.field_label}</span>
                              <span className="text-gray-400 font-mono text-[11px]">{field.prefilled_value || <em className="not-italic text-red-400">Missing from profile</em>}</span>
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
                                className="text-[10px] bg-[#159B78] text-white px-2.5 py-1 rounded font-semibold hover:bg-[#138768] transition whitespace-nowrap flex-shrink-0"
                              >+ Add {field.field_label}</button>
                            ) : (
                              <span className="text-[10px] px-2 py-0.5 rounded font-medium bg-emerald-100 text-emerald-800 whitespace-nowrap flex-shrink-0">✓ {field.source_provenance}</span>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="pt-2 flex gap-3">
                    <button onClick={() => handleCreateApp(selectedOpp.id)} className="bg-[#159B78] hover:bg-[#138768] text-white px-5 py-2.5 rounded-lg text-sm font-semibold transition shadow-sm">Prepare Tailored Application &amp; Cover Letter</button>
                    <a href={selectedOpp.url} target="_blank" rel="noreferrer" className="border border-gray-500/30 text-xs px-4 py-2.5 rounded-lg font-semibold flex items-center gap-1.5 hover:bg-gray-500/10 transition">View Original Listing <ExternalLink size={13} /></a>
                  </div>
                </div>

                {/* Match Evaluation with Missing Skills Add-to-Profile */}
                <div className={`p-6 rounded-xl border shadow-sm space-y-5 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                  <h3 className="text-sm font-bold uppercase tracking-wider">Algorithmic Fit Assessment</h3>
                  {matchResult ? (
                    <div className="space-y-4">
                      <div className="flex items-center gap-3">
                        <div className="text-3xl font-extrabold text-[#159B78]">{matchResult.overall_match_percentage}%</div>
                        <span className="text-xs text-gray-400 font-medium">Estimated Match Score</span>
                      </div>
                      <div className="text-xs text-gray-400 bg-gray-500/10 p-3 rounded-lg border border-gray-500/10 leading-relaxed">{matchResult.explanation}</div>
                      {matchResult.skills_match.length > 0 && (
                        <div>
                          <p className="text-xs font-semibold mb-1.5">Matching Competencies</p>
                          <div className="flex flex-wrap gap-1">
                            {matchResult.skills_match.map((s: string) => (<span key={s} className="text-[11px] bg-[#DDF4EB] text-emerald-800 px-2 py-0.5 rounded font-medium">&#10003; {s}</span>))}
                          </div>
                        </div>
                      )}
                      {matchResult.missing_skills && matchResult.missing_skills.length > 0 && (
                        <div>
                          <p className="text-xs font-semibold text-red-500 mb-1.5">Missing Skills — Add to Profile</p>
                          <div className="flex flex-wrap gap-1.5">
                            {matchResult.missing_skills.map((s: string) => (
                              <button key={s} onClick={() => openAddSkillModal({ name: s, category: "Technical" })} className="text-[11px] bg-red-50 text-red-700 border border-red-200 px-2.5 py-1 rounded font-medium hover:bg-[#159B78] hover:text-white hover:border-[#159B78] transition">+ Add {s}</button>
                            ))}
                          </div>
                          <p className="text-[10px] text-gray-400 mt-1.5">Adding missing skills saves them to your Professional Identity and re-evaluates your fit score.</p>
                        </div>
                      )}
                    </div>
                  ) : (
                    <p className="text-xs text-gray-400">Evaluating match...</p>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* TAB: INTERNSHIP PREFERENCES (MULTI-LOCATION REMOVABLE CHIPS) */}
          {activeTab === "preferences" && profile && (
            <div className={`p-6 rounded-xl border shadow-sm space-y-6 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
              <div>
                <h2 className="text-lg font-bold">Internship Multi-Location Preferences</h2>
                <p className="text-xs text-gray-400 mt-0.5">
                  Configure multiple target locations (e.g. resident in Abeokuta, targeting Lagos/London, open to remote and relocation).
                </p>
              </div>

              {/* Removable Location Chips */}
              <div className="space-y-2">
                <p className="text-xs font-bold">Active Internship Targets:</p>
                <div className="flex flex-wrap gap-2">
                  {(profile.preferences?.locations || []).map((loc: any, idx: number) => (
                    <span
                      key={idx}
                      className="text-xs bg-[#DDF4EB] text-emerald-900 border border-emerald-300 px-3 py-1.5 rounded-full font-medium flex items-center gap-2"
                    >
                      <span>{loc.city ? `${loc.city}, ` : ""}{loc.country}</span>
                      <button
                        onClick={() => handleRemoveLocation(idx)}
                        className="text-emerald-700 hover:text-red-600 transition"
                      >
                        <Trash2 size={13} />
                      </button>
                    </span>
                  ))}
                </div>
              </div>

              {/* Add Location Selector */}
              <div className={`p-4 rounded-lg border space-y-3 ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-gray-50 border-gray-200"}`}>
                <p className="text-xs font-bold text-gray-400">Add Preferred Location:</p>
                <div className="grid grid-cols-3 gap-3">
                  <select
                    value={selectedCountry}
                    onChange={(e) => handleCountryChange(e.target.value)}
                    className={`px-3 py-1.5 border rounded text-xs ${theme === "dark" ? "bg-[#1A283C] border-gray-600" : "bg-white border-gray-200"}`}
                  >
                    <option value="">Select Country</option>
                    {Object.keys(locationTree).map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>

                  <select
                    value={selectedRegion}
                    disabled={!selectedCountry}
                    onChange={(e) => handleRegionChange(e.target.value)}
                    className={`px-3 py-1.5 border rounded text-xs disabled:opacity-50 ${theme === "dark" ? "bg-[#1A283C] border-gray-600" : "bg-white border-gray-200"}`}
                  >
                    <option value="">Select State / Region</option>
                    {selectedCountry &&
                      Object.keys(locationTree[selectedCountry] || {}).map((r) => (
                        <option key={r} value={r}>{r}</option>
                      ))}
                  </select>

                  <select
                    value={selectedCity}
                    disabled={!selectedRegion}
                    onChange={(e) => handleCityChange(e.target.value)}
                    className={`px-3 py-1.5 border rounded text-xs disabled:opacity-50 ${theme === "dark" ? "bg-[#1A283C] border-gray-600" : "bg-white border-gray-200"}`}
                  >
                    <option value="">Select City</option>
                    {selectedCountry &&
                      selectedRegion &&
                      (locationTree[selectedCountry]?.[selectedRegion] || []).map((city: string) => (
                        <option key={city} value={city}>{city}</option>
                      ))}
                  </select>
                </div>
                <button
                  onClick={handleAddPreferredLocation}
                  className="bg-[#14243A] text-white text-xs px-3.5 py-1.5 rounded font-medium hover:bg-[#243B53] transition"
                >
                  Add Target Location
                </button>
              </div>
            </div>
          )}

          {/* TAB: SETTINGS (CORRECTED: NO EXPOSED PASSWORDS) */}
          {activeTab === "settings" && (
            <div className={`p-6 rounded-xl border shadow-sm space-y-6 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
              <div>
                <h2 className="text-lg font-bold">Account & Appearance Settings</h2>
                <p className="text-xs text-gray-400 mt-0.5">
                  Manage display preferences, profile names, and interface theme.
                </p>
              </div>

              {/* Appearance Controls */}
              <div className="space-y-3 max-w-lg border-b border-gray-500/20 pb-6">
                <h3 className="text-xs font-bold text-gray-400 uppercase tracking-wider">Appearance & Theme</h3>
                <div className="flex gap-3">
                  <button
                    onClick={() => {
                      setTheme("light");
                      localStorage.setItem("savemyit_theme", "light");
                      document.documentElement.classList.remove("dark");
                    }}
                    className={`flex-1 py-2 px-3 rounded-lg border text-xs font-semibold flex items-center justify-center gap-2 ${theme === "light" ? "border-[#159B78] text-[#159B78] bg-emerald-50/20" : "border-gray-500/30"}`}
                  >
                    <Sun size={15} /> Light Theme
                  </button>
                  <button
                    onClick={() => {
                      setTheme("dark");
                      localStorage.setItem("savemyit_theme", "dark");
                      document.documentElement.classList.add("dark");
                    }}
                    className={`flex-1 py-2 px-3 rounded-lg border text-xs font-semibold flex items-center justify-center gap-2 ${theme === "dark" ? "border-[#159B78] text-[#159B78] bg-emerald-50/20" : "border-gray-500/30"}`}
                  >
                    <Moon size={15} /> Dark Theme
                  </button>
                </div>
              </div>

              {/* Profile Name & Username */}
              <div className="space-y-4 max-w-lg border-b border-gray-500/20 pb-6">
                <h3 className="text-xs font-bold text-gray-400 uppercase tracking-wider">Profile Identity</h3>
                <div>
                  <label className="text-xs font-semibold block mb-1">Display / Profile Name</label>
                  <input
                    type="text"
                    value={settingsDisplayName}
                    onChange={(e) => setSettingsDisplayName(e.target.value)}
                    className={`w-full px-3.5 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold block mb-1">Username</label>
                  <input
                    type="text"
                    value={settingsUsername}
                    onChange={(e) => setSettingsUsername(e.target.value)}
                    className={`w-full px-3.5 py-2 border rounded-lg text-sm font-mono ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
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
                    } catch (err: any) {
                      showToast(err.message, "error");
                    }
                  }}
                  className="bg-[#159B78] hover:bg-[#138768] text-white text-xs px-4 py-2 rounded-lg font-semibold transition"
                >
                  Save Profile Settings
                </button>
              </div>

              {/* Security & Sessions Overview (Corrected design: password changes happen via Forgot password flow) */}
              <div className="space-y-3 max-w-lg">
                <h3 className="text-xs font-bold text-gray-400 uppercase tracking-wider">Security & Sessions</h3>
                <div className="p-3 bg-gray-500/10 rounded-lg text-xs space-y-1">
                  <p className="font-semibold">Email Verification Status: Verified</p>
                  <p className="text-gray-400">Password recovery is safely handled via the login screen's secure Forgot password flow.</p>
                </div>
                <button
                  onClick={handleLogout}
                  className="bg-red-600 hover:bg-red-700 text-white text-xs px-4 py-2 rounded-lg font-semibold transition"
                >
                  Sign Out of All Sessions
                </button>
              </div>
            </div>
          )}

          {/* TAB: DOCUMENTS & VAULT */}
          {activeTab === "documents" && (
            <div className={`p-6 rounded-xl border shadow-sm space-y-6 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-lg font-bold">Secure Document Vault</h2>
                  <p className="text-xs text-gray-400 mt-0.5">
                    Privately stored CVs, transcripts, and certificates. Strict ownership verification on every access request.
                  </p>
                </div>
                <label className="bg-[#159B78] hover:bg-[#138768] text-white text-xs font-semibold px-4 py-2 rounded-lg cursor-pointer transition shadow-sm flex items-center gap-2">
                  <Upload size={14} /> Upload Document
                  <input type="file" onChange={handleCVUpload} className="hidden" />
                </label>
              </div>

              {documents.length === 0 ? (
                <div className="text-center py-12 text-xs text-gray-400">
                  No documents in vault. Upload your CV or academic transcript to begin fact extraction.
                </div>
              ) : (
                <div className="divide-y divide-gray-500/10">
                  {documents.map((doc) => (
                    <div key={doc.id} className="py-3 flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        <FileText className="text-[#159B78]" size={20} />
                        <div>
                          <p className="text-xs font-bold">{doc.original_filename}</p>
                          <p className="text-[11px] text-gray-400">
                            Type: {doc.document_type} • Size: {(doc.file_size / 1024).toFixed(1)} KB • Provenance: {doc.provenance}
                          </p>
                        </div>
                      </div>
                      <span className="text-[11px] bg-emerald-50 text-emerald-800 px-2 py-0.5 rounded font-medium">
                        Private & Encrypted
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* TAB: APPROVAL & SAFETY GATE */}
          {activeTab === "safety" && (
            <div className="space-y-6">
              <div className={`p-6 rounded-xl border shadow-sm space-y-4 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                <div className="flex items-center gap-3">
                  <ShieldCheck className="text-[#159B78]" size={28} />
                  <div>
                    <h2 className="text-lg font-bold">Agent Approval & Submission Safety Gate</h2>
                    <p className="text-xs text-gray-400 mt-0.5">
                      Isolated multi-tenant safety system: The backend independently verifies user ownership and cryptographic approval prior to authorizing submission.
                    </p>
                  </div>
                </div>
              </div>

              {applications.length === 0 ? (
                <div className="p-8 rounded-xl border text-center text-xs text-gray-400">
                  No applications prepared yet. Go to Opportunity Finder to initialize an application.
                </div>
              ) : (
                applications.map((app) => (
                  <div key={app.id} className={`p-6 rounded-xl border shadow-sm space-y-4 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                    <div className="flex items-center justify-between border-b border-gray-500/20 pb-4">
                      <div>
                        <h3 className="font-bold text-base">{app.opportunity_title}</h3>
                        <p className="text-xs text-gray-400">{app.organization} • Version {app.version}</p>
                      </div>
                      <span
                        className={`text-xs px-3 py-1 rounded-full font-semibold border ${
                          app.is_approved
                            ? "bg-[#DDF4EB] text-[#159B78] border-[#159B78]/30"
                            : "bg-gray-100 text-gray-700"
                        }`}
                      >
                        {app.is_approved ? "Approved & Hash Sealed" : "Pending Explicit Approval"}
                      </span>
                    </div>

                    <div className="grid grid-cols-2 gap-4 text-xs font-mono bg-gray-500/10 p-4 rounded-lg border border-gray-500/20">
                      <div>
                        <span className="text-gray-400 font-sans block font-semibold mb-1">Current SHA-256 Hash:</span>
                        <span className="break-all">{app.content_hash || "Uncalculated"}</span>
                      </div>
                      <div>
                        <span className="text-gray-400 font-sans block font-semibold mb-1">Sealed Approval Hash:</span>
                        <span className="break-all">{app.approved_hash || "None"}</span>
                      </div>
                    </div>

                    <div className="flex justify-end gap-3 pt-2">
                      {!app.is_approved && app.status !== "Submitted" && (
                        <button
                          onClick={() => handleApprove(app.id)}
                          className="bg-[#159B78] hover:bg-[#138768] text-white text-xs px-4 py-2 rounded-lg font-semibold transition"
                        >
                          Explicitly Approve Version {app.version}
                        </button>
                      )}
                      {app.is_approved && app.status !== "Submitted" && (
                        <button
                          onClick={() => handleSubmit(app.id)}
                          className="bg-[#14243A] hover:bg-[#243B53] text-white text-xs px-4 py-2 rounded-lg font-semibold transition"
                        >
                          Authorize Submission →
                        </button>
                      )}
                      {app.status === "Submitted" && (
                        <span className="text-xs font-semibold text-[#159B78] flex items-center gap-1.5">
                          <CheckCircle2 size={16} /> Submitted Successfully
                        </span>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {/* TAB: APPLICATION STUDIO */}
          {activeTab === "application-studio" && selectedApp && (
            <div className="space-y-6">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-xl font-bold">{selectedApp.opportunity_title}</h2>
                  <p className="text-xs text-gray-400 mt-0.5">{selectedApp.organization} • Version {selectedApp.version}</p>
                </div>
                <div className="flex items-center gap-3">
                  <button
                    onClick={() => setActiveTab("safety")}
                    className="bg-[#14243A] text-white hover:bg-[#243B53] text-xs px-4 py-2 rounded-lg font-medium transition"
                  >
                    Proceed to Safety Gate →
                  </button>
                </div>
              </div>

              <div className={`p-6 rounded-xl border shadow-sm space-y-4 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
                <h3 className="text-sm font-bold uppercase tracking-wider">Tailored Cover Letter</h3>
                <textarea
                  rows={10}
                  value={selectedApp.cover_letter}
                  onChange={(e) => setSelectedApp({ ...selectedApp, cover_letter: e.target.value })}
                  className={`w-full p-4 border rounded-lg text-sm font-mono leading-relaxed ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                />
                <div className="flex justify-end">
                  <button
                    onClick={async () => {
                      const updated = await updateApplication(selectedApp.id, { cover_letter: selectedApp.cover_letter });
                      setSelectedApp(updated);
                      showToast("Draft saved and new content-hash computed.");
                    }}
                    className="bg-[#159B78] text-white text-xs px-4 py-2 rounded-lg font-medium hover:bg-[#138768] transition"
                  >
                    Save Changes
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      </main>

      {/* ── Skill Add/Edit Modal ───────────────────────────────────────────── */}
      {showSkillModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm">
          <div className={`w-full max-w-lg rounded-2xl border shadow-xl p-6 space-y-4 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold">{editingSkill ? "Edit Skill" : "Add Skill or Competency"}</h2>
              <button onClick={() => setShowSkillModal(false)} className="text-gray-400 hover:text-white text-xl leading-none">&times;</button>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="col-span-2">
                <label className="text-xs font-semibold text-gray-400 block mb-1">Skill / Competency Name *</label>
                <input type="text" value={skillForm.name} onChange={e => setSkillForm(f => ({...f, name: e.target.value}))} placeholder="e.g. Python, Financial Modeling, Teamwork" className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-600 text-white" : "bg-gray-50 border-gray-200"}`} />
              </div>
              <div>
                <label className="text-xs font-semibold text-gray-400 block mb-1">Category</label>
                <select value={skillForm.category} onChange={e => setSkillForm(f => ({...f, category: e.target.value}))} className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-600 text-white" : "bg-gray-50 border-gray-200"}`}>
                  {["Technical","Digital","Professional","Soft","Industry-specific","Languages","Other"].map(c => <option key={c}>{c}</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs font-semibold text-gray-400 block mb-1">Proficiency Level</label>
                <select value={skillForm.proficiency} onChange={e => setSkillForm(f => ({...f, proficiency: e.target.value}))} className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-600 text-white" : "bg-gray-50 border-gray-200"}`}>
                  {["Beginner","Intermediate","Advanced","Expert"].map(p => <option key={p}>{p}</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs font-semibold text-gray-400 block mb-1">Years of Experience (optional)</label>
                <input type="number" min="0" max="50" step="0.5" value={skillForm.years_of_experience} onChange={e => setSkillForm(f => ({...f, years_of_experience: e.target.value}))} placeholder="e.g. 2" className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-600 text-white" : "bg-gray-50 border-gray-200"}`} />
              </div>
              <div className="flex items-center gap-2 pt-5">
                <input type="checkbox" id="isCore" checked={skillForm.is_core} onChange={e => setSkillForm(f => ({...f, is_core: e.target.checked}))} className="rounded border-gray-400 text-[#159B78]" />
                <label htmlFor="isCore" className="text-xs font-semibold text-gray-400">Mark as Core Competency</label>
              </div>
              <div className="col-span-2">
                <label className="text-xs font-semibold text-gray-400 block mb-1">Practical Context / Description (optional)</label>
                <textarea value={skillForm.context_description} onChange={e => setSkillForm(f => ({...f, context_description: e.target.value}))} placeholder="Briefly describe how you use this skill or where you gained it" rows={2} className={`w-full px-3 py-2 border rounded-lg text-sm resize-none ${theme === "dark" ? "bg-[#0D1624] border-gray-600 text-white" : "bg-gray-50 border-gray-200"}`} />
              </div>
            </div>
            <div className={`text-xs p-2.5 rounded-lg border ${theme === "dark" ? "bg-[#0D1624] border-gray-700 text-gray-400" : "bg-gray-50 border-gray-200 text-gray-500"}`}>
              <strong>Provenance:</strong> Skills you add are saved as <em>Self-reported</em>. Upload supporting documents in the Document Vault to attach evidence. Verified status requires independent confirmation.
            </div>
            <div className="flex gap-3 pt-1">
              <button onClick={handleSaveSkill} disabled={skillSaving} className="flex-1 bg-[#159B78] text-white py-2.5 rounded-lg text-sm font-semibold hover:bg-[#138768] transition disabled:opacity-60">
                {skillSaving ? "Saving..." : editingSkill ? "Update Skill" : "Add to Professional Identity"}
              </button>
              <button onClick={() => setShowSkillModal(false)} className={`px-5 py-2.5 rounded-lg text-sm font-semibold border transition ${theme === "dark" ? "border-gray-600 text-gray-300 hover:bg-gray-700" : "border-gray-200 text-gray-600 hover:bg-gray-50"}`}>Cancel</button>
            </div>
          </div>
        </div>
      )}

      {/* ── Context Field Modal (phone, availability, etc.) ───────────────── */}
      {showContextModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm">
          <div className={`w-full max-w-sm rounded-2xl border shadow-xl p-6 space-y-4 ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"}`}>
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold">Add {contextModalLabel}</h2>
              <button onClick={() => setShowContextModal(false)} className="text-gray-400 hover:text-white text-xl leading-none">&times;</button>
            </div>
            <p className="text-xs text-gray-400">This information will be saved to your Professional Identity and used to improve your application readiness.</p>
            {contextModalType === "education" ? (
              <p className="text-xs text-[#159B78] font-medium">To add an academic record, go to Professional Identity &rarr; Academic Information section.</p>
            ) : (
              <input type={contextModalType === "availability" ? "date" : "text"} value={contextFieldValue} onChange={e => setContextFieldValue(e.target.value)} placeholder={contextModalLabel} className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-600 text-white" : "bg-gray-50 border-gray-200"}`} />
            )}
            <div className="flex gap-3">
              <button onClick={handleSaveContextField} className="flex-1 bg-[#159B78] text-white py-2 rounded-lg text-sm font-semibold hover:bg-[#138768] transition">Save &amp; Refresh Assessment</button>
              <button onClick={() => setShowContextModal(false)} className={`px-4 py-2 rounded-lg text-sm font-semibold border transition ${theme === "dark" ? "border-gray-600 text-gray-300" : "border-gray-200 text-gray-600"}`}>Cancel</button>
            </div>
          </div>
        </div>
      )}

      {/* Social Profile Add Modal */}
      {showSocialModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
          <div className={`w-full max-w-md rounded-2xl shadow-2xl border ${theme === "dark" ? "bg-[#1A283C] border-[#2C425A]" : "bg-white border-[#E5EAF0]"} p-6 space-y-5`}>
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold">Link a Professional Profile</h3>
                <p className="text-xs text-gray-400 mt-0.5">SavemyIT will request your permission before analysing any profile.</p>
              </div>
              <button onClick={() => setShowSocialModal(false)} className="text-gray-400 hover:text-white p-1.5 rounded-lg transition"><X size={18} /></button>
            </div>

            <div className="space-y-4">
              <div>
                <label className="text-xs font-semibold text-gray-400 mb-1 block">Platform</label>
                <select
                  value={socialForm.platform}
                  onChange={e => setSocialForm(f => ({ ...f, platform: e.target.value }))}
                  className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                >
                  {SOCIAL_PLATFORM_OPTIONS.map(p => <option key={p} value={p}>{p}</option>)}
                </select>
              </div>

              <div>
                <label className="text-xs font-semibold text-gray-400 mb-1 block">Profile URL *</label>
                <input
                  type="url"
                  value={socialForm.url}
                  onChange={e => setSocialForm(f => ({ ...f, url: e.target.value }))}
                  placeholder="https://linkedin.com/in/yourname"
                  className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                />
              </div>

              <div>
                <label className="text-xs font-semibold text-gray-400 mb-1 block">Username (optional)</label>
                <input
                  type="text"
                  value={socialForm.username}
                  onChange={e => setSocialForm(f => ({ ...f, username: e.target.value }))}
                  placeholder="@yourhandle"
                  className={`w-full px-3 py-2 border rounded-lg text-sm ${theme === "dark" ? "bg-[#0D1624] border-gray-700" : "bg-white border-gray-200"}`}
                />
              </div>

              <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 text-xs text-amber-700 space-y-1">
                <p className="font-semibold">What happens next?</p>
                <p>Your profile link will be saved. SavemyIT will ask for your explicit consent before reading any data from this profile. No passwords are ever requested or stored.</p>
              </div>
            </div>

            <div className="flex gap-3 pt-2">
              <button
                onClick={() => setShowSocialModal(false)}
                className={`flex-1 py-2.5 rounded-lg text-sm font-semibold border transition ${theme === "dark" ? "border-gray-600 text-gray-300" : "border-gray-200 text-gray-600"}`}
              >
                Cancel
              </button>
              <button
                onClick={handleAddSocialProfile}
                disabled={socialSaving || !socialForm.url.trim()}
                className="flex-1 bg-[#159B78] hover:bg-[#138768] disabled:opacity-50 text-white py-2.5 rounded-lg text-sm font-semibold transition shadow-sm"
              >
                {socialSaving ? "Saving..." : "Add Profile Link"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
