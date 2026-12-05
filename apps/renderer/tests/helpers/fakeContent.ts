/**
 * In-memory content engine for renderer tests.
 *
 * Mirrors the parts of the Phase 4 API the UI calls: package creation from an
 * approved plan, the package tree, topic content editing, validation and the
 * empty collections the other tabs load.
 */

import type { PlannerState } from "./fakePlanner";

interface TopicRecord {
  id: string;
  session_id: string;
  parent_id: string | null;
  title: string;
  estimated_minutes: number;
}

interface SessionRecord {
  id: string;
  title: string;
  start_time: string;
  end_time: string;
  session_type: string;
  topics: TopicRecord[];
}

interface DayRecord {
  id: string;
  day_number: number;
  start_time: string;
  end_time: string;
  sessions: SessionRecord[];
}

interface PlanRecord {
  id: string;
  project_id: string;
  title: string;
  description: string;
  target_audience: string;
  training_level: string;
  training_language: string;
  status: string;
  days: DayRecord[];
}

interface TopicContentRecord {
  id: string;
  package_id: string;
  topic_id: string;
  title: string;
  introduction: string;
  prerequisites: string;
  key_concepts: string[];
  detailed_explanation: string;
  procedures: string[];
  common_mistakes: string[];
  best_practices: string[];
  discussion_questions: string[];
  key_takeaways: string[];
  summary: string;
  depth: string;
  status: string;
  origin: string;
  manually_edited: boolean;
  version: number;
  sections: Array<Record<string, unknown>>;
}

interface PackageRecord {
  id: string;
  project_id: string;
  plan_id: string;
  title: string;
  description: string;
  language: string;
  training_level: string;
  target_audience: string;
  content_depth: string;
  status: string;
  approval_status: string;
  current_version: number;
  last_generated_at: string | null;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
  contents: Record<string, TopicContentRecord>;
}

export interface ContentState {
  packages: PackageRecord[];
}

export function createContentState(): ContentState {
  return { packages: [] };
}

const now = () => new Date().toISOString();
const uid = () => Math.random().toString(16).slice(2, 10).padEnd(32, "0").slice(0, 32);

type Json = Record<string, unknown>;

function topicSummary(topic: TopicRecord, content: TopicContentRecord | undefined) {
  return {
    topic_id: topic.id,
    title: topic.title,
    depth: content?.depth ?? "comprehensive",
    has_content: Boolean(content),
    manually_edited: content?.manually_edited ?? false,
    objective_count: 0,
    example_count: 0,
  };
}

function buildDetail(state: ContentState, packageId: string, planner: PlannerState) {
  const pkg = state.packages.find((item) => item.id === packageId);
  if (!pkg) {
    return null;
  }
  const plan = (planner.plans as unknown as PlanRecord[]).find((item) => item.id === pkg.plan_id);
  const days = (plan?.days ?? []).map((day) => ({
    id: day.id,
    day_number: day.day_number,
    start_time: day.start_time,
    end_time: day.end_time,
    sessions: day.sessions.map((session) => {
      const topics = session.topics.map((topic) => topicSummary(topic, pkg.contents[topic.id]));
      return {
        id: session.id,
        day_id: day.id,
        day_number: day.day_number,
        title: session.title,
        session_type: session.session_type,
        duration_minutes: 90,
        topics,
        has_trainer_guide: false,
        has_learner_material: false,
        activity_count: 0,
        activity_minutes: 0,
        question_count: 0,
        overallocated_minutes: 0,
      };
    }),
  }));
  const topics = days.flatMap((day) => day.sessions.flatMap((session) => session.topics));
  return {
    ...pkg,
    days,
    counts: {
      topics_total: topics.length,
      topics_with_content: topics.filter((topic) => topic.has_content).length,
      examples: 0,
      activities: 0,
      questions: 0,
      references: 0,
      trainer_guides: 0,
      learner_materials: 0,
      errors: 0,
      warnings: 0,
    },
  };
}

