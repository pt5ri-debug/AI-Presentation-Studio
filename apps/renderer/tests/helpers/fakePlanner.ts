/**
 * In-memory training planner for renderer tests.
 *
 * Mirrors the FastAPI behaviour the UI depends on: derived time allocation,
 * validation levels, cascade deletes and confirm-on-children semantics.
 */

export interface PlannerState {
  plans: PlanRecord[];
}

interface PlanRecord {
  id: string;
  project_id: string;
  title: string;
  main_subject: string;
  description: string;
  target_audience: string;
  training_level: string;
  training_language: string;
  total_training_days: number;
  daily_training_hours: number;
  planned_total_minutes: number;
  prerequisites: string;
  expected_outcomes: string;
  status: string;
  revision: number;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
  days: DayRecord[];
}

interface DayRecord {
  id: string;
  plan_id: string;
  day_number: number;
  scheduled_date: string | null;
  start_time: string;
  end_time: string;
  objectives: string;
  summary: string;
  position: number;
  created_at: string;
  updated_at: string;
  sessions: SessionRecord[];
}

interface SessionRecord {
  id: string;
  day_id: string;
  title: string;
  description: string;
  start_time: string;
  end_time: string;
  session_type: string;
  trainer_notes: string;
  position: number;
  created_at: string;
  updated_at: string;
  topics: TopicRecord[];
  activities: unknown[];
}

interface TopicRecord {
  id: string;
  session_id: string;
  parent_id: string | null;
  title: string;
  description: string;
  position: number;
  estimated_minutes: number;
  is_flexible: boolean;
  difficulty: string;
  priority: string;
  prerequisites: string;
  trainer_notes: string;
  completion_status: string;
  created_at: string;
  updated_at: string;
  objectives: ObjectiveRecord[];
  children: TopicRecord[];
}

interface ObjectiveRecord {
  id: string;
  topic_id: string;
  description: string;
  measurable_outcome: string;
  bloom_level: string;
  assessment_method: string;
  priority: string;
  position: number;
  created_at: string;
  updated_at: string;
}

export interface PlannerRouteResult {
  status: number;
  payload?: unknown;
}

const now = () => new Date().toISOString();
const newId = () => Math.random().toString(16).slice(2).padEnd(32, "0").slice(0, 32);

export function createPlannerState(): PlannerState {
  return { plans: [] };
}

function minutesOf(start: string, end: string): number {
  const [sh, sm] = start.split(":").map(Number);
  const [eh, em] = end.split(":").map(Number);
  return Math.max((eh ?? 0) * 60 + (em ?? 0) - ((sh ?? 0) * 60 + (sm ?? 0)), 0);
}

function flatten(topics: TopicRecord[]): TopicRecord[] {
  return topics.flatMap((topic) => [topic, ...flatten(topic.children)]);
}

function decorate(plan: PlanRecord): unknown {
  let instructional = 0;
  let breaks = 0;
  let working = 0;
  const issues: Array<Record<string, unknown>> = [];
  const dayAllocations = plan.days.map((day) => {
    const workingMinutes = minutesOf(day.start_time, day.end_time);
    working += workingMinutes;
    let dayInstructional = 0;
    let dayBreaks = 0;
    if (!day.sessions.length) {
      issues.push({
        level: "warning",
        code: "empty_day",
        message: `Day ${day.day_number} has no sessions.`,
        path: `days.${day.day_number}`,
        target_type: "day",
        target_id: day.id,
      });
    }
    for (const session of day.sessions) {
      const minutes = minutesOf(session.start_time, session.end_time);
      if (session.session_type === "break") {
        dayBreaks += minutes;
      } else {
        dayInstructional += minutes;
      }
      if (!session.topics.length) {
        issues.push({
          level: "warning",
          code: "empty_session",
          message: `Session “${session.title}” has no topics.`,
          path: `sessions.${session.id}`,
          target_type: "session",
          target_id: session.id,
        });
      }
      for (const topic of flatten(session.topics)) {
        if (!topic.objectives.length) {
          issues.push({
            level: "warning",
            code: "missing_objective",
            message: `Topic “${topic.title}” has no learning objective.`,
            path: `topics.${topic.id}`,
            target_type: "topic",
            target_id: topic.id,
          });
        }
      }
    }
    instructional += dayInstructional;
    breaks += dayBreaks;
    const unallocated = workingMinutes - dayInstructional - dayBreaks;
    return {
      day_id: day.id,
      day_number: day.day_number,
      start_time: day.start_time,
      end_time: day.end_time,
      working_minutes: workingMinutes,
      instructional_minutes: dayInstructional,
      break_minutes: dayBreaks,
      unallocated_minutes: unallocated,
      overbooked_minutes: unallocated < 0 ? -unallocated : 0,
      utilization_percent: workingMinutes
        ? Math.round((dayInstructional / workingMinutes) * 1000) / 10
        : 0,
      conflicts: [],
    };
  });

  if (!plan.days.length) {
    issues.unshift({
      level: "error",
      code: "no_training_days",
      message: "The plan has no training days.",
      path: "days",
      target_type: "plan",
      target_id: null,
    });
  }

  const errors = issues.filter((issue) => issue.level === "error").length;
  const warnings = issues.filter((issue) => issue.level === "warning").length;

  return {
    ...plan,
    planned_total_minutes: instructional,
    allocation: {
      days: dayAllocations,
      total_working_minutes: working,
      instructional_minutes: instructional,
      break_minutes: breaks,
      unallocated_minutes: working - instructional - breaks,
      overbooked_minutes: Math.max(instructional + breaks - working, 0),
      utilization_percent: working ? Math.round((instructional / working) * 1000) / 10 : 0,
      planned_total_minutes: instructional,
      overbooked: instructional + breaks > working,
    },
    validation: {
      level: errors ? "error" : warnings ? "warning" : "valid",
      issues,
      error_count: errors,
      warning_count: warnings,
      checked_at: now(),
    },
  };
}

