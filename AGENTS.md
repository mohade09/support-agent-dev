# AGENTS.md

## Cursor Cloud specific instructions

### Product overview

Single full-stack **Voltway Support Agent** app (FastAPI + React/Vite) managed by [apx](https://github.com/databricks-solutions/apx). Routes: `/agent` (live-call workspace), `/supervisor` (floor supervisor dashboard). Customer/order data is mocked in the frontend; `/api/chat` requires a live Databricks Mosaic AI serving endpoint.

### Required tooling

| Tool | Purpose | Install |
|------|---------|---------|
| **apx** | Dev orchestration (uv, bun, proxy, Vite, OpenAPI watcher) | `curl -fsSL https://databricks-solutions.github.io/apx/install.sh \| sh` → `~/.local/bin/apx` |
| **uv** / **bun** | Bootstrapped automatically by apx on first use → `~/.apx/bin/` |

Ensure `PATH` includes both:

```bash
export PATH="$HOME/.local/bin:$HOME/.apx/bin:$PATH"
```

### npm registry (Cloud Agent VMs)

`bun.lock` pins packages to `npm-proxy.dev.databricks.com`, which is **not reachable outside Databricks networks**. Before `bun install` / `apx dev start`, apply this one-time fix in the workspace:

```bash
echo 'registry=https://registry.npmjs.org/' > .npmrc
sed -i 's|https://npm-proxy.dev.databricks.com/|https://registry.npmjs.org/|g' bun.lock
bun install
```

Without this, `apx frontend dev` hangs on `bun add --dev vite …` and the UI proxy returns 502.

### Databricks credentials

The FastAPI backend initializes `WorkspaceClient()` at startup. Set **real** workspace credentials before starting dev:

```bash
export DATABRICKS_HOST="https://<your-workspace>.cloud.databricks.com"
export DATABRICKS_TOKEN="dapi..."
```

Or create `~/.databrickscfg` / `.env` with `DATABRICKS_CONFIG_PROFILE` (see README).

**Important:** A fake/unreachable `DATABRICKS_HOST` causes a **~5 minute** startup delay while the SDK times out on `/.well-known/databricks-config`. Use a real workspace URL for fast backend startup.

AI chat (`/api/chat`) additionally needs a reachable Mosaic serving endpoint (`ELEGANT_WHALE_SERVING_ENDPOINT`, default `mas-c15b1e56-endpoint`).

### Running the dev stack

See README for full commands. Cloud Agent summary:

```bash
export PATH="$HOME/.local/bin:$HOME/.apx/bin:$PATH"
export DATABRICKS_HOST="..." DATABRICKS_TOKEN="..."

apx dev start --skip-healthcheck --skip-credentials-validation
# Proxy URL is often http://localhost:9000 (not always 9001 — check `apx dev status`)
open http://localhost:9000/agent
```

Useful commands:

| Command | Purpose |
|---------|---------|
| `apx dev status` | Proxy URL, frontend/backend health |
| `apx dev logs` / `apx dev logs -f` | Aggregated logs |
| `apx dev stop` | Stop all servers |
| `apx dev check` | TypeScript + Python (`ty`) checks |
| `apx dev restart --skip-healthcheck` | Restart after dependency fixes |

First backend start may take several minutes without valid `DATABRICKS_HOST`; frontend usually becomes healthy within ~15s once bun deps resolve.

### Lint / type-check (without running servers)

```bash
.venv/bin/ty check src/elegant_whale/backend   # Python — passes cleanly
bun x tsc --noEmit                              # TypeScript — TS5101 baseUrl deprecation warning only
```

There is no ESLint config or pytest suite in this repo.

### Deploy (optional)

`./deploy.sh` targets Databricks Asset Bundles; requires Databricks CLI + profile in `.env`. Not needed for local UI development.
