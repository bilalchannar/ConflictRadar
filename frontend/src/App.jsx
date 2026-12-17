import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import {
  createAnalysis,
  getAnalysis,
  getAnalyses,
  getBranches,
  getHealth,
  getModelPerformance,
  getRepositories,
} from "./services/api.js";
import { formatScore, formatTimestamp } from "./utils/risk.js";
import { AnalysisDetails } from "./components/AnalysisDetails.jsx";
import { AnalysisForm } from "./components/AnalysisForm.jsx";
import { AnchoredMenu } from "./components/AnchoredMenu.jsx";
import { BranchPanel } from "./components/BranchPanel.jsx";
import { HistoryList } from "./components/HistoryList.jsx";
import { Icon } from "./components/Icon.jsx";
import { MetricCard } from "./components/MetricCard.jsx";
import { RiskPairList } from "./components/RiskPairList.jsx";
import { RiskTag, ThresholdScoreBar } from "./components/RiskTag.jsx";
import { ModelPerformance } from "./components/ModelPerformance.jsx";
import { RepositoryOverview } from "./components/RepositoryOverview.jsx";
import { Sidebar } from "./components/Sidebar.jsx";
import { EmptyState, StatusMessage } from "./components/StatusMessage.jsx";

const initialListState = { loading: true, error: "", items: [] };
const initialAnalysisState = { loading: false, error: "", data: null };
const initialModelPerformanceState = { loading: true, error: "", data: null };
const themes = [
  { id: "midnight", label: "Midnight Cyan", detail: "Deep navy · vivid cyan" },
  { id: "aurora", label: "Aurora", detail: "Indigo · violet glow" },
  { id: "graphite", label: "Graphite", detail: "Charcoal · silver" },
  { id: "light", label: "Light", detail: "Soft white · teal" },
];
const pages = {
  dashboard: {
    path: "/",
    label: "Dashboard",
    heading: <>See the risk <span>before the merge.</span></>,
    description: "Choose a repository, compare compatible branches, and run the frozen model.",
  },
  history: {
    path: "/history",
    label: "Results & history",
    heading: "Saved analysis results",
    description: "Review past branch-pair analyses and open their complete prediction details.",
  },
  performance: {
    path: "/model-performance",
    label: "Model & performance",
    heading: "Model and performance",
    description: "Inspect the frozen model, extracted features, thresholds, and held-out evaluation.",
  },
};

function getPageFromPath(pathname) {
  return Object.entries(pages).find(([, page]) => page.path === pathname)?.[0] || "dashboard";
}

function getSavedTheme() {
  try {
    const saved = window.localStorage.getItem("conflictradar-theme");
    return themes.some((theme) => theme.id === saved) ? saved : "midnight";
  } catch {
    return "midnight";
  }
}

function getErrorMessage(error) {
  return error instanceof Error ? error.message : "An unexpected error occurred.";
}

function validateAnalysisRecord(analysis) {
  const valid =
    analysis &&
    typeof analysis.analysis_id === "string" &&
    typeof analysis.repository_id === "string" &&
    typeof analysis.branch_a?.name === "string" &&
    /^[0-9a-f]{40}$/i.test(analysis.branch_a?.commit_sha || "") &&
    typeof analysis.branch_b?.name === "string" &&
    /^[0-9a-f]{40}$/i.test(analysis.branch_b?.commit_sha || "") &&
    Number.isFinite(analysis.risk_score) &&
    Number.isFinite(analysis.threshold) &&
    typeof analysis.above_threshold === "boolean" &&
    typeof analysis.model_status === "string" &&
    typeof analysis.operating_point === "string" &&
    typeof analysis.analysis_timestamp === "string" &&
    Array.isArray(analysis.shared_files) &&
    analysis.features &&
    typeof analysis.features === "object" &&
    !Array.isArray(analysis.features);

  if (!valid) {
    throw new Error(
      "The backend returned an analysis without the required prediction fields.",
    );
  }
  return analysis;
}

function getAnalysisResults(payload) {
  if (!Array.isArray(payload?.results)) {
    throw new Error("The backend analysis response did not contain a results list.");
  }
  return payload.results.map(validateAnalysisRecord);
}

