// Live status of the agent pipeline: GET /api/status asks the Kubernetes API
// for the cronjobs and jobs of the agents and the conversion job and returns
// them as JSON.
//
// Locally the client uses your kubeconfig; in the cluster, the pod's
// ServiceAccount. Run with: pnpm start
import http from "node:http";
import * as k8s from "@kubernetes/client-node";

const port = Number(process.env.PORT ?? 8080);
const namespace = process.env.NAMESPACE ?? "kouril1-ns";
const allowOrigin = "https://dvdkouril.github.io";

// The pipeline, in order: step name -> CronJob name.
const agents = [
  { step: "search", cronjob: "paper-agent" },
  { step: "dataset", cronjob: "dataset-agent" },
  { step: "inspection", cronjob: "inspection-agent" },
  { step: "extraction", cronjob: "extraction-agent" },
];
// Runs the merged datasets' notebooks and uploads the structures.
const conversion = { step: "conversion", cronjob: "conversion-job" };

const kc = new k8s.KubeConfig();
kc.loadFromDefault(); // ~/.kube/config locally, the mounted ServiceAccount in a pod
const batch = kc.makeApiClient(k8s.BatchV1Api);

// The client turns timestamps into Date objects; keep them as ISO strings.
const iso = (t) => (t ? new Date(t).toISOString() : null);

function condition(job, type) {
  return job.status?.conditions?.find((c) => c.type === type && c.status === "True");
}

function describeRun(job) {
  const failed = condition(job, "Failed");
  const complete = condition(job, "Complete");
  const startedAt = iso(job.status?.startTime);
  const deadline = job.spec?.activeDeadlineSeconds;
  return {
    job: job.metadata.name,
    trigger: job.metadata.annotations?.["cronjob.kubernetes.io/instantiate"] === "manual" ? "manual" : "scheduled",
    scheduledFor: job.metadata.annotations?.["batch.kubernetes.io/cronjob-scheduled-timestamp"] ?? null,
    startedAt,
    finishedAt: iso(job.status?.completionTime ?? failed?.lastTransitionTime),
    deadlineAt: startedAt && deadline ? new Date(Date.parse(startedAt) + deadline * 1000).toISOString() : null,
    result: failed ? "failed" : complete ? "succeeded" : "running",
    reason: failed?.reason ?? null,
  };
}

function describeCronJob({ step, cronjob }, cronjobs, jobs) {
  const cj = cronjobs.find((c) => c.metadata.name === cronjob);
  if (!cj) return { step, cronjob, state: "missing", runs: [] };
  const runs = jobs
    .filter((j) => j.metadata.ownerReferences?.some((o) => o.kind === "CronJob" && o.name === cronjob))
    .sort((a, b) => b.metadata.creationTimestamp - a.metadata.creationTimestamp)
    .map(describeRun);
  const running = runs.some((r) => r.result === "running");
  return {
    step,
    cronjob,
    schedule: cj.spec.schedule,
    timeZone: cj.spec.timeZone ?? null,
    suspended: cj.spec.suspend ?? false,
    state: running ? "running" : cj.spec.suspend ? "suspended" : "idle",
    lastScheduleTime: iso(cj.status?.lastScheduleTime),
    lastSuccessfulTime: iso(cj.status?.lastSuccessfulTime),
    runs,
  };
}

async function status() {
  const [{ items: cronjobs }, { items: jobs }] = await Promise.all([
    batch.listNamespacedCronJob({ namespace }),
    batch.listNamespacedJob({ namespace }),
  ]);
  return {
    generatedAt: new Date().toISOString(),
    agents: agents.map((a) => describeCronJob(a, cronjobs, jobs)),
    conversion: describeCronJob(conversion, cronjobs, jobs),
  };
}

function send(res, code, body) {
  res.writeHead(code, {
    "content-type": "application/json",
    "access-control-allow-origin": allowOrigin,
  });
  res.end(JSON.stringify(body, null, 2) + "\n");
}

const server = http.createServer(async (req, res) => {
  if (req.url === "/healthz") {
    res.writeHead(200, { "content-type": "text/plain" });
    res.end("ok\n");
    return;
  }
  if (req.url === "/api/status" && req.method === "GET") {
    try {
      send(res, 200, await status());
    } catch (err) {
      console.error(err);
      send(res, 502, { error: "could not read status from Kubernetes" });
    }
    return;
  }
  send(res, 404, { error: "not found" });
});

server.listen(port, () => console.log(`listening on :${port}, Kubernetes API ${kc.getCurrentCluster()?.server}`));

for (const sig of ["SIGTERM", "SIGINT"]) {
  process.on(sig, () => server.close(() => process.exit(0)));
}
