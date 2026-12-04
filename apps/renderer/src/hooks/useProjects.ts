import { useCallback, useEffect, useRef, useState } from "react";
import type { Project } from "@aps/contracts";

import { ApiClient, type ProjectSort } from "../api/client";
import type { BackendState } from "../components/ui/StatusPill";

export interface ProjectListState {
  items: Project[];
  total: number;
  loading: boolean;
  error: string | null;
}

const initialState: ProjectListState = { items: [], total: 0, loading: true, error: null };

export interface ProjectListOptions {
  search?: string;
  sort?: ProjectSort;
  limit?: number;
}

/** Loads one page of projects and refetches whenever the query changes. */
export function useProjectList(client: ApiClient, options: ProjectListOptions = {}) {
  const { search = "", sort = "updated", limit = 50 } = options;
  const [state, setState] = useState<ProjectListState>(initialState);
  const requestId = useRef(0);

  const reload = useCallback(async () => {
    const id = ++requestId.current;
    setState((current) => ({ ...current, loading: true, error: null }));
    try {
      const list = await client.listProjects({ search, sort, limit });
      if (id === requestId.current) {
        setState({ items: list.items, total: list.total, loading: false, error: null });
      }
    } catch (error) {
      if (id === requestId.current) {
        setState((current) => ({
          ...current,
          loading: false,
          error: error instanceof Error ? error.message : String(error),
        }));
      }
    }
  }, [client, search, sort, limit]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { ...state, reload };
}

export function useRecentProjects(client: ApiClient, limit = 5) {
  const [state, setState] = useState<ProjectListState>({ ...initialState, loading: true });

  const reload = useCallback(async () => {
    setState((current) => ({ ...current, loading: true, error: null }));
    try {
      const list = await client.listProjects({ sort: "recent", limit });
      setState({ items: list.items, total: list.total, loading: false, error: null });
    } catch (error) {
      setState((current) => ({
        ...current,
        loading: false,
        error: error instanceof Error ? error.message : String(error),
      }));
    }
  }, [client, limit]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { ...state, reload };
}

export function useBackendHealth(client: ApiClient) {
  const [status, setStatus] = useState<BackendState>({ kind: "checking" });
  const [schema, setSchema] = useState<string[]>([]);

  const refresh = useCallback(async () => {
    setStatus({ kind: "checking" });
    try {
      const health = await client.health();
      setSchema(health.migrations);
      setStatus({ kind: "online", version: health.version });
    } catch (error) {
      setStatus({
        kind: "offline",
        message: error instanceof Error ? error.message : String(error),
      });
    }
  }, [client]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { status, schema, refresh };
}

/** Debounce a rapidly changing value (search input). */
export function useDebouncedValue<T>(value: T, delayMs = 250): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(timer);
  }, [value, delayMs]);
  return debounced;
}
