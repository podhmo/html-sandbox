import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);
const cfBin = new URL("../node_modules/.bin/cf", import.meta.url).pathname;

const queueName = process.env.QUEUE_NAME ?? "url-events";
const dlqName = process.env.DLQ_NAME ?? "url-events-dlq";
const kvTitle = process.env.KV_TITLE ?? "url-input-auth-kv";
const maxRetries = process.env.MAX_RETRIES ?? "5";
const visibilityTimeoutMs = process.env.CONSUMER_VISIBILITY_TIMEOUT_MS ?? "60000";

if (!process.env.CLOUDFLARE_ACCOUNT_ID || !process.env.CLOUDFLARE_API_TOKEN) {
  console.error("CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN are required");
  process.exit(2);
}

async function cf(args) {
  const { stdout, stderr } = await execFileAsync(cfBin, args, {
    env: process.env,
    maxBuffer: 10 * 1024 * 1024,
  });
  try {
    return JSON.parse(stdout);
  } catch {
    throw new Error(`cf ${args.join(" ")} did not return JSON: ${stdout}\n${stderr}`);
  }
}

function queueIdOf(queue) {
  return queue.queue_id ?? queue.id;
}

async function listQueues() {
  const result = await cf(["queues", "list", "--per-page", "100"]);
  return Array.isArray(result) ? result : [];
}

async function ensureQueue(name) {
  const existing = (await listQueues()).find((queue) => queue.queue_name === name || queue.name === name);
  if (existing) return { queue: existing, created: false };
  const created = await cf(["queues", "create", "--queue-name", name]);
  return { queue: created, created: true };
}

async function ensureHttpPullConsumer(queueId) {
  const consumers = await cf(["queues", "consumers", "list", "--queue-id", queueId]);
  const existing = Array.isArray(consumers) ? consumers.find((consumer) => consumer.type === "http_pull") : undefined;
  if (existing) return { consumer: existing, created: false };
  const created = await cf([
    "queues",
    "consumers",
    "create",
    queueId,
    "--type",
    "http_pull",
    "--dead-letter-queue",
    dlqName,
    "--settings-max-retries",
    maxRetries,
    "--settings-visibility-timeout-ms",
    visibilityTimeoutMs,
  ]);
  return { consumer: created, created: true };
}

async function listKvNamespaces() {
  const result = await cf(["kv", "namespaces", "list", "--per-page", "100"]);
  return Array.isArray(result) ? result : [];
}

async function ensureKvNamespace(title) {
  const existing = (await listKvNamespaces()).find((namespace) => namespace.title === title);
  if (existing) return { namespace: existing, created: false };
  const created = await cf(["kv", "namespaces", "create", "--title", title]);
  return { namespace: created, created: true };
}

const events = await ensureQueue(queueName);
const dlq = await ensureQueue(dlqName);
const eventsQueueId = queueIdOf(events.queue);
if (!eventsQueueId) throw new Error(`queue id was not present for ${queueName}`);
const consumer = await ensureHttpPullConsumer(eventsQueueId);
const kv = await ensureKvNamespace(kvTitle);

console.log(
  JSON.stringify(
    {
      queue: {
        name: queueName,
        id: eventsQueueId,
        created: events.created,
      },
      deadLetterQueue: {
        name: dlqName,
        id: queueIdOf(dlq.queue),
        created: dlq.created,
      },
      consumer: {
        type: consumer.consumer.type,
        created: consumer.created,
      },
      kvNamespace: {
        title: kvTitle,
        id: kv.namespace.id,
        created: kv.created,
      },
      env: {
        QUEUE_ID: eventsQueueId,
        URL_INPUT_KV_ID: kv.namespace.id,
      },
    },
    null,
    2,
  ),
);
