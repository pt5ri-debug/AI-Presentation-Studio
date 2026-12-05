import { useCallback, useEffect, useState } from "react";
import type {
  ContentExample,
  ContentObjective,
  ContentPackageDetail,
  ContentSection,
  PlanObjectiveView,
  TopicContent,
} from "@aps/contracts";

import { ApiError, type ApiClient } from "../../api/client";
import { translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";

const BLOOM = ["remember", "understand", "apply", "analyze", "evaluate", "create"] as const;
const DEPTHS = ["concise", "standard", "detailed", "comprehensive"] as const;
const CLASSIFICATIONS = ["hypothetical", "source_supported", "simulation", "case_study"] as const;

export interface TopicPanelProps {
  client: ApiClient;
  locale: Locale;
  packageId: string;
  detail: ContentPackageDetail;
  onNotify: (tone: "success" | "error", message: string) => void;
  onChanged: () => void;
}

interface Draft {
  title: string;
  introduction: string;
  prerequisites: string;
  keyConcepts: string;
  detailedExplanation: string;
  procedures: string;
  commonMistakes: string;
  bestPractices: string;
  discussionQuestions: string;
  keyTakeaways: string;
  summary: string;
  depth: string;
  status: string;
}

const EMPTY_DRAFT: Draft = {
  title: "",
  introduction: "",
  prerequisites: "",
  keyConcepts: "",
  detailedExplanation: "",
  procedures: "",
  commonMistakes: "",
  bestPractices: "",
  discussionQuestions: "",
  keyTakeaways: "",
  summary: "",
  depth: "comprehensive",
  status: "draft",
};

const lines = (value: string): string[] =>
  value
    .split("\n")
    .map((item) => item.trim())
    .filter(Boolean);

const toDraft = (content: TopicContent): Draft => ({
  title: content.title,
  introduction: content.introduction ?? "",
  prerequisites: content.prerequisites ?? "",
  keyConcepts: (content.key_concepts ?? []).join(", "),
  detailedExplanation: content.detailed_explanation ?? "",
  procedures: (content.procedures ?? []).join("\n"),
  commonMistakes: (content.common_mistakes ?? []).join("\n"),
  bestPractices: (content.best_practices ?? []).join("\n"),
  discussionQuestions: (content.discussion_questions ?? []).join("\n"),
  keyTakeaways: (content.key_takeaways ?? []).join("\n"),
  summary: content.summary ?? "",
  depth: content.depth ?? "comprehensive",
  status: content.status ?? "draft",
});

export function TopicPanel({
  client,
  locale,
  packageId,
  detail,
  onNotify,
  onChanged,
}: TopicPanelProps) {
  const t = useCallback(
    (key: string, values?: Record<string, string | number>) => translate(locale, key, values),
    [locale],
  );
  const [topicId, setTopicId] = useState("");
  const [draft, setDraft] = useState<Draft>(EMPTY_DRAFT);
  const [sections, setSections] = useState<ContentSection[]>([]);
  const [objectives, setObjectives] = useState<ContentObjective[]>([]);
  const [planObjectives, setPlanObjectives] = useState<PlanObjectiveView[]>([]);
  const [examples, setExamples] = useState<ContentExample[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [sectionForm, setSectionForm] = useState({ heading: "", body: "", kind: "explanation" });
  const [objectiveForm, setObjectiveForm] = useState({
    description: "",
    measurable_action: "",
    bloom_level: "understand",
    assessment_method: "",
  });
  const [exampleForm, setExampleForm] = useState({
    title: "",
    classification: "hypothetical",
    description: "",
    scenario: "",
    tasks: "",
    expected_answer: "",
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

  const load = useCallback(
    async (targetId: string) => {
      if (!targetId) {
        setDraft(EMPTY_DRAFT);
        setSections([]);
        setObjectives([]);
        setPlanObjectives([]);
        setExamples([]);
        return;
      }
      try {
        const content = await client.getTopicContent(packageId, targetId);
        setDraft(toDraft(content));
        setSections(content.sections ?? []);
      } catch (err) {
        if (err instanceof ApiError && err.status === 404) {
          setDraft(EMPTY_DRAFT);
          setSections([]);
        } else {
          onNotify("error", describe(err));
        }
      }
      try {
        const [own, comparison, exampleItems] = await Promise.all([
          client.listContentObjectives(packageId, targetId),
          client.compareContentObjectives(packageId, targetId),
          client.listContentExamples(packageId, targetId),
        ]);
        setObjectives(own);
        setPlanObjectives(comparison.existing ?? []);
        setExamples(exampleItems);
      } catch (err) {
        onNotify("error", describe(err));
      }
    },
    [client, describe, onNotify, packageId],
  );

  useEffect(() => {
    const first = detail.days?.[0]?.sessions?.[0]?.topics?.[0]?.topic_id ?? "";
    setTopicId((current) => current || first);
  }, [detail]);

  useEffect(() => {
    void load(topicId);
  }, [load, topicId]);

  const save = useCallback(async () => {
    if (!topicId) {
      return;
    }
    setBusy("save");
    try {
      await client.saveTopicContent(packageId, topicId, {
        title: draft.title,
        introduction: draft.introduction,
        prerequisites: draft.prerequisites,
        key_concepts: draft.keyConcepts
          .split(",")
          .map((item) => item.trim())
          .filter(Boolean),
        detailed_explanation: draft.detailedExplanation,
        procedures: lines(draft.procedures),
        common_mistakes: lines(draft.commonMistakes),
        best_practices: lines(draft.bestPractices),
        discussion_questions: lines(draft.discussionQuestions),
        key_takeaways: lines(draft.keyTakeaways),
        summary: draft.summary,
        depth: draft.depth as TopicContent["depth"],
      });
      onNotify("success", t("contentSaved"));
      await load(topicId);
      onChanged();
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(null);
    }
  }, [client, describe, draft, load, onChanged, onNotify, packageId, t, topicId]);

  const addSection = useCallback(async () => {
    if (!topicId || !sectionForm.heading.trim()) {
      return;
    }
    setBusy("section");
    try {
      const content = await client.getTopicContent(packageId, topicId);
      await client.addContentSection(content.id, {
        heading: sectionForm.heading,
        body: sectionForm.body,
        section_type: sectionForm.kind,
      });
      setSectionForm({ heading: "", body: "", kind: "explanation" });
      await load(topicId);
      onNotify("success", t("contentSectionAdded"));
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(null);
    }
  }, [client, describe, load, onNotify, packageId, sectionForm, t, topicId]);

  const updateSection = useCallback(
    async (section: ContentSection, patch: { heading?: string; body?: string }) => {
      try {
        await client.updateContentSection(section.id, patch);
        await load(topicId);
      } catch (err) {
        onNotify("error", describe(err));
      }
    },
    [client, describe, load, onNotify, topicId],
  );

  const moveSection = useCallback(
    async (index: number, direction: -1 | 1) => {
      const next = [...sections];
      const target = index + direction;
      const current = next[index];
      const swap = next[target];
      if (!current || !swap) {
        return;
      }
      next[index] = swap;
      next[target] = current;
      setSections(next);
      try {
        await client.reorderContentSections(
          sections[0]?.topic_content_id ?? "",
          next.map((section) => section.id),
        );
      } catch (err) {
        onNotify("error", describe(err));
      }
    },
    [client, describe, onNotify, sections],
  );

  const deleteSection = useCallback(
    async (section: ContentSection) => {
      try {
        await client.deleteContentSection(section.id);
        await load(topicId);
      } catch (err) {
        onNotify("error", describe(err));
      }
    },
    [client, describe, load, onNotify, topicId],
  );

  const addObjective = useCallback(async () => {
    if (!topicId || !objectiveForm.description.trim()) {
      return;
    }
    setBusy("objective");
    try {
      await client.addContentObjective(packageId, {
        topic_id: topicId,
        description: objectiveForm.description,
        measurable_action: objectiveForm.measurable_action,
        bloom_level: objectiveForm.bloom_level as ContentObjective["bloom_level"],
        assessment_method: objectiveForm.assessment_method,
      });
      setObjectiveForm({
        description: "",
        measurable_action: "",
        bloom_level: "understand",
        assessment_method: "",
      });
      await load(topicId);
      onNotify("success", t("contentObjectiveAdded"));
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(null);
    }
  }, [client, describe, load, objectiveForm, onNotify, packageId, t, topicId]);

  const addExample = useCallback(async () => {
    if (!topicId || !exampleForm.title.trim()) {
      return;
    }
    setBusy("example");
    try {
      await client.addContentExample(packageId, {
        topic_id: topicId,
        title: exampleForm.title,
        classification: exampleForm.classification as ContentExample["classification"],
        description: exampleForm.description,
        scenario: exampleForm.scenario,
        tasks: lines(exampleForm.tasks),
        expected_answer: exampleForm.expected_answer,
      });
      setExampleForm({
        title: "",
        classification: "hypothetical",
        description: "",
        scenario: "",
        tasks: "",
        expected_answer: "",
      });
      await load(topicId);
      onNotify("success", t("contentExampleAdded"));
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(null);
    }
  }, [client, describe, exampleForm, load, onNotify, packageId, t, topicId]);

  return (
    <div className="content-split">
      <aside className="panel content-tree" aria-label={t("contentTopics")}>
        {(detail.days ?? []).map((day) => (
          <div key={day.id} className="content-tree-day">
            <h4>
              {t("contentDay")} {day.day_number}
            </h4>
            {(day.sessions ?? []).map((session) => (
              <div key={session.id}>
                <p className="content-tree-session">{session.title}</p>
                <ul>
                  {(session.topics ?? []).map((topic) => (
                    <li key={topic.topic_id}>
                      <button
                        type="button"
                        className={`content-tree-topic${topic.topic_id === topicId ? " is-active" : ""}`}
                        onClick={() => setTopicId(topic.topic_id)}
                      >
                        <span>{topic.title}</span>
                        {topic.has_content ? (
                          <span className="badge">{topic.manually_edited ? t("contentManual") : t("contentAI")}</span>
                        ) : null}
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        ))}
      </aside>

      <div className="content-editor">
        {topicId ? (
          <>
            <section className="panel">
              <header className="panel-header">
                <h3>{t("contentTopicEditor")}</h3>
                <Button variant="primary" onClick={() => void save()} disabled={busy !== null}>
                  {t("save")}
                </Button>
              </header>
              <div className="form-grid">
                <label className="field">
                  <span className="field-label">{t("contentTitle")}</span>
                  <input
                    value={draft.title}
                    onChange={(event) => setDraft({ ...draft, title: event.target.value })}
                  />
                </label>
                <label className="field">
                  <span className="field-label">{t("contentDepth")}</span>
                  <select
                    value={draft.depth}
                    onChange={(event) => setDraft({ ...draft, depth: event.target.value })}
                  >
                    {DEPTHS.map((option) => (
                      <option key={option} value={option}>
                        {t(`contentDepth_${option}`)}
                      </option>
                    ))}
                  </select>
                </label>
                <div className="field">
                  <span className="field-label">{t("contentStatus")}</span>
                  <span className="badge">{t(`contentStatus_${draft.status}`)}</span>
                </div>
              </div>
              <label className="field">
                <span className="field-label">{t("contentIntroduction")}</span>
                <textarea
                  rows={3}
                  value={draft.introduction}
                  onChange={(event) => setDraft({ ...draft, introduction: event.target.value })}
                />
              </label>
              <label className="field">
                <span className="field-label">{t("contentPrerequisites")}</span>
                <input
                  value={draft.prerequisites}
                  onChange={(event) => setDraft({ ...draft, prerequisites: event.target.value })}
                />
              </label>
              <label className="field">
                <span className="field-label">{t("contentKeyConcepts")}</span>
                <input
                  value={draft.keyConcepts}
                  onChange={(event) => setDraft({ ...draft, keyConcepts: event.target.value })}
                  placeholder={t("contentCommaSeparated")}
                />
              </label>
              <label className="field">
                <span className="field-label">{t("contentExplanation")}</span>
                <textarea
                  rows={6}
                  value={draft.detailedExplanation}
                  onChange={(event) =>
                    setDraft({ ...draft, detailedExplanation: event.target.value })
                  }
                />
              </label>
              <div className="form-grid">
                {(
                  [
                    ["procedures", "contentProcedures"],
                    ["commonMistakes", "contentCommonMistakes"],
                    ["bestPractices", "contentBestPractices"],
                    ["discussionQuestions", "contentDiscussionQuestions"],
                    ["keyTakeaways", "contentKeyTakeaways"],
                  ] as const
                ).map(([field, label]) => (
                  <label key={field} className="field">
                    <span className="field-label">{t(label)}</span>
                    <textarea
                      rows={3}
                      value={draft[field]}
                      onChange={(event) => setDraft({ ...draft, [field]: event.target.value })}
                      placeholder={t("contentOnePerLine")}
                    />
                  </label>
                ))}
              </div>
              <label className="field">
                <span className="field-label">{t("contentSummary")}</span>
                <textarea
                  rows={2}
                  value={draft.summary}
                  onChange={(event) => setDraft({ ...draft, summary: event.target.value })}
                />
              </label>
            </section>

            <section className="panel">
              <header className="panel-header">
                <h3>{t("contentSections")}</h3>
              </header>
              <ul className="content-list">
                {sections.map((section, index) => (
                  <li key={section.id} className="content-list-item">
                    <input
                      value={section.heading}
                      onChange={(event) =>
                        setSections((current) =>
                          current.map((item) =>
                            item.id === section.id
                              ? { ...item, heading: event.target.value }
                              : item,
                          ),
                        )
                      }
                      onBlur={(event) =>
                        void updateSection(section, { heading: event.target.value })
                      }
                    />
                    <textarea
                      rows={2}
                      value={section.body}
                      onChange={(event) =>
                        setSections((current) =>
                          current.map((item) =>
                            item.id === section.id ? { ...item, body: event.target.value } : item,
                          ),
                        )
                      }
                      onBlur={(event) => void updateSection(section, { body: event.target.value })}
                    />
                    <div className="ai-actions">
                      <Button
                        variant="ghost"
                        onClick={() => void moveSection(index, -1)}
                        disabled={index === 0}
                      >
                        ↑
                      </Button>
                      <Button
                        variant="ghost"
                        onClick={() => void moveSection(index, 1)}
                        disabled={index === sections.length - 1}
                      >
                        ↓
                      </Button>
                      <Button variant="ghost" onClick={() => void deleteSection(section)}>
                        {t("delete")}
                      </Button>
                    </div>
                  </li>
                ))}
                {sections.length === 0 ? (
                  <li className="setting-hint">{t("contentNoSections")}</li>
                ) : null}
              </ul>
              <div className="form-grid">
                <label className="field">
                  <span className="field-label">{t("contentHeading")}</span>
                  <input
                    value={sectionForm.heading}
                    onChange={(event) =>
                      setSectionForm({ ...sectionForm, heading: event.target.value })
                    }
                  />
                </label>
                <label className="field">
                  <span className="field-label">{t("contentBody")}</span>
                  <textarea
                    rows={2}
                    value={sectionForm.body}
                    onChange={(event) => setSectionForm({ ...sectionForm, body: event.target.value })}
                  />
                </label>
              </div>
              <Button
                variant="secondary"
                onClick={() => void addSection()}
                disabled={busy !== null}
              >
                {t("contentAddSection")}
              </Button>
            </section>

            <section className="panel">
              <header className="panel-header">
                <h3>{t("contentObjectives")}</h3>
              </header>
              {planObjectives.length > 0 ? (
                <div className="content-note">
                  <strong>{t("contentPlanObjectives")}</strong>
                  <ul>
                    {planObjectives.map((objective) => (
                      <li key={objective.id}>{objective.description}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
              <ul className="content-list">
                {objectives.map((objective) => (
                  <li key={objective.id} className="content-list-item">
                    <div>
                      <strong>{objective.description}</strong>
                      <p className="setting-hint">
                        {objective.bloom_level} · {objective.status}
                      </p>
                    </div>
                    <div className="ai-actions">
                      {objective.status !== "approved" ? (
                        <Button
                          variant="ghost"
                          onClick={() =>
                            void client
                              .updateContentObjective(objective.id, { status: "approved" })
                              .then(() => load(topicId))
                          }
                        >
                          {t("contentApprove")}
                        </Button>
                      ) : null}
                      <Button
                        variant="ghost"
                        onClick={() =>
                          void client
                            .deleteContentObjective(objective.id)
                            .then(() => load(topicId))
                        }
                      >
                        {t("delete")}
                      </Button>
                    </div>
                  </li>
                ))}
                {objectives.length === 0 ? (
                  <li className="setting-hint">{t("contentNoObjectives")}</li>
                ) : null}
              </ul>
              <div className="form-grid">
                <label className="field">
                  <span className="field-label">{t("contentObjectiveDescription")}</span>
                  <input
                    value={objectiveForm.description}
                    onChange={(event) =>
                      setObjectiveForm({ ...objectiveForm, description: event.target.value })
                    }
                  />
                </label>
                <label className="field">
                  <span className="field-label">{t("contentMeasurableAction")}</span>
                  <input
                    value={objectiveForm.measurable_action}
                    onChange={(event) =>
                      setObjectiveForm({ ...objectiveForm, measurable_action: event.target.value })
                    }
                  />
                </label>
                <label className="field">
                  <span className="field-label">{t("contentBloomLevel")}</span>
                  <select
                    value={objectiveForm.bloom_level}
                    onChange={(event) =>
                      setObjectiveForm({ ...objectiveForm, bloom_level: event.target.value })
                    }
                  >
                    {BLOOM.map((level) => (
                      <option key={level} value={level}>
                        {level}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <Button
                variant="secondary"
                onClick={() => void addObjective()}
                disabled={busy !== null}
              >
                {t("contentAddObjective")}
              </Button>
            </section>

            <section className="panel">
              <header className="panel-header">
                <h3>{t("contentExamples")}</h3>
              </header>
              <ul className="content-list">
                {examples.map((example) => (
                  <li key={example.id} className="content-list-item">
                    <div>
                      <strong>{example.title}</strong>
                      <p className="setting-hint">
                        <span className="badge">{t(`contentClassification_${example.classification}`)}</span>
                        {example.description ? ` · ${example.description}` : ""}
                      </p>
                    </div>
                    <Button
                      variant="ghost"
                      onClick={() =>
                        void client.deleteContentExample(example.id).then(() => load(topicId))
                      }
                    >
                      {t("delete")}
                    </Button>
                  </li>
                ))}
                {examples.length === 0 ? (
                  <li className="setting-hint">{t("contentNoExamples")}</li>
                ) : null}
              </ul>
              <div className="form-grid">
                <label className="field">
                  <span className="field-label">{t("contentTitle")}</span>
                  <input
                    value={exampleForm.title}
                    onChange={(event) => setExampleForm({ ...exampleForm, title: event.target.value })}
                  />
                </label>
                <label className="field">
                  <span className="field-label">{t("contentClassification")}</span>
                  <select
                    value={exampleForm.classification}
                    onChange={(event) =>
                      setExampleForm({ ...exampleForm, classification: event.target.value })
                    }
                  >
                    {CLASSIFICATIONS.map((option) => (
                      <option key={option} value={option}>
                        {t(`contentClassification_${option}`)}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <label className="field">
                <span className="field-label">{t("contentScenario")}</span>
                <textarea
                  rows={2}
                  value={exampleForm.scenario}
                  onChange={(event) => setExampleForm({ ...exampleForm, scenario: event.target.value })}
                />
              </label>
              <label className="field">
                <span className="field-label">{t("contentTasks")}</span>
                <textarea
                  rows={2}
                  value={exampleForm.tasks}
                  onChange={(event) => setExampleForm({ ...exampleForm, tasks: event.target.value })}
                  placeholder={t("contentOnePerLine")}
                />
              </label>
              <Button
                variant="secondary"
                onClick={() => void addExample()}
                disabled={busy !== null}
              >
                {t("contentAddExample")}
              </Button>
            </section>
          </>
        ) : (
          <div className="empty-state">{t("contentSelectTopic")}</div>
        )}
      </div>
    </div>
  );
}