function emptyContent(packageId: string, topic: TopicRecord, fields: Json): TopicContentRecord {
  return {
    id: uid(),
    package_id: packageId,
    topic_id: topic.id,
    title: (fields.title as string) ?? topic.title,
    introduction: (fields.introduction as string) ?? "",
    prerequisites: (fields.prerequisites as string) ?? "",
    key_concepts: (fields.key_concepts as string[]) ?? [],
    detailed_explanation: (fields.detailed_explanation as string) ?? "",
    procedures: (fields.procedures as string[]) ?? [],
    common_mistakes: (fields.common_mistakes as string[]) ?? [],
    best_practices: (fields.best_practices as string[]) ?? [],
    discussion_questions: (fields.discussion_questions as string[]) ?? [],
    key_takeaways: (fields.key_takeaways as string[]) ?? [],
    summary: (fields.summary as string) ?? "",
    depth: (fields.depth as string) ?? "comprehensive",
    status: "edited",
    origin: "manual",
    manually_edited: true,
    version: 1,
    sections: [],
  };
}

export function handleContentRoute(
  state: ContentState,
  planner: PlannerState,
  method: string,
  path: string,
  search: URLSearchParams,
  body: string,
): { status: number; payload?: unknown } | null {
  const json = (): Json => (body ? (JSON.parse(body) as Json) : {});
  const notFound = (message: string) => ({
    status: 404,
    payload: { error: { code: "not_found", message } },
  });

  if (path === "/api/v1/content/packages" && method === "GET") {
    const projectId = search.get("project_id");
    const includeArchived = search.get("include_archived") === "true";
    const items = state.packages
      .filter((pkg) => (projectId ? pkg.project_id === projectId : true))
      .filter((pkg) => (includeArchived ? true : pkg.status !== "archived"))
      .map(({ contents: _contents, ...rest }) => rest);
    return { status: 200, payload: { items, total: items.length } };
  }

  if (path === "/api/v1/content/packages" && method === "POST") {
    const planId = json().plan_id as string;
    const plan = (planner.plans as unknown as PlanRecord[]).find((item) => item.id === planId);
    if (!plan) {
      return notFound("Training plan not found.");
    }
    if (state.packages.some((pkg) => pkg.plan_id === planId)) {
      return {
        status: 409,
        payload: { error: { code: "conflict", message: "This plan already has a package." } },
      };
    }
    const created: PackageRecord = {
      id: uid(),
      project_id: plan.project_id,
      plan_id: plan.id,
      title: plan.title,
      description: plan.description,
      language: plan.training_language,
      training_level: plan.training_level,
      target_audience: plan.target_audience,
      content_depth: "comprehensive",
      status: "draft",
      approval_status: "pending",
      current_version: 2,
      last_generated_at: null,
      archived_at: null,
      created_at: now(),
      updated_at: now(),
      contents: {},
    };
    state.packages.push(created);
    return { status: 201, payload: buildDetail(state, created.id, planner) };
  }

  const packageMatch = path.match(/^\/api\/v1\/content\/packages\/([^/]+)(\/.*)?$/);
  if (packageMatch) {
    const packageId = packageMatch[1] as string;
    const suffix = packageMatch[2] ?? "";
    const pkg = state.packages.find((item) => item.id === packageId);
    if (!pkg) {
      return notFound("Content package not found.");
    }

    if (suffix === "" && method === "GET") {
      return { status: 200, payload: buildDetail(state, packageId, planner) };
    }
    if (suffix === "" && method === "PUT") {
      Object.assign(pkg, json(), { updated_at: now() });
      return { status: 200, payload: buildDetail(state, packageId, planner) };
    }
    if (suffix === "/topics" && method === "GET") {
      return { status: 200, payload: Object.values(pkg.contents) };
    }
    const topicMatch = suffix.match(/^\/topics\/([^/]+)$/);
    if (topicMatch) {
      const topicId = topicMatch[1] as string;
      if (method === "GET") {
        const content = pkg.contents[topicId];
        return content ? { status: 200, payload: content } : notFound("No content for this topic.");
      }
      if (method === "PUT") {
        const topic = (planner.plans as unknown as PlanRecord[])
          .flatMap((plan) => plan.days ?? [])
          .flatMap((day) => day.sessions ?? [])
          .flatMap((session) => session.topics ?? [])
          .find((item) => item.id === topicId);
        if (!topic) {
          return notFound("The topic is not part of this training plan.");
        }
        const fields = json();
        const existing = pkg.contents[topicId];
        if (existing) {
          Object.assign(existing, fields, {
            origin: "manual",
            status: "edited",
            manually_edited: true,
            version: existing.version + 1,
          });
          return { status: 200, payload: existing };
        }
        const created = emptyContent(packageId, topic, fields);
        pkg.contents[topicId] = created;
        return { status: 200, payload: created };
      }
    }
    if (suffix === "/objectives" && method === "GET") {
      return { status: 200, payload: [] };
    }
    if (suffix === "/objectives/comparison" && method === "GET") {
      return { status: 200, payload: { topic_id: search.get("topic_id"), existing: [], proposed: [] } };
    }
    if (suffix === "/examples" && method === "GET") {
      return { status: 200, payload: [] };
    }
    if (suffix === "/activities" && method === "GET") {
      return { status: 200, payload: [] };
    }
    if (suffix === "/questions" && method === "GET") {
      return { status: 200, payload: { items: [], total: 0 } };
    }
    if (suffix === "/trainer-guides" && method === "GET") {
      return { status: 200, payload: [] };
    }
    if (suffix === "/learner-materials" && method === "GET") {
      return { status: 200, payload: [] };
    }
    if (suffix === "/references" && method === "GET") {
      return { status: 200, payload: { items: [], total: 0, unverified_count: 0 } };
    }
    if (suffix === "/versions" && method === "GET") {
      return { status: 200, payload: { items: [], total: 0 } };
    }
    if (suffix === "/comments" && method === "GET") {
      return { status: 200, payload: [] };
    }
    if (suffix === "/approvals" && method === "GET") {
      return { status: 200, payload: [] };
    }
    if (suffix === "/jobs" && method === "GET") {
      return { status: 200, payload: [] };
    }
    if (suffix === "/validate" && method === "POST") {
      const detail = buildDetail(state, packageId, planner);
      const missing = (detail?.counts.topics_with_content ?? 0) === 0;
      return {
        status: 200,
        payload: {
          package_id: packageId,
          run_id: uid(),
          level: missing ? "warning" : "valid",
          error_count: 0,
          warning_count: missing ? 1 : 0,
          blocking: false,
          findings: missing
            ? [
                {
                  id: uid(),
                  package_id: packageId,
                  run_id: uid(),
                  level: "warning",
                  code: "topic_content_missing",
                  message: "A topic has no content.",
                  reason: "Trainers need content for every topic.",
                  suggestion: "Generate or write the topic content.",
                  target_type: "topic",
                  target_id: null,
                  resolved: false,
                  resolved_at: null,
                  created_at: now(),
                },
              ]
            : [],
          created_at: now(),
        },
      };
    }
    if (suffix === "/quality" && method === "GET") {
      return {
        status: 200,
        payload: {
          package_id: packageId,
          run_id: null,
          level: "not_run",
          error_count: 0,
          warning_count: 0,
          blocking: false,
          findings: [],
          created_at: now(),
        },
      };
    }
    const guideMatch = suffix.match(/^\/sessions\/([^/]+)\/(trainer-guide|learner-material)$/);
    if (guideMatch && method === "GET") {
      return notFound("Nothing saved for this session yet.");
    }
  }

  return null;
}
