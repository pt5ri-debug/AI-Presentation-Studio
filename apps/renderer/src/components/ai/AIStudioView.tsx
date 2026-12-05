import { useCallback, useEffect, useState } from "react";
import type {
  AIModel,
  AIProvider,
  AISettings,
  AITask,
  ConsentRecord,
  OllamaStatus,
  UsageReport,
} from "@aps/contracts";

import { ApiError, type ApiClient } from "../../api/client";
import { translate, type Locale } from "../../i18n";
import { Button } from "../ui/Button";

export interface AIStudioViewProps {
  client: ApiClient;
  locale: Locale;
  onNotify: (tone: "success" | "error", message: string) => void;
}

interface Loaded {
  providers: AIProvider[];
  settings: AISettings | null;
  consent: ConsentRecord[];
  usage: UsageReport | null;
  models: AIModel[];
  tasks: AITask[];
}

const EMPTY: Loaded = {
  providers: [],
  settings: null,
  consent: [],
  usage: null,
  models: [],
  tasks: [],
};

const MODES = ["local_only", "hybrid", "cloud_only", "manual"] as const;

export function AIStudioView({ client, locale, onNotify }: AIStudioViewProps) {
  const t = useCallback(
    (key: string, values?: Record<string, string | number>) => translate(locale, key, values),
    [locale],
  );
  const [data, setData] = useState<Loaded>(EMPTY);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [ollama, setOllama] = useState<OllamaStatus | null>(null);
  const [providerForm, setProviderForm] = useState({
    label: "",
    baseUrl: "",
    model: "",
    apiKey: "",
  });

  const describe = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError) {
        return err.isNetworkError ? t("networkError") : err.message;
      }
      return err instanceof Error ? err.message : t("aiLoadFailed");
    },
    [t],
  );

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [providers, settings, consent, usage, models, tasks] = await Promise.all([
        client.listAIProviders(),
        client.getAISettings(),
        client.listAIConsent(),
        client.aiUsage(20),
        client.listAIModels(),
        client.listAITasks({ limit: 10 }),
      ]);
      setData({
        providers: providers.items,
        settings,
        consent: consent.items,
        usage,
        models: models.items,
        tasks: tasks.items,
      });
    } catch (err) {
      setError(describe(err));
    } finally {
      setLoading(false);
    }
  }, [client, describe]);

  useEffect(() => {
    void load();
  }, [load]);

  const checkOllama = useCallback(async () => {
    setBusy("ollama");
    try {
      const status = await client.ollamaStatus();
      setOllama(status);
      if (!status.reachable) {
        onNotify("error", status.message ?? t("aiOllamaOffline"));
      }
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(null);
    }
  }, [client, describe, onNotify, t]);

  const refreshModels = useCallback(async () => {
    setBusy("models");
    try {
      const models = await client.refreshOllamaModels();
      setData((current) => ({ ...current, models: models.items }));
      onNotify("success", t("aiModelsRefreshed", { count: models.items.length }));
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(null);
    }
  }, [client, describe, onNotify, t]);

  const testProvider = useCallback(
    async (provider: AIProvider) => {
      setBusy(provider.id);
      try {
        const result = await client.testAIProvider(provider.id);
        if (result.ok) {
          onNotify("success", t("aiProviderReady", { name: provider.label }));
        } else {
          onNotify("error", result.message ?? t("aiProviderUnavailable"));
        }
        await load();
      } catch (err) {
        onNotify("error", describe(err));
      } finally {
        setBusy(null);
      }
    },
    [client, describe, load, onNotify, t],
  );

  const saveSettings = useCallback(
    async (patch: Record<string, unknown>) => {
      setBusy("settings");
      try {
        const settings = await client.updateAISettings(patch);
        setData((current) => ({ ...current, settings }));
        onNotify("success", t("aiSettingsSaved"));
      } catch (err) {
        onNotify("error", describe(err));
      } finally {
        setBusy(null);
      }
    },
    [client, describe, onNotify, t],
  );

  const addProvider = useCallback(async () => {
    setBusy("provider");
    try {
      await client.createAIProvider({
        kind: "openai",
        label: providerForm.label,
        base_url: providerForm.baseUrl || undefined,
        default_model: providerForm.model || undefined,
        api_key: providerForm.apiKey || undefined,
      });
      setProviderForm({ label: "", baseUrl: "", model: "", apiKey: "" });
      onNotify("success", t("aiProviderAdded"));
      await load();
    } catch (err) {
      onNotify("error", describe(err));
    } finally {
      setBusy(null);
    }
  }, [client, describe, load, onNotify, providerForm, t]);

  const revokeConsent = useCallback(
    async (record: ConsentRecord) => {
      setBusy(record.id);
      try {
        await client.revokeAIConsent(record.id);
        onNotify("success", t("aiConsentRevoked"));
        await load();
      } catch (err) {
        onNotify("error", describe(err));
      } finally {
        setBusy(null);
      }
    },
    [client, describe, load, onNotify, t],
  );

  const settings = data.settings;
  const usage = data.usage;
  const activeConsent = data.consent.filter((record) => record.granted);

  return (
    <section className="view ai-view" data-testid="ai-view">
      <header className="view-header">
        <div>
          <h2>{t("aiTitle")}</h2>
          <p className="view-subtitle">{t("aiSubtitle")}</p>
        </div>
        <Button variant="ghost" onClick={() => void load()} disabled={loading}>
          {t("refresh")}
        </Button>
      </header>

      {error ? (
        <div className="banner banner-error" role="alert">
          <div>
            <strong>{t("aiLoadFailed")}</strong>
            <p className="banner-detail">{error}</p>
          </div>
          <Button variant="ghost" onClick={() => void load()}>
            {t("retry")}
          </Button>
        </div>
      ) : null}

      <section className="panel" aria-labelledby="ai-local-heading">
        <header className="panel-header">
          <h3 id="ai-local-heading">{t("aiLocalSection")}</h3>
        </header>
        <p className="setting-hint">{t("aiLocalHint")}</p>
        <div className="setting-row">
          <span className="setting-label">{t("aiLocalEngine")}</span>
          <span className="status-text" data-testid="ollama-state">
            {ollama === null
              ? t("aiLocalUnchecked")
              : ollama.reachable
                ? t("aiLocalOnline", {
                    models: ollama.model_count ?? 0,
                    version: ollama.version ?? "—",
                  })
                : t("aiLocalOffline")}
          </span>
        </div>
        {ollama?.message && !ollama.reachable ? (
          <p className="setting-hint">{ollama.message}</p>
        ) : null}
        <div className="ai-actions">
          <Button variant="secondary" onClick={() => void checkOllama()} disabled={busy !== null}>
            {t("aiCheckLocal")}
          </Button>
          <Button variant="secondary" onClick={() => void refreshModels()} disabled={busy !== null}>
            {t("aiRefreshModels")}
          </Button>
        </div>
        <p className="setting-hint">
          {t("aiModelCount", { count: data.models.length })}
          {data.models.length > 0
            ? `: ${data.models
                .slice(0, 6)
                .map((model) => model.name)
                .join(", ")}`
            : ""}
        </p>
      </section>

      <section className="panel" aria-labelledby="ai-provider-heading">
        <header className="panel-header">
          <h3 id="ai-provider-heading">{t("aiProvidersSection")}</h3>
        </header>
        <ul className="ai-list" data-testid="provider-list">
          {data.providers.map((provider) => (
            <li key={provider.id} className="ai-list-item">
              <div>
                <strong>{provider.label}</strong>
                <p className="setting-hint">
                  {provider.kind}
                  {provider.base_url ? ` · ${provider.base_url}` : ""}
                  {provider.has_credential ? ` · ${t("aiKeyStored")}` : ""}
                </p>
              </div>
              <div className="ai-actions">
                <span className="status-text">
                  {provider.enabled ? t("aiProviderEnabled") : t("aiProviderDisabled")}
                </span>
                <Button
                  variant="ghost"
                  onClick={() => void testProvider(provider)}
                  disabled={busy !== null}
                >
                  {t("aiTestProvider")}
                </Button>
              </div>
            </li>
          ))}
          {data.providers.length === 0 && !loading ? (
            <li className="setting-hint">{t("aiNoProviders")}</li>
          ) : null}
        </ul>

        <form
          className="ai-form"
          onSubmit={(event) => {
            event.preventDefault();
            void addProvider();
          }}
        >
          <h4>{t("aiAddCloudProvider")}</h4>
          <div className="ai-form-grid">
            <label className="field">
              <span className="field-label">{t("aiProviderName")}</span>
              <input
                value={providerForm.label}
                onChange={(event) =>
                  setProviderForm((current) => ({ ...current, label: event.target.value }))
                }
                required
                maxLength={80}
              />
            </label>
            <label className="field">
              <span className="field-label">{t("aiBaseUrl")}</span>
              <input
                value={providerForm.baseUrl}
                onChange={(event) =>
                  setProviderForm((current) => ({ ...current, baseUrl: event.target.value }))
                }
                placeholder="https://api.openai.com/v1"
                inputMode="url"
              />
            </label>
            <label className="field">
              <span className="field-label">{t("aiDefaultModel")}</span>
              <input
                value={providerForm.model}
                onChange={(event) =>
                  setProviderForm((current) => ({ ...current, model: event.target.value }))
                }
                placeholder="gpt-4o-mini"
              />
            </label>
            <label className="field">
              <span className="field-label">{t("aiApiKey")}</span>
              <input
                type="password"
                value={providerForm.apiKey}
                onChange={(event) =>
                  setProviderForm((current) => ({ ...current, apiKey: event.target.value }))
                }
                autoComplete="off"
              />
            </label>
          </div>
          <p className="setting-hint">{t("aiApiKeyHint")}</p>
          <Button type="submit" variant="primary" disabled={busy !== null || !providerForm.label}>
            {t("aiAddProvider")}
          </Button>
        </form>
      </section>

      <section className="panel" aria-labelledby="ai-mode-heading">
        <header className="panel-header">
          <h3 id="ai-mode-heading">{t("aiModeSection")}</h3>
        </header>
        <div className="setting-row">
          <span className="setting-label">{t("aiMode")}</span>
          <div className="segmented" role="radiogroup" aria-label={t("aiMode")}>
            {MODES.map((mode) => (
              <button
                key={mode}
                type="button"
                role="radio"
                aria-checked={settings?.mode === mode}
                className={settings?.mode === mode ? "is-active" : undefined}
                onClick={() => void saveSettings({ mode })}
                disabled={busy !== null}
              >
                {t(`aiMode_${mode}`)}
              </button>
            ))}
          </div>
        </div>
        <div className="setting-row">
          <div>
            <span className="setting-label">{t("aiAllowFallback")}</span>
            <p className="setting-hint">{t("aiAllowFallbackHint")}</p>
          </div>
          <input
            type="checkbox"
            aria-label={t("aiAllowFallback")}
            checked={settings?.allow_cloud_fallback ?? false}
            onChange={(event) => void saveSettings({ allow_cloud_fallback: event.target.checked })}
            disabled={busy !== null}
          />
        </div>
        <div className="setting-row">
          <div>
            <span className="setting-label">{t("aiLocalLock")}</span>
            <p className="setting-hint">{t("aiLocalLockHint")}</p>
          </div>
          <input
            type="checkbox"
            aria-label={t("aiLocalLock")}
            checked={settings?.local_only_locked ?? false}
            onChange={(event) =>
              void saveSettings({
                local_only_locked: event.target.checked,
                ...(event.target.checked ? { mode: "local_only" } : {}),
              })
            }
            disabled={busy !== null}
          />
        </div>
      </section>

      <section className="panel" aria-labelledby="ai-consent-heading">
        <header className="panel-header">
          <h3 id="ai-consent-heading">{t("aiConsentSection")}</h3>
        </header>
        <p className="setting-hint">{t("aiConsentHint")}</p>
        <ul className="ai-list" data-testid="consent-list">
          {activeConsent.map((record) => (
            <li key={record.id} className="ai-list-item">
              <div>
                <strong>{record.provider_id}</strong>
                <p className="setting-hint">
                  {record.purpose} · {record.data_summary}
                </p>
              </div>
              <Button
                variant="ghost"
                onClick={() => void revokeConsent(record)}
                disabled={busy !== null}
              >
                {t("aiRevokeConsent")}
              </Button>
            </li>
          ))}
          {activeConsent.length === 0 ? (
            <li className="setting-hint">{t("aiNoConsent")}</li>
          ) : null}
        </ul>
      </section>

      <section className="panel" aria-labelledby="ai-usage-heading">
        <header className="panel-header">
          <h3 id="ai-usage-heading">{t("aiUsageSection")}</h3>
        </header>
        {usage ? (
          <dl className="ai-usage" data-testid="usage-summary">
            <div>
              <dt>{t("aiUsageRuns")}</dt>
              <dd>{usage.summary.total_runs}</dd>
            </div>
            <div>
              <dt>{t("aiUsageFailures")}</dt>
              <dd>{usage.summary.failed_runs}</dd>
            </div>
            <div>
              <dt>{t("aiUsageTokens")}</dt>
              <dd>{usage.summary.total_tokens_measured}</dd>
            </div>
            <div>
              <dt>{t("aiUsageSuccessful")}</dt>
              <dd>{usage.summary.successful_runs}</dd>
            </div>
          </dl>
        ) : (
          <p className="setting-hint">{t("loading")}</p>
        )}
      </section>

      <section className="panel" aria-labelledby="ai-tasks-heading">
        <header className="panel-header">
          <h3 id="ai-tasks-heading">{t("aiRecentTasks")}</h3>
        </header>
        <ul className="ai-list" data-testid="task-list">
          {data.tasks.map((task) => (
            <li key={task.id} className="ai-list-item">
              <div>
                <strong>{t(`aiTask_${task.task}`)}</strong>
                <p className="setting-hint">
                  {task.provider_id ?? "—"}
                  {task.model ? ` · ${task.model}` : ""}
                  {task.error_message ? ` · ${task.error_message}` : ""}
                </p>
              </div>
              <span className="status-text">{t(`aiStatus_${task.status}`)}</span>
            </li>
          ))}
          {data.tasks.length === 0 ? (
            <li className="setting-hint">{t("aiNoTasks")}</li>
          ) : null}
        </ul>
      </section>
    </section>
  );
}