function findPlan(state: PlannerState, planId: string) {
  return state.plans.find((plan) => plan.id === planId);
}

function findDay(state: PlannerState, dayId: string) {
  for (const plan of state.plans) {
    const day = plan.days.find((item) => item.id === dayId);
    if (day) {
      return { plan, day };
    }
  }
  return null;
}

function findSession(state: PlannerState, sessionId: string) {
  for (const plan of state.plans) {
    for (const day of plan.days) {
      const session = day.sessions.find((item) => item.id === sessionId);
      if (session) {
        return { plan, day, session };
      }
    }
  }
  return null;
}

function findTopic(state: PlannerState, topicId: string) {
  for (const plan of state.plans) {
    for (const day of plan.days) {
      for (const session of day.sessions) {
        const stack = [...session.topics];
        while (stack.length) {
          const topic = stack.pop() as TopicRecord;
          if (topic.id === topicId) {
            return { plan, day, session, topic };
          }
          stack.push(...topic.children);
        }
      }
    }
  }
  return null;
}

function findObjective(state: PlannerState, objectiveId: string) {
  for (const plan of state.plans) {
    for (const day of plan.days) {
      for (const session of day.sessions) {
        for (const topic of flatten(session.topics)) {
          const objective = topic.objectives.find((item) => item.id === objectiveId);
          if (objective) {
            return { plan, topic, objective };
          }
        }
      }
    }
  }
  return null;
}

const notFound = (entity: string): PlannerRouteResult => ({
  status: 404,
  payload: { error: { code: "not_found", message: `${entity} not found.`, details: {} } },
});

const conflict = (message: string, details: Record<string, unknown>): PlannerRouteResult => ({
  status: 409,
  payload: { error: { code: "conflict", message, details } },
});

function touch(plan: PlanRecord) {
  plan.revision += 1;
  plan.updated_at = now();
}

