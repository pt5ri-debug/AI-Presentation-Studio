import { spawn, type ChildProcess } from "node:child_process";
import { createWriteStream, existsSync, mkdirSync, type WriteStream } from "node:fs";
import { dirname, join } from "node:path";

export interface BackendCommand {
  command: string;
  args: string[];
  cwd: string;
  env: NodeJS.ProcessEnv;
}

export interface BackendLaunchOptions {
  backendDir: string;
  port: number;
  dataDir: string;
  environment: string;
  pythonPath?: string;
  corsOrigins?: string[];
}

export interface HealthWaitOptions {
  timeoutMs?: number;
  intervalMs?: number;
}

/** Prefer the project virtualenv; fall back to a PATH python for dev machines. */
export function resolvePythonExecutable(
  backendDir: string,
  platform: string = process.platform,
  explicit?: string,
): string {
  if (explicit) {
    return explicit;
  }
  const venvPython =
    platform === "win32"
      ? join(backendDir, ".venv", "Scripts", "python.exe")
      : join(backendDir, ".venv", "bin", "python");
  if (existsSync(venvPython)) {
    return venvPython;
  }
  return platform === "win32" ? "python.exe" : "python3";
}

export function buildBackendCommand(options: BackendLaunchOptions): BackendCommand {
  return {
    command: resolvePythonExecutable(options.backendDir, process.platform, options.pythonPath),
    args: ["run.py"],
    cwd: options.backendDir,
    env: {
      ...process.env,
      APS_HOST: "127.0.0.1",
      APS_PORT: String(options.port),
      APS_DATA_DIR: options.dataDir,
      APS_ENVIRONMENT: options.environment,
      ...(options.corsOrigins?.length
        ? { APS_CORS_ORIGINS: JSON.stringify(options.corsOrigins) }
        : {}),
      // Lets the backend exit by itself if this process dies without cleanup.
      APS_PARENT_PID: String(process.pid),
      PYTHONUNBUFFERED: "1",
      PYTHONIOENCODING: "utf-8",
    },
  };
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Poll the liveness endpoint until the backend answers or the deadline passes. */
export async function waitForHealth(
  url: string,
  { timeoutMs = 20_000, intervalMs = 200 }: HealthWaitOptions = {},
): Promise<void> {
  const deadline = Date.now() + timeoutMs;
  let lastError: unknown = null;

  while (Date.now() < deadline) {
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(2_000) });
      if (response.ok) {
        return;
      }
      lastError = new Error(`Backend health check returned ${response.status}`);
    } catch (error) {
      lastError = error;
    }
    await sleep(intervalMs);
  }

  throw new Error(
    `Local backend did not become healthy within ${timeoutMs}ms: ${
      lastError instanceof Error ? lastError.message : String(lastError)
    }`,
  );
}

export interface ManagedBackendOptions {
  healthUrl: string;
  logFile?: string;
  timeoutMs?: number;
  stopTimeoutMs?: number;
}

/** Owns the Python backend child process for the lifetime of the app window. */
export class ManagedBackend {
  private child: ChildProcess | null = null;
  private logStream: WriteStream | null = null;
  private exitReason: string | null = null;

  constructor(
    private readonly command: BackendCommand,
    private readonly options: ManagedBackendOptions,
  ) {}

  get running(): boolean {
    return this.child !== null && this.child.exitCode === null;
  }

  get lastExitReason(): string | null {
    return this.exitReason;
  }

  async start(): Promise<void> {
    if (this.running) {
      return;
    }
    this.exitReason = null;

    if (this.options.logFile) {
      mkdirSync(dirname(this.options.logFile), { recursive: true });
      this.logStream = createWriteStream(this.options.logFile, { flags: "a" });
    }

    const child = spawn(this.command.command, this.command.args, {
      cwd: this.command.cwd,
      env: this.command.env,
      stdio: ["ignore", "pipe", "pipe"],
      windowsHide: true,
    });
    this.child = child;

    // Without a listener a spawn failure (missing python) is an unhandled
    // 'error' event that would crash the main process instead of surfacing.
    const spawnState: { error: Error | null } = { error: null };
    child.on("error", (error: Error) => {
      spawnState.error = error;
      this.exitReason = `failed to start: ${error.message}`;
      this.child = null;
    });

    const sink = (chunk: Buffer) => {
      this.logStream?.write(chunk);
    };
    child.stdout?.on("data", sink);
    child.stderr?.on("data", sink);
    child.on("exit", (code, signal) => {
      this.exitReason = `exited with code ${code ?? "null"} (signal ${signal ?? "none"})`;
      this.child = null;
    });

    try {
      await waitForHealth(this.options.healthUrl, { timeoutMs: this.options.timeoutMs });
    } catch (error) {
      await this.stop();
      if (spawnState.error) {
        throw new Error(
          `Unable to launch the local backend with "${this.command.command}": ${spawnState.error.message}`,
        );
      }
      throw error;
    }
    if (spawnState.error) {
      throw new Error(`Unable to launch the local backend: ${spawnState.error.message}`);
    }
  }

  async stop(): Promise<void> {
    const child = this.child;
    if (!child) {
      this.closeLog();
      return;
    }

    await new Promise<void>((resolve) => {
      const stopTimeoutMs = this.options.stopTimeoutMs ?? 5_000;
      const timer = setTimeout(() => {
        child.kill("SIGKILL");
      }, stopTimeoutMs);

      child.once("exit", () => {
        clearTimeout(timer);
        resolve();
      });

      child.kill("SIGTERM");
    });

    this.child = null;
    this.closeLog();
  }

  private closeLog(): void {
    this.logStream?.end();
    this.logStream = null;
  }
}
