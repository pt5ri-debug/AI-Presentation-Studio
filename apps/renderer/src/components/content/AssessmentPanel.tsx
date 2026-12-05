import { useCallback, useEffect, useState } from "react";
import type {
  AssessmentQuestion,
  AssessmentQuestionCreate,
  ContentPackageDetail,
} from "@aps/contracts";

import { ApiError, type ApiClient } from "../../api/client";
import { translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";

const KINDS = [
  "multiple_choice",
  "true_false",
  "short_answer",
  "technical",
  "practical",
  "case_study",
  "scenario",
  "knowledge_check",
  "final_assessment",
] as const;
const DIFFICULTIES = ["beginner", "intermediate", "advanced", "expert"] as const;

interface OptionDraft {
  text: string;
  is_correct: boolean;
}

const EMPTY_OPTIONS: OptionDraft[] = [
  { text: "", is_correct: true },
  { text: "", is_correct: false },
];

export interface AssessmentPanelProps {
  client: ApiClient;
  locale: Locale;
  packageId: string;
  detail: ContentPackageDetail;
  onNotify: (tone: "success" | "error", message: string) => void;
  onChanged: () => void;
}

export function AssessmentPanel({
  client,
  locale,
  packageId,
  detail,
  onNotify,
  onChanged,
}: AssessmentPanelProps) {
  const t = useCallback(
    (key: string, values?: Record<string, string | number>) => translate(locale, key, values),
    [locale],
  );
  const sessions = (detail.days ?? []).flatMap((day) => day.sessions ?? []);
  const [sessionId, setSessionId] = useState("");
  const [learnerOnly, setLearnerOnly] = useState(false);
  const [items, setItems] = useState<AssessmentQuestion[]>([]);
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({
    kind: "multiple_choice",
    text: "",
    correct_answer: "",
    explanation: "",
    difficulty: "intermediate",
    points: 1,
    learner_visible: true,
  });
  const [options, setOptions] = useState<OptionDraft[]>(EMPTY_OPTIONS);

  const describe = useCallback(
    (err: unknown) =>
      err instanceof ApiError
        ? err.isNetworkError
          ? t("networkError")
          : err.message
        : t("contentActionFailed"),
    [t],
  );

  const load = useCallback(async () => {
    try {
      const response = await client.listAssessmentQuestions(packageId, {
        sessionId: sessionId || undefined,
        learnerOnly,
      });
      setItems(response.items);
    } catch (err) {
      onNotify("error", describe(err));
    }
  }, [client, describe, learnerOnly, onNotify, packageId, sessionId]);

  useEffect(() => {
    void load();
  }, [load]);

  const add = useCallback(async () => {
    if (!form.text.trim()) {
      return;
    }
    setBusy(true);
    try {
      const choice = form.kind === "multiple_choice" || form.kind === "true_false";
      await client.addAssessmentQuestion(packageId, {
        session_id: sessionId || undefined,
        kind: form.kind as AssessmentQuestion["kind"],
        text: form.text,
        correct_answer: form.correct_answer,
        explanation: form.explanation,
        difficulty: form.difficulty as AssessmentQuestion["difficulty"],
        points: Number(form.points) || 1,
        learner_visible: form.learner_visible,
        options: (choice
          ? options.filter((option) => option.text.trim())
          : []) as AssessmentQuestionCreate["options"],
      });
      setForm({ ...form, text: "", correct_answer: "", explanation: "" });
      setOptions(EMPTY_OPTIONS);
      await load();
      onChanged();
      onNotify("success", t("contentQuestionAdded"));
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(false);
    }
  }, [client, describe, form, load, onChanged, onNotify, options, packageId, sessionId, t]);

  return (
    <section className="panel">
      <header className="panel-header">
        <h3>{t("contentAssessment")}</h3>
      </header>

      <div className="form-grid">
        <label className="field">
          <span className="field-label">{t("contentSession")}</span>
          <select value={sessionId} onChange={(event) => setSessionId(event.target.value)}>
            <option value="">{t("contentAllSessions")}</option>
            {sessions.map((session) => (
              <option key={session.id} value={session.id}>
                {session.title}
              </option>
            ))}
          </select>
        </label>
        <label className="checkbox-field">
          <input
            type="checkbox"
            checked={learnerOnly}
            onChange={(event) => setLearnerOnly(event.target.checked)}
          />
          <span>{t("contentLearnerOnly")}</span>
        </label>
      </div>

      <ul className="content-list">
        {items.map((question) => (
          <li key={question.id} className="content-list-item content-question">
            <div>
              <strong>{question.text}</strong>
              <p className="setting-hint">
                {question.kind} · {question.difficulty} · {question.points} pt ·{" "}
                {question.learner_visible ? t("contentVisible") : t("contentHidden")}
              </p>
              {(question.options ?? []).length > 0 ? (
                <ol className="content-options">
                  {(question.options ?? []).map((option) => (
                    <li key={option.id} className={option.is_correct ? "is-correct" : ""}>
                      {option.text}
                      {option.is_correct ? ` ✓ ${t("contentCorrectAnswer")}` : ""}
                    </li>
                  ))}
                </ol>
              ) : question.correct_answer ? (
                <p className="setting-hint">
                  {t("contentCorrectAnswer")}: {question.correct_answer}
                </p>
              ) : null}
            </div>
            <Button
              variant="ghost"
              onClick={() =>
                void client.deleteAssessmentQuestion(question.id).then(async () => {
                  await load();
                  onChanged();
                })
              }
            >
              {t("delete")}
            </Button>
          </li>
        ))}
        {items.length === 0 ? <li className="setting-hint">{t("contentNoQuestions")}</li> : null}
      </ul>

      <div className="form-grid">
        <label className="field">
          <span className="field-label">{t("contentQuestionKind")}</span>
          <select value={form.kind} onChange={(event) => setForm({ ...form, kind: event.target.value })}>
            {KINDS.map((kind) => (
              <option key={kind} value={kind}>
                {t(`contentQuestionKind_${kind}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field-label">{t("contentDifficulty")}</span>
          <select
            value={form.difficulty}
            onChange={(event) => setForm({ ...form, difficulty: event.target.value })}
          >
            {DIFFICULTIES.map((level) => (
              <option key={level} value={level}>
                {level}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field-label">{t("contentPoints")}</span>
          <input
            type="number"
            min={0}
            step={0.5}
            value={form.points}
            onChange={(event) => setForm({ ...form, points: Number(event.target.value) })}
          />
        </label>
        <label className="checkbox-field">
          <input
            type="checkbox"
            checked={form.learner_visible}
            onChange={(event) => setForm({ ...form, learner_visible: event.target.checked })}
          />
          <span>{t("contentLearnerVisible")}</span>
        </label>
      </div>
      <label className="field">
        <span className="field-label">{t("contentQuestionText")}</span>
        <textarea
          rows={2}
          value={form.text}
          onChange={(event) => setForm({ ...form, text: event.target.value })}
        />
      </label>

      {form.kind === "multiple_choice" || form.kind === "true_false" ? (
        <fieldset className="content-options-editor">
          <legend>{t("contentOptions")}</legend>
          {options.map((option, index) => (
            <div key={index} className="content-option-row">
              <input
                type="radio"
                name="correct-option"
                checked={option.is_correct}
                onChange={() =>
                  setOptions((current) =>
                    current.map((item, itemIndex) => ({
                      ...item,
                      is_correct: itemIndex === index,
                    })),
                  )
                }
                aria-label={t("contentMarkCorrect")}
              />
              <input
                value={option.text}
                onChange={(event) =>
                  setOptions((current) =>
                    current.map((item, itemIndex) =>
                      itemIndex === index ? { ...item, text: event.target.value } : item,
                    ),
                  )
                }
              />
              <Button
                variant="ghost"
                onClick={() =>
                  setOptions((current) => current.filter((_, itemIndex) => itemIndex !== index))
                }
                disabled={options.length <= 2}
              >
                {t("delete")}
              </Button>
            </div>
          ))}
          <Button
            variant="ghost"
            onClick={() => setOptions((current) => [...current, { text: "", is_correct: false }])}
          >
            {t("contentAddOption")}
          </Button>
        </fieldset>
      ) : (
        <label className="field">
          <span className="field-label">{t("contentModelAnswer")}</span>
          <textarea
            rows={2}
            value={form.correct_answer}
            onChange={(event) => setForm({ ...form, correct_answer: event.target.value })}
          />
        </label>
      )}

      <label className="field">
        <span className="field-label">{t("contentExplanation")}</span>
        <textarea
          rows={2}
          value={form.explanation}
          onChange={(event) => setForm({ ...form, explanation: event.target.value })}
        />
      </label>
      <Button variant="secondary" onClick={() => void add()} disabled={busy}>
        {t("contentAddQuestion")}
      </Button>
    </section>
  );
}