export function handlePlannerRoute(
  state: PlannerState,
  method: string,
  pathname: string,
  search: URLSearchParams,
  body: string,
): PlannerRouteResult | null {
  const parse = () => (body ? (JSON.parse(body) as Record<string, unknown>) : {});

  let match = pathname.match(/^\/api\/v1\/projects\/([^/]+)\/plans$/);
  if (match) {
    const projectId = match[1] as string;
    if (method === "GET") {
      const includeArchived = search.get("include_archived") === "true";
      const items = state.plans
        .filter((plan) => plan.project_id === projectId)
        .filter((plan) => includeArchived || !plan.archived_at)
        .map((plan) => ({
          ...plan,
          day_count: plan.days.length,
          session_count: plan.days.reduce((sum, day) => sum + day.sessions.length, 0),
        }));
      return { status: 200, payload: { items, total: items.length } };
    }
    if (method === "POST") {
      const payload = parse();
      const timestamp = now();
      const plan: PlanRecord = {
        id: newId(),
        project_id: projectId,
        title: String(payload.title ?? "Untitled plan"),
        main_subject: String(payload.main_subject ?? ""),
        description: String(payload.description ?? ""),
        target_audience: String(payload.target_audience ?? ""),
        training_level: String(payload.training_level ?? "intermediate"),
        training_language: String(payload.training_language ?? "en"),
        total_training_days: Number(payload.total_training_days ?? 1),
        daily_training_hours: Number(payload.daily_training_hours ?? 6),
        planned_total_minutes: 0,
        prerequisites: "",
        expected_outcomes: "",
        status: "draft",
        revision: 1,
        archived_at: null,
        created_at: timestamp,
        updated_at: timestamp,
        days: [],
      };
      state.plans.unshift(plan);
      return { status: 201, payload: decorate(plan) };
    }
    return null;
  }

  match = pathname.match(/^\/api\/v1\/plans\/([^/]+)(\/[a-z-]+)?$/);
  if (match) {
    const plan = findPlan(state, match[1] as string);
    if (!plan) {
      return notFound("Training plan");
    }
    const action = match[2];

    if (!action && method === "GET") {
      return { status: 200, payload: decorate(plan) };
    }
    if (!action && method === "PUT") {
      const payload = parse();
      Object.assign(plan, payload);
      touch(plan);
      return { status: 200, payload: decorate(plan) };
    }
    if (!action && method === "DELETE") {
      state.plans.splice(state.plans.indexOf(plan), 1);
      return { status: 204 };
    }
    if (action === "/approve" && method === "POST") {
      const decorated = decorate(plan) as { validation: { error_count: number } };
      if (decorated.validation.error_count) {
        return conflict("The plan cannot be approved while validation errors remain.", {
          error_count: decorated.validation.error_count,
          requires_confirmation: false,
        });
      }
      plan.status = "approved";
      touch(plan);
      return { status: 200, payload: decorate(plan) };
    }
    if (action === "/days" && method === "POST") {
      const payload = parse();
      const day: DayRecord = {
        id: newId(),
        plan_id: plan.id,
        day_number: plan.days.length + 1,
        scheduled_date: null,
        start_time: String(payload.start_time ?? "09:00"),
        end_time: String(payload.end_time ?? "17:00"),
        objectives: String(payload.objectives ?? ""),
        summary: String(payload.summary ?? ""),
        position: plan.days.length,
        created_at: now(),
        updated_at: now(),
        sessions: [],
      };
      plan.days.push(day);
      touch(plan);
      return { status: 201, payload: decorate(plan) };
    }
    return null;
  }

  match = pathname.match(/^\/api\/v1\/days\/([^/]+)(\/sessions)?$/);
  if (match) {
    const found = findDay(state, match[1] as string);
    if (!found) {
      return notFound("Training day");
    }
    const { plan, day } = found;
    if (!match[2] && method === "PUT") {
      Object.assign(day, parse());
      day.updated_at = now();
      touch(plan);
      return { status: 200, payload: decorate(plan) };
    }
    if (!match[2] && method === "DELETE") {
      if (day.sessions.length && search.get("confirm") !== "true") {
        return conflict("This training day still contains sessions.", {
          session_count: day.sessions.length,
          requires_confirmation: true,
        });
      }
      plan.days.splice(plan.days.indexOf(day), 1);
      plan.days.forEach((item, index) => {
        item.position = index;
        item.day_number = index + 1;
      });
      touch(plan);
      return { status: 200, payload: decorate(plan) };
    }
    if (match[2] === "/sessions" && method === "POST") {
      const payload = parse();
      const session: SessionRecord = {
        id: newId(),
        day_id: day.id,
        title: String(payload.title ?? "Session"),
        description: String(payload.description ?? ""),
        start_time: String(payload.start_time ?? "09:00"),
        end_time: String(payload.end_time ?? "10:00"),
        session_type: String(payload.session_type ?? "lecture"),
        trainer_notes: String(payload.trainer_notes ?? ""),
        position: day.sessions.length,
        created_at: now(),
        updated_at: now(),
        topics: [],
        activities: [],
      };
      day.sessions.push(session);
      touch(plan);
      return { status: 201, payload: decorate(plan) };
    }
    return null;
  }

  match = pathname.match(/^\/api\/v1\/sessions\/([^/]+)(\/topics)?$/);
  if (match) {
    const found = findSession(state, match[1] as string);
    if (!found) {
      return notFound("Training session");
    }
    const { plan, session } = found;
    if (!match[2] && method === "PUT") {
      Object.assign(session, parse());
      session.updated_at = now();
      touch(plan);
      return { status: 200, payload: decorate(plan) };
    }
    if (!match[2] && method === "DELETE") {
      const count = flatten(session.topics).length;
      if (count && search.get("confirm") !== "true") {
        return conflict("This session still contains topics.", {
          topic_count: count,
          requires_confirmation: true,
        });
      }
      const day = plan.days.find((item) => item.id === session.day_id) as DayRecord;
      day.sessions.splice(day.sessions.indexOf(session), 1);
      touch(plan);
      return { status: 200, payload: decorate(plan) };
    }
    if (match[2] === "/topics" && method === "POST") {
      const payload = parse();
      const topic: TopicRecord = {
        id: newId(),
        session_id: session.id,
        parent_id: (payload.parent_id as string | null) ?? null,
        title: String(payload.title ?? "Topic"),
        description: String(payload.description ?? ""),
        position: 0,
        estimated_minutes: Number(payload.estimated_minutes ?? 30),
        is_flexible: Boolean(payload.is_flexible ?? false),
        difficulty: String(payload.difficulty ?? "intermediate"),
        priority: String(payload.priority ?? "normal"),
        prerequisites: String(payload.prerequisites ?? ""),
        trainer_notes: String(payload.trainer_notes ?? ""),
        completion_status: String(payload.completion_status ?? "not_started"),
        created_at: now(),
        updated_at: now(),
        objectives: [],
        children: [],
      };
      if (topic.parent_id) {
        const parent = flatten(session.topics).find((item) => item.id === topic.parent_id);
        if (!parent) {
          return notFound("Parent topic");
        }
        topic.position = parent.children.length;
        parent.children.push(topic);
      } else {
        topic.position = session.topics.length;
        session.topics.push(topic);
      }
      touch(plan);
      return { status: 201, payload: decorate(plan) };
    }
    return null;
  }

  match = pathname.match(/^\/api\/v1\/topics\/([^/]+)(\/objectives)?$/);
  if (match) {
    const found = findTopic(state, match[1] as string);
    if (!found) {
      return notFound("Topic");
    }
    const { plan, topic } = found;
    if (!match[2] && method === "PUT") {
      Object.assign(topic, parse());
      topic.updated_at = now();
      touch(plan);
      return { status: 200, payload: decorate(plan) };
    }
    if (!match[2] && method === "DELETE") {
      if (topic.children.length && search.get("confirm") !== "true") {
        return conflict("This topic still has subtopics or objectives.", {
          child_topic_count: topic.children.length,
          objective_count: topic.objectives.length,
          requires_confirmation: true,
        });
      }
      const { session } = found;
      const remove = (list: TopicRecord[]): boolean => {
        const index = list.findIndex((item) => item.id === topic.id);
        if (index !== -1) {
          list.splice(index, 1);
          return true;
        }
        for (const child of list) {
          if (remove(child.children)) {
            return true;
          }
        }
        return false;
      };
      remove(session.topics);
      touch(plan);
      return { status: 200, payload: decorate(plan) };
    }
    if (match[2] === "/objectives" && method === "POST") {
      const payload = parse();
      const objective: ObjectiveRecord = {
        id: newId(),
        topic_id: topic.id,
        description: String(payload.description ?? ""),
        measurable_outcome: String(payload.measurable_outcome ?? ""),
        bloom_level: String(payload.bloom_level ?? "understand"),
        assessment_method: String(payload.assessment_method ?? ""),
        priority: String(payload.priority ?? "normal"),
        position: topic.objectives.length,
        created_at: now(),
        updated_at: now(),
      };
      topic.objectives.push(objective);
      touch(plan);
      return { status: 201, payload: decorate(plan) };
    }
    return null;
  }

  match = pathname.match(/^\/api\/v1\/objectives\/([^/]+)$/);
  if (match) {
    const found = findObjective(state, match[1] as string);
    if (!found) {
      return notFound("Learning objective");
    }
    const { plan, topic, objective } = found;
    if (method === "PUT") {
      Object.assign(objective, parse());
      objective.updated_at = now();
      touch(plan);
      return { status: 200, payload: decorate(plan) };
    }
    if (method === "DELETE") {
      topic.objectives.splice(topic.objectives.indexOf(objective), 1);
      touch(plan);
      return { status: 200, payload: decorate(plan) };
    }
    return null;
  }

  return null;
}
