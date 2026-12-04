import type { TrainingPlanDetail } from "@aps/contracts";

export type PlanDetail = TrainingPlanDetail;
export type PlanDay = NonNullable<TrainingPlanDetail["days"]>[number];
export type PlanSession = NonNullable<PlanDay["sessions"]>[number];
export type PlanTopic = NonNullable<PlanSession["topics"]>[number];
export type PlanObjective = NonNullable<PlanTopic["objectives"]>[number];
export type PlanIssue = NonNullable<TrainingPlanDetail["validation"]["issues"]>[number];

export function sessionMinutes(start?: string, end?: string): number {
  if (!start || !end) {
    return 0;
  }
  const parts = (value: string): [number, number] => {
    const [hours, minutes] = value.split(":");
    return [Number(hours ?? 0) || 0, Number(minutes ?? 0) || 0];
  };
  const [sh, sm] = parts(start);
  const [eh, em] = parts(end);
  return Math.max(eh * 60 + em - (sh * 60 + sm), 0);
}

export function flattenTopics(topics: PlanTopic[]): PlanTopic[] {
  const flattened: PlanTopic[] = [];
  for (const topic of topics) {
    flattened.push(topic);
    flattened.push(...flattenTopics(topic.children ?? []));
  }
  return flattened;
}