function LatestAnalysis({ analysis, loading, error, onRetry, onInspect, thresholds }) {
  return (
    <section aria-labelledby="latest-title" className="panel latest-analysis-panel">
      <div className="panel-heading">
        <div>
          <h2 id="latest-title">Latest saved analysis</h2>
          <p>Most recent saved result for a configured public repository.</p>
        </div>
        {analysis ? <RiskTag analysis={analysis} /> : null}
      </div>

      {error ? (
        <StatusMessage
          actionLabel="Retry history loading"
          kind="error"
          message={`${error} Check the backend connection, then retry.`}
          onAction={onRetry}
          title="Latest result unavailable"
        />
      ) : loading ? (
        <StatusMessage kind="loading" message="Loading the latest saved analysis…" />
      ) : analysis ? (
        <div className="latest-analysis">
          <div className="latest-score">
            <span className="detail-meta-label">Uncalibrated model score</span>
            <strong>{formatScore(analysis.risk_score)}</strong>
          </div>
          <ThresholdScoreBar analysis={analysis} thresholds={thresholds} />
          <div className="latest-pair">
            <span>{analysis.branch_a.name}</span>
            <span className="pair-separator">↔</span>
            <span>{analysis.branch_b.name}</span>
          </div>
          <p className="pair-caption">
            {formatTimestamp(analysis.analysis_timestamp)} · {analysis.model_status}
          </p>
          <button
            className="text-button inspect-details-button"
            onClick={() => onInspect(analysis.analysis_id)}
            type="button"
          >
            Inspect details <Icon name="arrow" size={14} />
          </button>
        </div>
      ) : (
        <EmptyState
          message="Once an analysis has been saved, its real result will appear here."
          title="No analysis yet"
        />
      )}
    </section>
  );
}

function WorkspaceFooter({ onNavigate, backendStatus, backendDown }) {
  return (
    <footer className="workspace-footer">
      <div className="workspace-footer-main">
        <div className="workspace-footer-brand">
          <span className="workspace-footer-mark"><Icon name="radar" size={18} /></span>
          <div>
            <strong>ConflictRadar</strong>
            <span>Local merge-risk workspace</span>
          </div>
        </div>
        <p>Review saved branch analyses alongside their model scores and extracted signals.</p>
        <nav aria-label="Footer navigation" className="workspace-footer-links">
          <button onClick={() => onNavigate("dashboard")} type="button">Dashboard</button>
          <button onClick={() => onNavigate("history")} type="button">Results &amp; history</button>
          <button onClick={() => onNavigate("performance")} type="button">Model &amp; performance</button>
        </nav>
      </div>
      <div className="workspace-footer-bottom">
        <span className="workspace-footer-status"><span className={`footer-status-dot${backendDown ? " is-down" : ""}`} />{backendStatus}</span>
        <span>Scores are uncalibrated research signals, not probabilities.</span>
      </div>
    </footer>
  );
}

