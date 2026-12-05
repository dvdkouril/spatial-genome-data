# Agent status

Server for the landing page's live status panel: reads the agents' CronJobs and
Jobs from the Kubernetes API and returns them as JSON. No logs.

## Run locally

```sh
pnpm install
pnpm start                        # uses your kubeconfig
curl localhost:8080/api/status
```

## Endpoints

- `GET /api/status`: each agent's state, schedule and recent runs
- `GET /healthz`: `ok`

## Deployment

Pushing changes under `status/` to `main` runs
`.github/workflows/deploy-status.yaml`, which builds the image and applies
`k8s/`. Live at https://agent-status-kouril1.dyn.cloud.e-infra.cz/api/status.
The server runs as the `agent-status` ServiceAccount, which can only read jobs
and cronjobs.
