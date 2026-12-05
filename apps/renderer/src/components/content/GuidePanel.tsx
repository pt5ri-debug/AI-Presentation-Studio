import { useCallback, useEffect, useState } from "react";
import type {
  ContentPackageDetail,
  LearnerExport,
  LearnerMaterial,
  TrainerGuide,
} from "@aps/contracts";

import { ApiError, type ApiClient } from "../../api/client";
import { translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";

const lines = (value: string): string[] =>
  value
    .split("\n")
    .map((item) => item.trim())
    .filter(Boolean);

interface SequenceDraft {
  minutes: number;
  activity: string;
  notes: string;
}

export interface GuidePanelProps {
  client: ApiClient;
  locale: Locale;
  packageId: string;
  detail: ContentPackageDetail;
  onNotify: (tone: "success" | "error", message: string) => void;
  onChanged: () => void;
}

export function GuidePanel({
  client,
  locale,
  packageId,
  detail,
  onNotify,
  onChanged,
}: GuidePanelProps) {
  const t = useCallback(
    (key: string, values?: Record<string, string | number>) => translate(locale, key, values),
    [locale],
  );
  const sessions = (detail.days ?? []).flatMap((day) => day.sessions ?? []);
  const [sessionId, setSessionId] = useState(sessions[0]?.id ?? "");
  const [guide, setGuide] = useState<TrainerGuide | null>(null);
  const [material, setMaterial] = useState<LearnerMaterial | null>(null);
  const [exportPreview, setExportPreview] = useState<LearnerExport | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [guideForm, setGuideForm] = useState({
    preparation: "",
    opening: "",
    closing: "",
    time_management: "",
    facilitation: "",
    key_points: "",
    questions: "",
    materials: "",
    misconceptions: "",
  });
  const [sequence, setSequence] = useState<SequenceDraft[]>([]);
  const [materialForm, setMaterialForm] = useState({
    notes: "",
    summaries: "",
    definitions: "",
    examples: "",
    exercises: "",
    reference_list: "",
    practice_questions: "",
    note_areas: "",
    visibility: "learner",
    include_answers: false,
  });

  const describe = useCallback(
    (err: unknown) =>
      err instanceof ApiError
        ? err.isNetworkError
          ? t("networkError")
          : err.message
        : t("contentActionFailed"),
    [t],
  );

  const emptyGuide = useCallback(() => {
    setGuide(null);
    setGuideForm({
      preparation: "",
      opening: "",
      closing: "",
      time_management: "",
      facilitation: "",
      key_points: "",
      questions: "",
      materials: "",
      misconceptions: "",
    });
    setSequence([]);
  }, []);

  const emptyMaterial = useCallback(() => {
    setMaterial(null);
    setMaterialForm({
      notes: "",
      summaries: "",
      definitions: "",
      examples: "",
      exercises: "",
      reference_list: "",
      practice_questions: "",
      note_areas: "",
      visibility: "learner",
      include_answers: false,
    });
  }, []);

  const load = useCallback(async () => {
    if (!sessionId) {
      return;
    }
    setExportPreview(null);
    try {
      const loaded = await client.getTrainerGuide(packageId, sessionId);
      setGuide(loaded);
      setGuideForm({
        preparation: loaded.preparation ?? "",
        opening: loaded.opening ?? "",
        closing: loaded.closing ?? "",
        time_management: loaded.time_management ?? "",
        facilitation: loaded.facilitation ?? "",
        key_points: (loaded.key_points ?? []).join("\n"),
        questions: (loaded.questions ?? []).join("\n"),
        materials: (loaded.materials ?? []).join("\n"),
        misconceptions: (loaded.misconceptions ?? []).join("\n"),
      });
      setSequence(
        (loaded.sequence ?? []).map((item) => ({
          minutes: item.minutes ?? 0,
          activity: item.activity,
          notes: item.notes ?? "",
        })),
      );
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        emptyGuide();
      } else {
        onNotify("error", describe(err));
      }
    }
    try {
      const loadedMaterial = await client.getLearnerMaterial(packageId, sessionId);
      setMaterial(loadedMaterial);
      setMaterialForm({
        notes: loadedMaterial.notes ?? "",
        summaries: (loadedMaterial.summaries ?? []).join("\n"),
        definitions: (loadedMaterial.definitions ?? []).join("\n"),
        examples: (loadedMaterial.examples ?? []).join("\n"),
        exercises: (loadedMaterial.exercises ?? []).join("\n"),
        reference_list: (loadedMaterial.reference_list ?? []).join("\n"),
        practice_questions: (loadedMaterial.practice_questions ?? []).join("\n"),
        note_areas: loadedMaterial.note_areas ?? "",
        visibility: loadedMaterial.visibility ?? "learner",
        include_answers: loadedMaterial.include_answers ?? false,
      });
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        emptyMaterial();
      } else {
        onNotify("error", describe(err));
      }
    }
  }, [client, describe, emptyGuide, emptyMaterial, onNotify, packageId, sessionId]);

  useEffect(() => {
    void load();
  }, [load]);

  const saveGuide = useCallback(async () => {
    setBusy("guide");
    try {
      const saved = await client.saveTrainerGuide(packageId, sessionId, {
        preparation: guideForm.preparation,
        opening: guideForm.opening,
        closing: guideForm.closing,
        time_management: guideForm.time_management,
        facilitation: guideForm.facilitation,
        key_points: lines(guideForm.key_points),
        questions: lines(guideForm.questions),
        materials: lines(guideForm.materials),
        misconceptions: lines(guideForm.misconceptions),
        sequence: sequence.filter((item) => item.activity.trim()),
      });
      setGuide(saved);
      onNotify("success", t("contentSaved"));
      onChanged();
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(null);
    }
  }, [client, describe, guideForm, onChanged, onNotify, packageId, sequence, sessionId, t]);

  const saveMaterial = useCallback(async () => {
    setBusy("material");
    try {
      const saved = await client.saveLearnerMaterial(packageId, sessionId, {
        notes: materialForm.notes,
        summaries: lines(materialForm.summaries),
        definitions: lines(materialForm.definitions),
        examples: lines(materialForm.examples),
        exercises: lines(materialForm.exercises),
        reference_list: lines(materialForm.reference_list),
        practice_questions: lines(materialForm.practice_questions),
        note_areas: materialForm.note_areas,
        visibility: materialForm.visibility as LearnerMaterial["visibility"],
        include_answers: materialForm.include_answers,
      });
      setMaterial(saved);
      onNotify("success", t("contentSaved"));
      onChanged();
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(null);
    }
  }, [client, describe, materialForm, onChanged, onNotify, packageId, sessionId, t]);

  const previewExport = useCallback(async () => {
    try {
      setExportPreview(await client.learnerExport(packageId, sessionId));
    } catch (err) {
      onNotify("error", describe(err));
    }
  }, [client, describe, onNotify, packageId, sessionId]);

  return (
    <div className="content-stack">
      <section className="panel">
        <header className="panel-header">
          <h3>{t("contentTrainerGuide")}</h3>
          <Button variant="primary" onClick={() => void saveGuide()} disabled={busy !== null}>
            {t("save")}
          </Button>
        </header>
        <label className="field">
          <span className="field-label">{t("contentSession")}</span>
          <select value={sessionId} onChange={(event) => setSessionId(event.target.value)}>
            {sessions.map((session) => (
              <option key={session.id} value={session.id}>
                {session.title}
              </option>
            ))}
          </select>
        </label>
        {guide ? (
          <p className="setting-hint" data-testid="content-guide-fit">
            {t("contentGuideTiming", {
              sequence: guide.sequence_minutes ?? 0,
              planned: guide.planned_minutes ?? 0,
            })}
            {guide.fits_session ? ` · ${t("contentFits")}` : ` · ${t("contentOverruns")}`}
          </p>
        ) : null}
        <label className="field">
          <span className="field-label">{t("contentPreparation")}</span>
          <textarea
            rows={2}
            value={guideForm.preparation}
            onChange={(event) => setGuideForm({ ...guideForm, preparation: event.target.value })}
          />
        </label>
        <label className="field">
          <span className="field-label">{t("contentOpening")}</span>
          <textarea
            rows={2}
            value={guideForm.opening}
            onChange={(event) => setGuideForm({ ...guideForm, opening: event.target.value })}
          />
        </label>
        <fieldset className="content-sequence">
          <legend>{t("contentSequence")}</legend>
          {sequence.map((item, index) => (
            <div key={index} className="content-sequence-row">
              <input
                type="number"
                min={0}
                value={item.minutes}
                onChange={(event) =>
                  setSequence((current) =>
                    current.map((entry, entryIndex) =>
                      entryIndex === index
                        ? { ...entry, minutes: Number(event.target.value) }
                        : entry,
                    ),
                  )
                }
              />
              <input
                value={item.activity}
                onChange={(event) =>
                  setSequence((current) =>
                    current.map((entry, entryIndex) =>
                      entryIndex === index ? { ...entry, activity: event.target.value } : entry,
                    ),
                  )
                }
              />
              <input
                value={item.notes}
                onChange={(event) =>
                  setSequence((current) =>
                    current.map((entry, entryIndex) =>
                      entryIndex === index ? { ...entry, notes: event.target.value } : entry,
                    ),
                  )
                }
              />
              <Button
                variant="ghost"
                onClick={() =>
                  setSequence((current) => current.filter((_, entryIndex) => entryIndex !== index))
                }
              >
                {t("delete")}
              </Button>
            </div>
          ))}
          <Button
            variant="ghost"
            onClick={() =>
              setSequence((current) => [...current, { minutes: 10, activity: "", notes: "" }])
            }
          >
            {t("contentAddSequenceItem")}
          </Button>
        </fieldset>
        <div className="form-grid">
          {(
            [
              ["closing", "contentClosing"],
              ["time_management", "contentTimeManagement"],
              ["facilitation", "contentFacilitation"],
              ["key_points", "contentKeyPoints"],
              ["questions", "contentQuestions"],
              ["materials", "contentMaterials"],
              ["misconceptions", "contentMisconceptions"],
            ] as const
          ).map(([field, label]) => (
            <label key={field} className="field">
              <span className="field-label">{t(label)}</span>
              <textarea
                rows={3}
                value={guideForm[field]}
                onChange={(event) => setGuideForm({ ...guideForm, [field]: event.target.value })}
                placeholder={
                  field === "closing" || field === "time_management" || field === "facilitation"
                    ? undefined
                    : t("contentOnePerLine")
                }
              />
            </label>
          ))}
        </div>
      </section>

      <section className="panel">
        <header className="panel-header">
          <h3>{t("contentLearnerMaterial")}</h3>
          <Button variant="primary" onClick={() => void saveMaterial()} disabled={busy !== null}>
            {t("save")}
          </Button>
        </header>
        <label className="field">
          <span className="field-label">{t("contentVisibility")}</span>
          <select
            value={materialForm.visibility}
            onChange={(event) =>
              setMaterialForm({ ...materialForm, visibility: event.target.value })
            }
          >
            <option value="learner">{t("contentVisibilityLearner")}</option>
            <option value="both">{t("contentVisibilityBoth")}</option>
            <option value="trainer">{t("contentVisibilityTrainer")}</option>
          </select>
        </label>
        <label className="checkbox-field">
          <input
            type="checkbox"
            checked={materialForm.include_answers}
            onChange={(event) =>
              setMaterialForm({ ...materialForm, include_answers: event.target.checked })
            }
          />
          <span>{t("contentIncludeAnswers")}</span>
        </label>
        <label className="field">
          <span className="field-label">{t("contentNotes")}</span>
          <textarea
            rows={3}
            value={materialForm.notes}
            onChange={(event) => setMaterialForm({ ...materialForm, notes: event.target.value })}
          />
        </label>
        <div className="form-grid">
          {(
            [
              ["summaries", "contentSummaries"],
              ["definitions", "contentDefinitions"],
              ["examples", "contentExamples"],
              ["exercises", "contentExercises"],
              ["reference_list", "contentReferenceList"],
              ["practice_questions", "contentPracticeQuestions"],
            ] as const
          ).map(([field, label]) => (
            <label key={field} className="field">
              <span className="field-label">{t(label)}</span>
              <textarea
                rows={3}
                value={materialForm[field]}
                onChange={(event) =>
                  setMaterialForm({ ...materialForm, [field]: event.target.value })
                }
                placeholder={t("contentOnePerLine")}
              />
            </label>
          ))}
        </div>
        {material ? (
          <p className="setting-hint">
            {t("contentMaterialVisibility", { visibility: material.visibility ?? "learner" })}
          </p>
        ) : null}
        <div className="ai-actions">
          <Button variant="secondary" onClick={() => void previewExport()}>
            {t("contentPreviewExport")}
          </Button>
        </div>
        {exportPreview ? (
          <div className="content-export" data-testid="content-export-preview">
            <p className="setting-hint">
              {t("contentExportHidden", { count: exportPreview.excluded_question_count ?? 0 })}
            </p>
            <pre>{JSON.stringify(exportPreview, null, 2)}</pre>
          </div>
        ) : null}
      </section>
    </div>
  );
}
