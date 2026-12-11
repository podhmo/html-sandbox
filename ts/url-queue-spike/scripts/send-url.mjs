const workerUrl = process.env.WORKER_URL;
const ingressToken = process.env.INGRESS_TOKEN;
const [url, note] = process.argv.slice(2);

if (!workerUrl || !ingressToken || !url) {
  console.error("Usage: WORKER_URL=... INGRESS_TOKEN=... node scripts/send-url.mjs <url> [note]");
  process.exit(2);
}

const response = await fetch(new URL("/api/urls", workerUrl), {
  method: "POST",
  headers: {
    authorization: `Bearer ${ingressToken}`,
    "content-type": "application/json",
  },
  body: JSON.stringify({
    url,
    note: note ?? undefined,
    client_event_id: crypto.randomUUID(),
  }),
});
const text = await response.text();
console.log(JSON.stringify({ status: response.status, body: JSON.parse(text) }));

if (!response.ok) process.exit(1);