function App() {
  const [health, setHealth] = useState({ loading: true, error: "", data: null });
  const [repositoryState, setRepositoryState] = useState(initialListState);
  const [repositoryId, setRepositoryId] = useState("");
  const [branchesState, setBranchesState] = useState(initialListState);
  const [compatibleBranchPairs, setCompatibleBranchPairs] = useState([]);
  const [modelPerformanceState, setModelPerformanceState] = useState(initialModelPerformanceState);
  const [analysesState, setAnalysesState] = useState(initialListState);
  const [branchA, setBranchA] = useState("");
  const [branchB, setBranchB] = useState("");
  const [thresholdInput, setThresholdInput] = useState("");
  const [thresholdIsCustom, setThresholdIsCustom] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [detailState, setDetailState] = useState(initialAnalysisState);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const [selectedAnalysisId, setSelectedAnalysisId] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [activeSection, setActiveSection] = useState(() => getPageFromPath(window.location.pathname));
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [showBackToTop, setShowBackToTop] = useState(false);
  const [theme, setTheme] = useState(getSavedTheme);
  const [themeMenuOpen, setThemeMenuOpen] = useState(false);
  const [repositoryMenuOpen, setRepositoryMenuOpen] = useState(false);
  const themeMenuRef = useRef(null);
  const themeCloseTimerRef = useRef(null);
  const repositoryMenuAnchorRef = useRef(null);
  const closeRepositoryMenu = useCallback(() => setRepositoryMenuOpen(false), []);

  useLayoutEffect(() => {
    const previousScrollRestoration = window.history.scrollRestoration;
    window.history.scrollRestoration = "manual";
    window.history.replaceState(window.history.state, "", `${window.location.pathname}${window.location.search}`);
    window.scrollTo(0, 0);
    const frame = window.requestAnimationFrame(() => {
      window.scrollTo(0, 0);
      window.history.scrollRestoration = previousScrollRestoration;
    });
    return () => {
      window.cancelAnimationFrame(frame);
      window.history.scrollRestoration = previousScrollRestoration;
    };
  }, []);

  useEffect(() => {
    const handlePopState = () => {
      setActiveSection(getPageFromPath(window.location.pathname));
      window.scrollTo(0, 0);
    };
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  useEffect(() => {
    const content = document.querySelector(".content");
    if (!content) return undefined;
    const seen = new WeakSet();
    const directions = ["bottom", "left", "right", "top"];
    let order = 0;
    const observer = "IntersectionObserver" in window
      ? new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        });
      }, { threshold: 0.08, rootMargin: "0px 0px -36px 0px" })
      : null;
    const observeTargets = () => {
      // Reveal whole dashboard sections. Nested result rows must remain visible
      // even when they are inserted below the viewport or selected for details.
      content.querySelectorAll(
        ":scope > *, .panel, .stat-card, .repository-card, .comparison-row, .pair-card, .history-row, .model-summary-card, .confusion-matrix-card, .feature-group-grid > *, .feature-item, .performance-table tbody > tr, .evaluation-note, .evaluation-caveat",
      ).forEach((target) => {
        if (seen.has(target)) return;
        seen.add(target);
        target.classList.add("reveal-item");
        target.style.setProperty("--reveal-delay", `${Math.min(order * 45, 180)}ms`);
        target.dataset.revealDirection = directions[order % directions.length];
        order += 1;
        if (observer) observer.observe(target);
        else target.classList.add("is-visible");
      });
    };
    const mutations = new MutationObserver(observeTargets);
    mutations.observe(content, { childList: true, subtree: true });
    observeTargets();
    return () => {
      observer?.disconnect();
      mutations.disconnect();
    };
  }, []);

  useEffect(() => {
    const updateScrollPosition = () => setShowBackToTop(window.scrollY > 420);
    updateScrollPosition();
    window.addEventListener("scroll", updateScrollPosition, { passive: true });
    return () => window.removeEventListener("scroll", updateScrollPosition);
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      window.localStorage.setItem("conflictradar-theme", theme);
    } catch {
      // The selected theme still applies if browser storage is unavailable.
    }
  }, [theme]);

  useEffect(() => {
    if (!themeMenuOpen) return undefined;
    function closeOnOutside(event) {
      if (!themeMenuRef.current?.contains(event.target)) setThemeMenuOpen(false);
    }
    function closeOnEscape(event) {
      if (event.key === "Escape") {
        setThemeMenuOpen(false);
        themeMenuRef.current?.querySelector(".theme-trigger")?.focus();
      }
    }
    document.addEventListener("pointerdown", closeOnOutside);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutside);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [themeMenuOpen]);

  const repositories = repositoryState.items;
  const branches = branchesState.items;
  const configuredRepositoryIds = useMemo(
    () => new Set(repositories.map((repository) => repository.repository_id)),
    [repositories],
  );
  const analyses = useMemo(
    () =>
      repositoryState.loading
        ? []
        : analysesState.items.filter((analysis) =>
          configuredRepositoryIds.has(analysis.repository_id),
        ),
    [analysesState.items, configuredRepositoryIds, repositoryState.loading],
  );
  const selectedRepository = useMemo(
    () => repositories.find((item) => item.repository_id === repositoryId) || null,
    [repositories, repositoryId],
  );
  const modelThresholds = modelPerformanceState.data?.model?.thresholds || {};
  const highRiskCount = analyses.filter((item) => item.above_threshold === true).length;
  const backendStatus = health.loading
    ? "Checking backend"
    : health.error
      ? "Backend unavailable"
      : "Backend reachable";
  const thresholdValue = thresholdInput.trim() === "" ? Number.NaN : Number(thresholdInput);
  const thresholdError = !thresholdInput.trim()
    ? "Enter a threshold between 0 and 1."
    : !Number.isFinite(thresholdValue) || thresholdValue < 0 || thresholdValue > 1
      ? "Threshold must be a valid number from 0 to 1."
      : "";

  const loadHealth = useCallback(async () => {
    setHealth({ loading: true, error: "", data: null });
    try {
      const data = await getHealth();
      setHealth({ loading: false, error: "", data });
    } catch (error) {
      setHealth({ loading: false, error: getErrorMessage(error), data: null });
    }
  }, []);

  const loadModelPerformance = useCallback(async () => {
    setModelPerformanceState((current) => ({ ...current, loading: true, error: "" }));
    try {
      const data = await getModelPerformance();
      setModelPerformanceState({ loading: false, error: "", data });
    } catch (error) {
      setModelPerformanceState({ loading: false, error: getErrorMessage(error), data: null });
    }
  }, []);

  const loadRepositories = useCallback(async () => {
    setRepositoryState((current) => ({ ...current, loading: true, error: "" }));
    try {
      const payload = await getRepositories();
      if (
        !Array.isArray(payload?.repositories) ||
        payload.repositories.some(
          (item) =>
            typeof item?.repository_id !== "string" ||
            typeof item?.name !== "string" ||
            typeof item?.full_name !== "string" ||
            typeof item?.description !== "string" ||
            typeof item?.github_url !== "string" ||
            !Number.isInteger(item?.branch_count) ||
            item.branch_count < 1 ||
            typeof item?.base_branch !== "string" ||
            !Number.isFinite(item?.default_threshold) ||
            item.default_threshold < 0 ||
            item.default_threshold > 1,
        )
      ) {
        throw new Error("The backend repository response has an invalid shape.");
      }
      const items = payload.repositories;
      setRepositoryState({ loading: false, error: "", items });
      setRepositoryId((current) =>
        items.some((item) => item.repository_id === current)
          ? current
          : items[0]?.repository_id || "",
      );
    } catch (error) {
      setRepositoryState((current) => ({
        ...current,
        loading: false,
        error: getErrorMessage(error),
      }));
    }
  }, []);

  const loadBranches = useCallback(async (id = repositoryId) => {
    if (!id) {
      setBranchesState({ loading: false, error: "", items: [] });
      setCompatibleBranchPairs([]);
      return;
    }
    setBranchesState((current) => ({ ...current, loading: true, error: "" }));
    try {
      const payload = await getBranches(id);
      const branchNames = new Set(
        Array.isArray(payload?.branches)
          ? payload.branches.map((branch) => branch?.name)
          : [],
      );
      if (
        !Array.isArray(payload?.branches) ||
        payload.branches.some(
          (branch) =>
            typeof branch?.name !== "string" ||
            !/^[0-9a-f]{40}$/i.test(branch.commit_sha),
        ) ||
        !Array.isArray(payload?.compatible_branch_pairs) ||
        payload.compatible_branch_pairs.some(
          (pair) =>
            !Array.isArray(pair) ||
            pair.length !== 2 ||
            typeof pair[0] !== "string" ||
            typeof pair[1] !== "string" ||
            pair[0] === pair[1] ||
            !branchNames.has(pair[0]) ||
            !branchNames.has(pair[1]),
        )
      ) {
        throw new Error(
          "The backend branch response did not contain valid references and compatible pairs.",
        );
      }
      setCompatibleBranchPairs(payload.compatible_branch_pairs);
      setBranchesState({
        loading: false,
        error: "",
        items: payload.branches,
      });
    } catch (error) {
      setCompatibleBranchPairs([]);
      setBranchesState((current) => ({
        ...current,
        loading: false,
        error: getErrorMessage(error),
      }));
    }
  }, [repositoryId]);

  const loadAnalyses = useCallback(async () => {
    setAnalysesState((current) => ({ ...current, loading: true, error: "" }));
    try {
      const payload = await getAnalyses();
      setAnalysesState({
        loading: false,
        error: "",
        items: getAnalysisResults(payload),
      });
    } catch (error) {
      setAnalysesState((current) => ({
        ...current,
        loading: false,
        error: getErrorMessage(error),
      }));
    }
  }, []);

  useEffect(() => {
    loadHealth();
    loadRepositories();
    loadAnalyses();
    loadModelPerformance();
  }, [loadHealth, loadModelPerformance, loadRepositories, loadAnalyses]);

  useEffect(() => {
    setBranchA("");
    setBranchB("");
    setCompatibleBranchPairs([]);
    setThresholdIsCustom(false);
    setThresholdInput(
      selectedRepository ? String(selectedRepository.default_threshold) : "",
    );
    setSubmitError("");
    setSelectedAnalysisId("");
    setDetailState(initialAnalysisState);
    loadBranches(repositoryId);
  }, [repositoryId, loadBranches]);

  const refreshAll = useCallback(async () => {
    setRefreshing(true);
    await Promise.all([
      loadHealth(),
      loadRepositories(),
      loadAnalyses(),
      loadModelPerformance(),
      repositoryId ? loadBranches(repositoryId) : Promise.resolve(),
    ]);
    setRefreshing(false);
  }, [loadAnalyses, loadBranches, loadHealth, loadModelPerformance, loadRepositories, repositoryId]);

  const changeBranchA = useCallback((value) => {
    setBranchA(value);
    setBranchB("");
    setSubmitError("");
  }, []);
  const changeBranchB = useCallback((value) => {
    setBranchB(value);
    setSubmitError("");
  }, []);
  const changeThreshold = useCallback((value) => {
    setThresholdInput(value);
    setThresholdIsCustom(true);
    setSubmitError("");
  }, []);
  const resetThreshold = useCallback(() => {
    if (!selectedRepository) return;
    setThresholdInput(String(selectedRepository.default_threshold));
    setThresholdIsCustom(false);
    setSubmitError("");
  }, [selectedRepository]);
  const selectRepositoryForAnalysis = useCallback((id) => {
    setRepositoryId(id);
    navigateTo("dashboard");
    window.requestAnimationFrame(() => document.getElementById("analysis")?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    }));
  }, []);
  const retryBranches = useCallback(() => loadBranches(repositoryId), [loadBranches, repositoryId]);
  const retryRepository = useCallback(() => {
    loadRepositories();
    loadBranches(repositoryId);
  }, [loadBranches, loadRepositories, repositoryId]);

  const inspectAnalysis = useCallback(async (analysisId) => {
    setDetailsOpen(true);
    setSelectedAnalysisId(analysisId);
    setDetailState({ loading: true, error: "", data: null });
    try {
      const data = await getAnalysis(analysisId);
      setDetailState({
        loading: false,
        error: "",
        data: validateAnalysisRecord(data),
      });
    } catch (error) {
      setDetailState({
        loading: false,
        error: getErrorMessage(error),
        data: null,
      });
    }
  }, []);

  const handleAnalysis = useCallback(async () => {
    if (
      submitting ||
      !repositoryId ||
      !branchA ||
      !branchB ||
      branchA === branchB ||
      thresholdError
    ) {
      return;
    }

    setSubmitting(true);
    setSubmitError("");
    try {
      const data = await createAnalysis({
        repositoryId,
        branchA,
        branchB,
        ...(thresholdIsCustom ? { threshold: thresholdValue } : {}),
      });
      const analysis = validateAnalysisRecord(data);
      setSelectedAnalysisId(analysis.analysis_id);
      setDetailState({ loading: false, error: "", data: analysis });
      setDetailsOpen(true);
      await loadAnalyses();
    } catch (error) {
      const message = getErrorMessage(error);
      setSubmitError(error?.status === 422
        ? message
        : `${message} Confirm that the backend and database are running, then retry.`);
    } finally {
      setSubmitting(false);
    }
  }, [
    branchA,
    branchB,
    loadAnalyses,
    repositoryId,
    submitting,
    thresholdError,
    thresholdIsCustom,
    thresholdValue,
  ]);

  const retrySelectedAnalysis = useCallback(() => {
    if (selectedAnalysisId) inspectAnalysis(selectedAnalysisId);
  }, [inspectAnalysis, selectedAnalysisId]);

  function navigateTo(pageId) {
    const page = pages[pageId] ? pageId : "dashboard";
    const targetPath = pages[page].path;
    if (window.location.pathname !== targetPath) {
      window.history.pushState({ page }, "", targetPath);
    }
    setActiveSection(page);
    setRepositoryMenuOpen(false);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function openThemeMenu() {
    window.clearTimeout(themeCloseTimerRef.current);
    setThemeMenuOpen(true);
  }

  function scheduleThemeMenuClose() {
    window.clearTimeout(themeCloseTimerRef.current);
    themeCloseTimerRef.current = window.setTimeout(() => setThemeMenuOpen(false), 160);
  }

  return (
    <div className={`app-shell${sidebarCollapsed ? " sidebar-collapsed" : ""}`} data-theme={theme}>
      <Sidebar activeSection={activeSection} collapsed={sidebarCollapsed} onNavigate={navigateTo} onToggle={() => setSidebarCollapsed((value) => !value)} />

      <main className="main-shell">
        <header className="topbar">
          <div className="breadcrumb">
            <span className="breadcrumb-brand">ConflictRadar</span>
            <span aria-hidden="true">/</span>
            <strong>{pages[activeSection]?.label || pages.dashboard.label}</strong>
          </div>
          <div className="topbar-actions">
            <div className="theme-menu-wrap" onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) scheduleThemeMenuClose(); }} onMouseEnter={openThemeMenu} onMouseLeave={scheduleThemeMenuClose} ref={themeMenuRef}>
              <button
                aria-expanded={themeMenuOpen}
                aria-haspopup="menu"
                aria-label={`Color theme: ${themes.find((item) => item.id === theme)?.label || "Midnight Cyan"}`}
                className="theme-trigger"
                onClick={openThemeMenu}
                type="button"
              >
                <span className="theme-trigger-icon"><Icon name="spark" size={15} /></span>
                <span className="theme-trigger-label">{themes.find((item) => item.id === theme)?.label}</span>
                <Icon className={`theme-chevron ${themeMenuOpen ? "is-open" : ""}`} name="chevron" size={13} />
              </button>
              {themeMenuOpen ? (
                <div aria-label="Choose a color theme" className="theme-menu" role="menu">
                  {themes.map((item) => (
                    <button
                      aria-checked={theme === item.id}
                      className={`theme-option ${theme === item.id ? "is-selected" : ""}`}
                      key={item.id}
                      onClick={() => {
                        setTheme(item.id);
                        setThemeMenuOpen(false);
                        themeMenuRef.current?.querySelector(".theme-trigger")?.focus();
                      }}
                      role="menuitemradio"
                      type="button"
                    >
                      <span aria-hidden="true" className={`theme-swatch ${item.id}`} />
                      <span className="theme-option-copy">
                        <strong>{item.label}</strong>
                        <small>{item.detail}</small>
                      </span>
                      {theme === item.id ? <Icon className="theme-option-check" name="check" size={16} /> : null}
                    </button>
                  ))}
                </div>
              ) : null}
            </div>
            <button
              className="refresh-button"
              disabled={refreshing}
              onClick={refreshAll}
              type="button"
            >
              {refreshing ? <span className="spinner" /> : <Icon name="refresh" size={15} />}
              Refresh data
            </button>
          </div>
        </header>

        <div className="content">
          {activeSection === "dashboard" ? (
            <>
              <section aria-labelledby="overview-title" className="page-heading hero-panel" id="overview">
                <div className="hero-copy">
                  <p className="eyebrow">Project workspace</p>
                  <h1 id="overview-title">{pages.dashboard.heading}</h1>
                  <p className="page-description">{pages.dashboard.description}</p>
                  <div aria-live="polite" className="hero-footnote" role="status">
                    <span className="hero-status"><span aria-hidden="true" className="pulse-dot" />Local model workspace</span>
                    <span aria-hidden="true" className="hero-separator">·</span>
                    <span className="hero-status"><span aria-hidden="true" className={`pulse-dot${health.error ? " is-down" : ""}`} title={health.error || "API connected"} />Live API data</span>
                    <span aria-hidden="true" className="hero-separator">·</span>
                    <span className="hero-status"><span aria-hidden="true" className={`pulse-dot${health.error ? " is-down" : ""}`} title={health.error || "API connected"} />{backendStatus}</span>
                  </div>
                </div>
                <div className="hero-repo-wrap">
                  <span className="field-label">Active repository</span>
                  <div className="repository-control">
                    <button aria-controls="repository-options" aria-expanded={repositoryMenuOpen} aria-haspopup="listbox" className="repository-trigger" disabled={repositoryState.loading || repositories.length === 0} onClick={() => setRepositoryMenuOpen((current) => !current)} ref={repositoryMenuAnchorRef} type="button">
                      <span className="repo-picker-icon"><Icon name="repository" size={17} /></span>
                      <span className="repository-trigger-copy">
                        <strong>{selectedRepository?.full_name || (repositoryState.loading ? "Loading repository…" : "No repository available")}</strong>
                        {selectedRepository ? <small>{selectedRepository.description}</small> : null}
                      </span>
                      <Icon className={`theme-chevron ${repositoryMenuOpen ? "is-open" : ""}`} name="chevron" size={14} />
                    </button>
                    {selectedRepository ? (
                      <a aria-label={`Open ${selectedRepository.full_name} on GitHub`} className="repository-open-link" href={selectedRepository.github_url} rel="noreferrer" target="_blank">
                        <Icon name="externalLink" size={16} />
                      </a>
                    ) : null}
                    <AnchoredMenu anchorRef={repositoryMenuAnchorRef} className="repository-menu theme-menu" id="repository-options" label="Choose active repository" maxHeight={360} onClose={closeRepositoryMenu} open={repositoryMenuOpen}>
                      {repositories.map((repository) => (
                        <button aria-selected={repositoryId === repository.repository_id} className={`repository-option${repositoryId === repository.repository_id ? " is-selected" : ""}`} key={repository.repository_id} onClick={() => { setRepositoryId(repository.repository_id); closeRepositoryMenu(); }} role="option" type="button">
                          <Icon name="github" size={16} />
                          <span><strong>{repository.full_name}</strong><small>{repository.description}</small></span>
                          {repositoryId === repository.repository_id ? <Icon name="check" size={16} /> : null}
                        </button>
                      ))}
                    </AnchoredMenu>
                  </div>
                  <p className="repo-picker-note">Full upstream Git history mirrored locally</p>
                </div>
              </section>

              {repositoryState.error ? <div className="page-alert"><StatusMessage actionLabel="Retry repository loading" kind="error" message={`${repositoryState.error} Start the backend and verify the configured GitHub mirrors.`} onAction={loadRepositories} title="Repository data unavailable" /></div> : null}
              {health.error ? <div className="page-alert"><StatusMessage actionLabel="Retry backend check" kind="warning" message={`${health.error} Start the backend before requesting repository data or running a prediction.`} onAction={loadHealth} title="Backend health check failed" /></div> : null}

              <section aria-label="Dashboard metrics" className="stats-grid">
                <MetricCard icon="repository" label="Configured repositories" note="Loaded from the API" value={repositoryState.loading ? "—" : repositories.length} />
                <MetricCard icon="branches" label="Available branches" note={selectedRepository?.name || "Selected repository"} value={branchesState.loading ? "—" : branches.length} />
                <MetricCard icon="history" label="Saved analyses" note="Configured repository history" value={analysesState.loading ? "—" : analyses.length} />
                <MetricCard icon="alert" label="Above threshold" note="Counted from saved model outputs" tone="red" value={analysesState.loading ? "—" : highRiskCount} />
              </section>

              <RepositoryOverview analyses={analyses} error={repositoryState.error} loading={repositoryState.loading} onInspectAnalysis={inspectAnalysis} onRetry={refreshAll} onSelectRepository={selectRepositoryForAnalysis} repositories={repositories} />

              <div className="overview-grid">
                <BranchPanel branches={branches} error={repositoryState.error || branchesState.error} loading={repositoryState.loading || branchesState.loading} onRetry={retryRepository} repository={selectedRepository} />
                <LatestAnalysis analysis={analyses[0]} error={analysesState.error} loading={analysesState.loading} onInspect={inspectAnalysis} onRetry={loadAnalyses} thresholds={modelThresholds} />
              </div>

              <div className="analysis-grid">
                <AnalysisForm branchA={branchA} branchB={branchB} branches={branches} compatibleBranchPairs={compatibleBranchPairs} branchesError={branchesState.error} branchesLoading={branchesState.loading || repositoryState.loading} error={submitError} threshold={thresholdInput} thresholdError={thresholdError} onThresholdChange={changeThreshold} onResetThreshold={resetThreshold} onBranchAChange={changeBranchA} onBranchBChange={changeBranchB} onRetryBranches={retryBranches} onSubmit={handleAnalysis} submitting={submitting} />
                <section aria-label="Analysis guidance" className="panel guidance-panel">
                  <p className="eyebrow">How to read results</p>
                  <h2>Model scores are ranking signals</h2>
                  <p>The pipeline returns an uncalibrated score and compares it with the model threshold. An above-threshold result is not a guaranteed conflict or a calibrated probability.</p>
                  <div className="guidance-cutoff"><Icon name="info" size={16} /><span>Use the score with its threshold and feature details.</span></div>
                </section>
              </div>
              <WorkspaceFooter backendDown={Boolean(health.error)} backendStatus={backendStatus} onNavigate={navigateTo} />
            </>
          ) : null}

          {activeSection === "history" ? (
            <>
              <section className="page-heading route-heading"><div><p className="eyebrow">Saved results</p><h1>{pages.history.heading}</h1><p className="page-description">{pages.history.description}</p></div><span className="panel-kicker">{analyses.length} saved analyses</span></section>
              <div className="data-grid">
                <RiskPairList analyses={analyses} error={analysesState.error} loading={analysesState.loading} onInspect={inspectAnalysis} onRetry={loadAnalyses} selectedAnalysisId={selectedAnalysisId} thresholds={modelThresholds} />
                <HistoryList analyses={analyses} error={analysesState.error} loading={analysesState.loading} onInspect={inspectAnalysis} onRetry={loadAnalyses} selectedAnalysisId={selectedAnalysisId} />
              </div>
              <WorkspaceFooter backendDown={Boolean(health.error)} backendStatus={backendStatus} onNavigate={navigateTo} />
            </>
          ) : null}

          {activeSection === "performance" ? (
            <>
              <section className="page-heading route-heading"><div><p className="eyebrow">Frozen research model</p><h1>{pages.performance.heading}</h1><p className="page-description">{pages.performance.description}</p></div></section>
              <ModelPerformance onRetry={loadModelPerformance} state={modelPerformanceState} />
              <WorkspaceFooter backendDown={Boolean(health.error)} backendStatus={backendStatus} onNavigate={navigateTo} />
            </>
          ) : null}
        </div>

        {detailsOpen ? (
          <AnalysisDetails
            onClose={() => setDetailsOpen(false)}
            onRetry={retrySelectedAnalysis}
            state={detailState}
            thresholds={modelThresholds}
            featureGroups={modelPerformanceState.data?.model?.feature_groups || []}
          />
        ) : null}

        {showBackToTop ? (
          <button aria-label="Back to top" className="back-to-top" onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })} title="Back to top" type="button">
            <Icon name="arrow-up" size={18} />
          </button>
        ) : null}
      </main>
    </div>
  );
}

export default App;
