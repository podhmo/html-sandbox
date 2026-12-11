import { appendFile, chmod, mkdir, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const accountId = process.env.CLOUDFLARE_ACCOUNT_ID;
const apiToken = process.env.CLOUDFLARE_API_TOKEN;
const queueId = process.env.QUEUE_ID;

if (!accountId || !apiToken || !queueId) {
  console.error("CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_API_TOKEN, and QUEUE_ID are required");
  process.exit(2);
}

const batchSize = Number(process.env.BATCH_SIZE ?? "10");
const visibilityTimeoutMs = Number(process.env.VISIBILITY_TIMEOUT_MS ?? "60000");
const apiBaseUrl = process.env.CLOUDFLARE_API_BASE_URL ?? "https://api.cloudflare.com/client/v4";
const defaultOutDir = fileURLToPath(new URL("../out/", import.meta.url));
const outDir = process.env.OUT_DIR ?? defaultOutDir;

async function queueApi(endpoint, body) {
  const response = await fetch(
    `${apiBaseUrl}/accounts/${accountId}/queues/${queueId}/${endpoint}`,
    {
      method: "POST",
      headers: {
        authorization: `Bearer ${apiToken}`,
        "content-type": "application/json",
      },
      body: JSON.stringify(body),
    },
  );
  const data = await response.json().catch(() => ({}));
  if (!response.ok || data.success === false) {
    const detail = data.errors?.map((error) => error.message).join("; ") || response.statusText;
    throw new Error(`Cloudflare Queues API failed: ${response.status} ${detail}`);
  }
  return data.result;
}

function decodeEntities(text) {
  return text
    .replaceAll("&nbsp;", " ")
    .replaceAll("&amp;", "&")
    .replaceAll("&lt;", "<")
    .replaceAll("&gt;", ">")
    .replaceAll("&quot;", '"')
    .replaceAll("&#39;", "'");
}

function extractMatch(html, patterns) {
  for (const pattern of patterns) {
    const match = html.match(pattern);
    if (match?.[1]) return decodeEntities(match[1].trim());
  }
  return "";
}

function extractArticle(html) {
  const title = extractMatch(html, [
    /<meta[^>]+property=["']og:title["'][^>]+content=["']([^"']+)["'][^>]*>/i,
    /<meta[^>]+content=["']([^"']+)["'][^>]+property=["']og:title["'][^>]*>/i,
    /<h1[^>]*>(.*?)<\/h1>/is,
    /<title[^>]*>(.*?)<\/title>/is,
  ]);
  const description = extractMatch(html, [
    /<meta[^>]+name=["']description["'][^>]+content=["']([^"']+)["'][^>]*>/i,
    /<meta[^>]+content=["']([^"']+)["'][^>]+name=["']description["'][^>]*>/i,
    /<meta[^>]+property=["']og:description["'][^>]+content=["']([^"']+)["'][^>]*>/i,
  ]);
  const text = decodeEntities(
    html
      .replace(/<script\b[^>]*>.*?<\/script>/gis, " ")
      .replace(/<style\b[^>]*>.*?<\/style>/gis, " ")
      .replace(/<noscript\b[^>]*>.*?<\/noscript>/gis, " ")
      .replace(/<svg\b[^>]*>.*?<\/svg>/gis, " ")
      .replace(/<[^>]+>/g, " ")
      .replace(/\s+/g, " ")
      .trim(),
  );
  return {
    title: title.replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim(),
    description,
    excerpt: text.slice(0, 1200),
  };
}

async function fetchArticle(url) {
  const response = await fetch(url, {
    redirect: "follow",
    signal: AbortSignal.timeout(10_000),
    headers: {
      "user-agent": "url-queue-spike/0.1 (+https://github.com/podhmo/html-sandbox)",
      accept: "text/html,application/xhtml+xml",
    },
  });
  const contentType = response.headers.get("content-type") ?? "";
  const text = await response.text();
  return {
    status: response.status,
    contentType,
    finalUrl: response.url,
    ...extractArticle(text.slice(0, 1024 * 1024)),
  };
}

function formatMarkdown(event, article, fetchedAt) {
  const inputUrl = event.data?.url ?? event.subject ?? "(unknown)";
  const title = article.title || inputUrl;
  const lines = [
    `## ${title}`,
    "",
    `- URL: ${inputUrl}`,
    `- 最終URL: ${article.finalUrl}`,
    `- event id: ${event.id}`,
    `- 受信時刻: ${event.time ?? "(unknown)"}`,
    `- 取得時刻: ${fetchedAt}`,
    `- HTTP status: ${article.status}`,
    `- content-type: ${article.contentType || "(unknown)"}`,
  ];
  if (event.data?.note) lines.push(`- note: ${event.data.note}`);
  lines.push("", "### 概要候補", "", article.description || "(description は見つからなかった)");
  lines.push("", "### 本文冒頭の抽出", "");
  const excerpt = article.excerpt || "(本文を抽出できなかった)";
  for (const line of excerpt.match(/.{1,120}(?:\s|$)/g) ?? [excerpt]) {
    lines.push(`> ${line.trim()}`);
  }
  lines.push("", "---", "");
  return `${lines.join("\n")}\n`;
}

function jstDateString(date = new Date()) {
  return new Date(date.getTime() + 9 * 60 * 60 * 1000).toISOString().slice(0, 10);
}

function parseMessageBody(message) {
  if (typeof message.body !== "string") return message.body;
  try {
    return JSON.parse(message.body);
  } catch {
    return { type: "unparsed", rawBody: message.body };
  }
}

const pullResult = await queueApi("messages/pull", {
  batch_size: batchSize,
  visibility_timeout_ms: visibilityTimeoutMs,
});
const messages = pullResult?.messages ?? [];

if (messages.length === 0) {
  console.log(JSON.stringify({ pulled: 0, acked: 0, retried: 0 }));
  process.exit(0);
}

await mkdir(outDir, { recursive: true, mode: 0o700 });
const outputPath = path.join(outDir, `${jstDateString()}-url-research.md`);

const acks = [];
const retries = [];
const processed = [];

for (const message of messages) {
  const leaseId = message.lease_id;
  try {
    const event = parseMessageBody(message);
    if (event.type !== "url.research.requested") {
      throw new Error(`unsupported event type: ${event.type}`);
    }
    const inputUrl = event.data?.url;
    if (typeof inputUrl !== "string") {
      throw new Error("event.data.url is missing");
    }
    const article = await fetchArticle(inputUrl);
    const fetchedAt = new Date().toISOString();
    await appendFile(outputPath, formatMarkdown(event, article, fetchedAt), { mode: 0o600 });
    await chmod(outputPath, 0o600);
    if (leaseId) acks.push({ lease_id: leaseId });
    processed.push({ id: message.id, event_id: event.id, url: inputUrl, status: article.status });
  } catch (error) {
    if (leaseId) retries.push({ lease_id: leaseId, delay_seconds: 5 });
    processed.push({ id: message.id, error: error instanceof Error ? error.message : String(error) });
  }
}

if (acks.length > 0 || retries.length > 0) {
  await queueApi("messages/ack", { acks, retries });
}

console.log(
  JSON.stringify({
    pulled: messages.length,
    acked: acks.length,
    retried: retries.length,
    outputPath,
    processed,
  }),
);
