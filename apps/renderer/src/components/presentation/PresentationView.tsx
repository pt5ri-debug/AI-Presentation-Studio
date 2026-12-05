import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type {
  Asset,
  ContentPackage,
  ExportRecord,
  PresentationDetail,
  PresentationSummary,
  Project,
  Slide,
  SlidePlan,
  Theme,
  VersionRecord,
} from "@aps/contracts";

import { ApiError, type ApiClient, type PresentationLayoutSummary } from "../../api/client";
import { translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";
import { SlidePreview } from "./SlidePreview";

const LANGUAGES = ["en", "ar", "mixed"] as const;
const SCOPES = ["program", "day", "session", "topic"] as const;

export interface PresentationViewProps {
  client: ApiClient;
  locale: Locale;
  onNotify: (tone: "success" | "error", message: string) => void;
  projectId?: string;
  initialPresentationId?: string;
  onProjectChange?: (projectId: string) => void;
  onOpenContent?: (packageId: string, projectId: string) => void;
}

interface SlideDraft {
  title: string;
  subtitle: string;
  notes: string;
  bullets: string;
  layout: Slide["layout"];
}

function draftFromSlide(slide: Slide): SlideDraft {
  return {
    title: slide.title ?? "",
    subtitle: slide.subtitle ?? "",
    notes: slide.notes ?? "",
    bullets: (slide.body?.bullets ?? []).join("\n"),
    layout: slide.layout,
  };
}

export function PresentationView({
  client,
  locale,
  onNotify,
  projectId,
  initialPresentationId,
  onProjectChange,
  onOpenContent,
}: PresentationViewProps) {
  const t = useCallback(
    (key: string, values?: Record<string, string | number>) => translate(locale, key, values),
    [locale],
  );
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProject, setActiveProject] = useState(projectId ?? "");
  const [packages, setPackages] = useState<ContentPackage[]>([]);
  const [packageId, setPackageId] = useState("");
  const [presentations, setPresentations] = useState<PresentationSummary[]>([]);
  const [presentationId, setPresentationId] = useState("");
  const [detail, setDetail] = useState<PresentationDetail | null>(null);
  const [themes, setThemes] = useState<Theme[]>([]);
  const [layouts, setLayouts] = useState<PresentationLayoutSummary[]>([]);
  const [plan, setPlan] = useState<SlidePlan | null>(null);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [exports, setExports] = useState<ExportRecord[]>([]);
  const [versions, setVersions] = useState<VersionRecord[]>([]);
  const [assetUrls, setAssetUrls] = useState<Record<string, string>>({});
  const savedDraftRef = useRef("");
  const lastSlideRef = useRef("");
  const [selectedSlideId, setSelectedSlideId] = useState("");
  const [draft, setDraft] = useState<SlideDraft | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [createTitle, setCreateTitle] = useState("");
  const [createTheme, setCreateTheme] = useState("corporate");
  const [createLanguage, setCreateLanguage] = useState<(typeof LANGUAGES)[number]>("en");
  const [planScope, setPlanScope] = useState<(typeof SCOPES)[number]>("program");
  const [planScopeId, setPlanScopeId] = useState("");
  const [includeArchived, setIncludeArchived] = useState(false);

  const slides = useMemo(() => detail?.slides ?? [], [detail]);
  const selectedSlide = useMemo(
    () => slides.find((slide) => slide.id === selectedSlideId) ?? null,
    [slides, selectedSlideId],
  );

  const describe = useCallback(
    (err: unknown) =>
      err instanceof ApiError
        ? err.isNetworkError
          ? t("networkError")
          : err.message
        : err instanceof Error
          ? err.message
          : t("presentationActionFailed"),
    [t],
  );

  const run = useCallback(
    async <T,>(action: () => Promise<T>, message?: string): Promise<T | null> => {
      setBusy(true);
      setError(null);
      try {
        const result = await action();
        if (message) onNotify("success", message);
        return result;
      } catch (err) {
        const text = describe(err);
        setError(text);
        onNotify("error", text);
        return null;
      } finally {
        setBusy(false);
      }
    },
    [describe, onNotify],
  );

  const loadDeck = useCallback(
    async (id: string) => {
      const loaded = await run(() => client.getPresentation(id));
      if (!loaded) return;
      setDetail(loaded);
      setPresentationId(loaded.id);
      const [assetList, exportList, versionList] = await Promise.all([
        client.listPresentationAssets(id),
        client.listPresentationExports(id),
        client.listPresentationVersions(id),
      ]);
      setAssets(assetList.items);
      setExports(exportList.items);
      setVersions(versionList.items);
      const first = loaded.slides?.[0];
      setSelectedSlideId(first?.id ?? "");
      setDraft(first ? draftFromSlide(first) : null);
      setPlan(null);
    },
    [client, run],
  );

  useEffect(() => {
    void run(async () => {
      const listing = await client.listProjects({ limit: 200 });
      setProjects(listing.items);
      setActiveProject((current) => current || listing.items[0]?.id || "");
      return listing;
    }).finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [client]);

  useEffect(() => {
    if (projectId) setActiveProject(projectId);
  }, [projectId]);

  useEffect(() => {
    if (!activeProject) return;
    void run(async () => {
      const [packageList, themeList, layoutList] = await Promise.all([
        client.listContentPackages({ projectId: activeProject }),
        client.listPresentationThemes(activeProject),
        client.listPresentationLayouts(),
      ]);
      setPackages(packageList.items);
      setThemes(themeList.items);
      setLayouts(layoutList);
      setPackageId((current) => current || packageList.items[0]?.id || "");
    });
  }, [activeProject, client, run]);

  useEffect(() => {
    if (!assets.length || typeof client.downloadPresentationAsset !== "function") {
      setAssetUrls({});
      return;
    }
    let cancelled = false;
    const urls: Record<string, string> = {};
    void Promise.all(
      assets.map(async (asset) => {
        try {
          const blob = await client.downloadPresentationAsset(asset.id);
          urls[asset.id] = URL.createObjectURL(blob);
        } catch {
          // The preview falls back to a labelled placeholder.
        }
      }),
    ).then(() => {
      if (!cancelled) setAssetUrls({ ...urls });
    });
    return () => {
      cancelled = true;
      Object.values(urls).forEach((url) => URL.revokeObjectURL(url));
    };
  }, [assets, client]);

  useEffect(() => {
    if (!activeProject) return;
    void run(async () => {
      const listing = await client.listPresentations(activeProject, includeArchived);
      setPresentations(listing.items);
      const preferred =
        listing.items.find((item) => item.id === initialPresentationId) ?? listing.items[0];
      if (preferred) {
        await loadDeck(preferred.id);
      } else {
        setDetail(null);
        setPresentationId("");
        setPlan(null);
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeProject, includeArchived, client, initialPresentationId]);

  const selectSlide = (slide: Slide) => {
    setSelectedSlideId(slide.id);
    setDraft(draftFromSlide(slide));
  };

  const refresh = useCallback(async () => {
    if (presentationId) await loadDeck(presentationId);
  }, [loadDeck, presentationId]);

  const createDeck = async () => {
    if (!packageId || !activeProject) return;
    const created = await run(
      () =>
        client.createPresentation({
          project_id: activeProject,
          plan_id: packages.find((item) => item.id === packageId)?.plan_id ?? "",
          package_id: packageId,
          title: createTitle.trim() || null,
          theme_key: createTheme,
          language: createLanguage,
        }),
      t("presentationCreated"),
    );
    if (!created) return;
    setCreateTitle("");
    const listing = await client.listPresentations(activeProject, includeArchived);
    setPresentations(listing.items);
    await loadDeck(created.id);
  };

  const planDeck = async () => {
    if (!detail) return;
    const planned = await run(
      () =>
        client.planPresentation(detail.id, {
          scope: planScope,
          scope_id: planScope === "program" ? null : planScopeId || null,
          language: detail.language,
          include_notes: detail.include_notes,
        }),
      t("presentationPlanned"),
    );
    if (planned) setPlan(planned);
  };

  const generateDeck = async () => {
    if (!detail) return;
    const generated = await run(
      () =>
        client.generatePresentation(detail.id),
      t("presentationGenerated"),
    );
    if (generated) {
      setDetail(generated);
      setPlan(null);
      await refresh();
    }
  };

  const draftPayload = useCallback(
    (slide: Slide, value: SlideDraft) => ({
      title: value.title,
      subtitle: value.subtitle,
      notes: value.notes,
      layout: value.layout,
      body: {
        ...slide.body,
        bullets: value.bullets
          .split("\n")
          .map((line) => line.trim())
          .filter(Boolean),
      },
    }),
    [],
  );

  const draftKey = useMemo(
    () => (selectedSlide && draft ? `${selectedSlide.id}:${JSON.stringify(draft)}` : ""),
    [draft, selectedSlide],
  );

  useEffect(() => {
    if (!selectedSlide || !draft || !draftKey) return;
    if (lastSlideRef.current !== selectedSlide.id) {
      lastSlideRef.current = selectedSlide.id;
      savedDraftRef.current = draftKey;
      return;
    }
    if (draftKey === savedDraftRef.current) return;
    const timer = window.setTimeout(() => {
      void (async () => {
        try {
          const updated = await client.updatePresentationSlide(
            selectedSlide.id,
            draftPayload(selectedSlide, draft),
            { autosave: true, actor: "owner" },
          );
          savedDraftRef.current = draftKey;
          setDetail((current) =>
            current
              ? {
                  ...current,
                  slides: current.slides?.map((slide) =>
                    slide.id === updated.id ? updated : slide,
                  ),
                }
              : current,
          );
        } catch (err) {
          onNotify("error", describe(err));
        }
      })();
    }, 900);
    return () => window.clearTimeout(timer);
  }, [client, describe, draft, draftKey, draftPayload, onNotify, selectedSlide]);

  const saveSlide = async () => {
    if (!selectedSlide || !draft) return;
    const updated = await run(
      () => client.updatePresentationSlide(selectedSlide.id, draftPayload(selectedSlide, draft)),
      t("presentationSlideSaved"),
    );
    if (updated) {
      savedDraftRef.current = `${updated.id}:${JSON.stringify(draftFromSlide(updated))}`;
      setDetail((current) =>
        current
          ? {
              ...current,
              slides: current.slides?.map((slide) => (slide.id === updated.id ? updated : slide)),
            }
          : current,
      );
      setDraft(draftFromSlide(updated));
    }
  };

  const moveSlide = async (offset: number) => {
    if (!detail || !selectedSlide) return;
    const index = slides.findIndex((slide) => slide.id === selectedSlide.id);
    const target = index + offset;
    if (target < 0 || target >= slides.length) return;
    const ids = slides.map((slide) => slide.id);
    const moved = ids.splice(index, 1)[0];
    if (!moved) return;
    ids.splice(target, 0, moved);
    const reordered = await run(() => client.reorderPresentationSlides(detail.id, ids));
    if (reordered) setDetail({ ...detail, slides: reordered });
  };

  const duplicateSlide = async () => {
    if (!selectedSlide) return;
    const copy = await run(
      () => client.duplicatePresentationSlide(selectedSlide.id),
      t("presentationSlideDuplicated"),
    );
    if (!copy) return;
    await refresh();
    setSelectedSlideId(copy.id);
    setDraft(draftFromSlide(copy));
  };

  const deleteSlide = async () => {
    if (!selectedSlide) return;
    const ok = await run(
      () => client.deletePresentationSlide(selectedSlide.id),
      t("presentationSlideDeleted"),
    );
    if (ok !== null) await refresh();
  };

  const addSlide = async () => {
    if (!detail) return;
    const created = await run(
      () =>
        client.addPresentationSlide(detail.id, {
          layout: "concept",
          title: t("presentationNewSlide"),
          body: { bullets: [] },
        }),
      t("presentationSlideAdded"),
    );
    if (!created) return;
    await refresh();
    setSelectedSlideId(created.id);
    setDraft(draftFromSlide(created));
  };

  const uploadAsset = async (file: File) => {
    if (!detail) return;
    const asset = await run(
      () => client.uploadPresentationAsset(detail.id, file),
      t("presentationAssetUploaded"),
    );
    if (asset) setAssets((current) => [...current, asset]);
  };

  const removeAsset = async (asset: Asset) => {
    const ok = await run(
      () => client.deletePresentationAsset(asset.id),
      t("presentationAssetDeleted"),
    );
    if (ok !== null) setAssets((current) => current.filter((item) => item.id !== asset.id));
  };

  const exportDeck = async (kind: "pptx" | "pdf") => {
    if (!detail) return;
    const record = await run(
      () =>
        kind === "pptx"
          ? client.exportPresentationPptx(detail.id)
          : client.exportPresentationPdf(detail.id),
      t("presentationExported"),
    );
    if (record) setExports((current) => [record, ...current]);
  };

  const downloadExport = async (record: ExportRecord) => {
    const blob = await run(() => client.downloadPresentationExport(record.id));
    if (!blob) return;
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = record.filename;
    anchor.click();
    URL.revokeObjectURL(url);
  };

  const saveVersion = async () => {
    if (!detail) return;
    const version = await run(
      () => client.savePresentationVersion(detail.id),
      t("presentationVersionSaved"),
    );
    if (version) setVersions((current) => [version, ...current]);
  };

  const restoreVersion = async (version: VersionRecord) => {
    if (!detail) return;
    const restored = await run(
      () => client.restorePresentationVersion(detail.id, version.version),
      t("presentationVersionRestored"),
    );
    if (restored) {
      setDetail(restored);
      const first = restored.slides?.[0];
      setSelectedSlideId(first?.id ?? "");
      setDraft(first ? draftFromSlide(first) : null);
    }
  };

  if (loading) {
    return <p className="muted">{t("presentationLoading")}</p>;
  }

  return (
    <section className="content-view presentation-view">
      <div className="content-toolbar">
        <label className="content-inline-field">
          <span>{t("presentationProject")}</span>
          <select
            value={activeProject}
            onChange={(event) => {
              const next = event.target.value;
              setActiveProject(next);
              onProjectChange?.(next);
            }}
          >
            <option value="">{t("presentationSelectProject")}</option>
            {projects.map((project) => (
              <option key={project.id} value={project.id}>
                {project.name}
              </option>
            ))}
          </select>
        </label>
        <label className="content-inline-field">
          <span>{t("presentationShowArchived")}</span>
          <input
            type="checkbox"
            checked={includeArchived}
            onChange={(event) => setIncludeArchived(event.target.checked)}
          />
        </label>
      </div>

      {error ? <p className="form-error">{error}</p> : null}

      <div className="content-split">
        <aside className="content-tree">
          <div className="content-stack">
            <h3>{t("presentationDecks")}</h3>
            {presentations.length === 0 ? <p className="muted">{t("presentationNoDecks")}</p> : null}
            <ul>
              {presentations.map((item) => (
                <li
                  key={item.id}
                  className={`content-tree-topic${item.id === presentationId ? " is-active" : ""}`}
                >
                  <button type="button" onClick={() => void loadDeck(item.id)}>
                    <strong>{item.title}</strong>
                    <span className="muted">
                      {item.slide_count} {t("presentationSlides")} · {item.status}
                    </span>
                  </button>
                </li>
              ))}
            </ul>

            <h4>{t("presentationCreateDeck")}</h4>
            <label className="content-inline-field">
              <span>{t("presentationPackage")}</span>
              <select value={packageId} onChange={(event) => setPackageId(event.target.value)}>
                <option value="">{t("presentationSelectPackage")}</option>
                {packages.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.title}
                  </option>
                ))}
              </select>
            </label>
            <label className="content-inline-field">
              <span>{t("presentationTitle")}</span>
              <input
                value={createTitle}
                onChange={(event) => setCreateTitle(event.target.value)}
                placeholder={t("presentationTitlePlaceholder")}
              />
            </label>
            <label className="content-inline-field">
              <span>{t("presentationTheme")}</span>
              <select value={createTheme} onChange={(event) => setCreateTheme(event.target.value)}>
                {themes.map((theme) => (
                  <option key={theme.key} value={theme.key}>
                    {theme.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="content-inline-field">
              <span>{t("presentationLanguage")}</span>
              <select
                value={createLanguage}
                onChange={(event) =>
                  setCreateLanguage(event.target.value as (typeof LANGUAGES)[number])
                }
              >
                {LANGUAGES.map((language) => (
                  <option key={language} value={language}>
                    {language}
                  </option>
                ))}
              </select>
            </label>
            <Button
              variant="primary"
              disabled={busy || !packageId || !activeProject}
              onClick={() => void createDeck()}
            >
              {t("presentationCreate")}
            </Button>
          </div>
        </aside>

        <div className="content-editor">
          {!detail ? (
            <p className="muted">{t("presentationEmpty")}</p>
          ) : (
            <>
              <header className="content-panel-header">
                <div>
                  <h2>{detail.title}</h2>
                  <p className="muted">
                    {detail.theme?.name ?? detail.theme_key} · {detail.language} · {slides.length}{" "}
                    {t("presentationSlides")} · v{detail.current_version ?? 1}
                  </p>
                </div>
                <div className="content-toolbar">
                  {detail.package_id && onOpenContent ? (
                    <Button
                      variant="ghost"
                      disabled={busy}
                      onClick={() => onOpenContent(detail.package_id as string, detail.project_id)}
                    >
                      {t("presentationOpenContent")}
                    </Button>
                  ) : null}
                  <Button variant="secondary" disabled={busy} onClick={() => void planDeck()}>
                    {t("presentationPlan")}
                  </Button>
                  <Button variant="primary" disabled={busy} onClick={() => void generateDeck()}>
                    {t("presentationGenerate")}
                  </Button>
                  <Button variant="secondary" disabled={busy} onClick={() => void exportDeck("pptx")}>
                    {t("presentationExportPptx")}
                  </Button>
                  <Button variant="secondary" disabled={busy} onClick={() => void exportDeck("pdf")}>
                    {t("presentationExportPdf")}
                  </Button>
                </div>
              </header>

              <div className="content-toolbar">
                <label className="content-inline-field">
                  <span>{t("presentationScope")}</span>
                  <select
                    value={planScope}
                    onChange={(event) =>
                      setPlanScope(event.target.value as (typeof SCOPES)[number])
                    }
                  >
                    {SCOPES.map((scope) => (
                      <option key={scope} value={scope}>
                        {scope}
                      </option>
                    ))}
                  </select>
                </label>
                {planScope !== "program" ? (
                  <label className="content-inline-field">
                    <span>{t("presentationScopeId")}</span>
                    <input
                      value={planScopeId}
                      onChange={(event) => setPlanScopeId(event.target.value)}
                    />
                  </label>
                ) : null}
              </div>

              {plan ? (
                <div className="presentation-plan">
                  <p>
                    {t("presentationEstimate", {
                      count: plan.estimated_slide_count,
                      topics: plan.coverage?.topics_covered ?? 0,
                      total: plan.coverage?.topics ?? 0,
                    })}
                  </p>
                  {(plan.warnings ?? []).length ? (
                    <ul className="presentation-warnings">
                      {(plan.warnings ?? []).map((warning) => (
                        <li key={warning}>{warning}</li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              ) : null}

              <div className="presentation-slides">
                <div className="presentation-slide-list">
                  {slides.map((slide, index) => (
                    <button
                      key={slide.id}
                      type="button"
                      className={`presentation-slide-item${
                        slide.id === selectedSlideId ? " is-active" : ""
                      }`}
                      onClick={() => selectSlide(slide)}
                    >
                      <span className="presentation-slide-number">{index + 1}</span>
                      <span>
                        <strong>{slide.title || t("presentationUntitled")}</strong>
                        <small>{slide.layout}</small>
                      </span>
                    </button>
                  ))}
                  <Button variant="secondary" disabled={busy} onClick={() => void addSlide()}>
                    {t("presentationAddSlide")}
                  </Button>
                </div>

                {selectedSlide && draft ? (
                  <div className="content-stack presentation-editor">
                    <SlidePreview
                      slide={selectedSlide}
                      theme={detail.theme}
                      assetUrls={assetUrls}
                      slideWidth={detail.slide_width_in}
                      slideHeight={detail.slide_height_in}
                    />
                    <p className="muted presentation-autosave">{t("presentationAutosave")}</p>
                    <label className="content-inline-field">
                      <span>{t("presentationSlideTitle")}</span>
                      <input
                        value={draft.title}
                        onChange={(event) =>
                          setDraft((current) =>
                            current ? { ...current, title: event.target.value } : current,
                          )
                        }
                      />
                    </label>
                    <label className="content-inline-field">
                      <span>{t("presentationSlideSubtitle")}</span>
                      <input
                        value={draft.subtitle}
                        onChange={(event) =>
                          setDraft((current) =>
                            current ? { ...current, subtitle: event.target.value } : current,
                          )
                        }
                      />
                    </label>
                    <label className="content-inline-field">
                      <span>{t("presentationSlideLayout")}</span>
                      <select
                        value={draft.layout}
                        onChange={(event) =>
                          setDraft((current) =>
                            current
                              ? { ...current, layout: event.target.value as Slide["layout"] }
                              : current,
                          )
                        }
                      >
                        {layouts.map((layout) => (
                          <option key={layout.key} value={layout.key}>
                            {layout.name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="content-inline-field">
                      <span>{t("presentationSlideBullets")}</span>
                      <textarea
                        rows={6}
                        value={draft.bullets}
                        onChange={(event) =>
                          setDraft((current) =>
                            current ? { ...current, bullets: event.target.value } : current,
                          )
                        }
                      />
                    </label>
                    <label className="content-inline-field">
                      <span>{t("presentationSlideNotes")}</span>
                      <textarea
                        rows={4}
                        value={draft.notes}
                        onChange={(event) =>
                          setDraft((current) =>
                            current ? { ...current, notes: event.target.value } : current,
                          )
                        }
                      />
                    </label>
                    <div className="content-toolbar">
                      <Button variant="primary" disabled={busy} onClick={() => void saveSlide()}>
                        {t("presentationSaveSlide")}
                      </Button>
                      <Button variant="secondary" disabled={busy} onClick={() => void moveSlide(-1)}>
                        {t("presentationMoveUp")}
                      </Button>
                      <Button variant="secondary" disabled={busy} onClick={() => void moveSlide(1)}>
                        {t("presentationMoveDown")}
                      </Button>
                      <Button variant="secondary" disabled={busy} onClick={() => void duplicateSlide()}>
                        {t("presentationDuplicateSlide")}
                      </Button>
                      <Button variant="danger" disabled={busy} onClick={() => void deleteSlide()}>
                        {t("presentationDeleteSlide")}
                      </Button>
                    </div>
                  </div>
                ) : (
                  <p className="muted">{t("presentationNoSlideSelected")}</p>
                )}
              </div>

              <div className="presentation-grid">
                <section>
                  <h4>{t("presentationAssets")}</h4>
                  <input
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    onChange={(event) => {
                      const file = event.target.files?.[0];
                      if (file) void uploadAsset(file);
                      event.target.value = "";
                    }}
                  />
                  <ul className="content-list">
                    {assets.map((asset) => (
                      <li key={asset.id} className="content-list-item">
                        <div>
                          <strong>{asset.filename}</strong>
                          <p className="muted">
                            {asset.mime_type} · {asset.byte_size} B
                          </p>
                        </div>
                        <Button variant="danger" onClick={() => void removeAsset(asset)}>
                          {t("presentationDelete")}
                        </Button>
                      </li>
                    ))}
                  </ul>
                </section>

                <section>
                  <h4>{t("presentationExports")}</h4>
                  <ul className="content-list">
                    {exports.map((record) => (
                      <li key={record.id} className="content-list-item">
                        <div>
                          <strong>{record.filename}</strong>
                          <p className="muted">
                            {record.kind.toUpperCase()} · {record.status}
                            {record.error ? ` · ${record.error}` : ""}
                          </p>
                        </div>
                        {record.status === "completed" ? (
                          <Button variant="secondary" onClick={() => void downloadExport(record)}>
                            {t("presentationDownload")}
                          </Button>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                </section>

                <section>
                  <h4>{t("presentationVersions")}</h4>
                  <Button variant="secondary" disabled={busy} onClick={() => void saveVersion()}>
                    {t("presentationSaveVersion")}
                  </Button>
                  <ul className="content-list">
                    {versions.map((version) => (
                      <li key={version.id} className="content-list-item">
                        <div>
                          <strong>
                            v{version.version} · {version.description}
                          </strong>
                          <p className="muted">{version.created_at}</p>
                        </div>
                        <Button variant="secondary" onClick={() => void restoreVersion(version)}>
                          {t("presentationRestore")}
                        </Button>
                      </li>
                    ))}
                  </ul>
                </section>
              </div>
            </>
          )}
        </div>
      </div>
    </section>
  );
}
