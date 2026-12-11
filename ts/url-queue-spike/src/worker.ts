interface QueueBinding {
  send(body: unknown): Promise<void>;
}

interface Env {
  EVENTS_QUEUE: QueueBinding;
  INGRESS_TOKEN?: string;
}

function json(data: unknown, status = 200): Response {
  return Response.json(data, { status });
}

function unauthorized(): Response {
  return json({ error: "unauthorized" }, 401);
}

function constantTimeEqual(left: string, right: string): boolean {
  const a = new TextEncoder().encode(left);
  const b = new TextEncoder().encode(right);
  if (a.byteLength !== b.byteLength) return false;
  let difference = 0;
  for (let i = 0; i < a.byteLength; i += 1) difference |= a[i] ^ b[i];
  return difference === 0;
}

function isHttpUrl(value: string): boolean {
  try {
    const url = new URL(value);
    return (url.protocol === "https:" || url.protocol === "http:") && !url.username && !url.password;
  } catch {
    return false;
  }
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);

    if (request.method === "GET" && url.pathname === "/health") {
      return json({ ok: true });
    }

    if (url.pathname !== "/api/urls") {
      return json({ error: "not found" }, 404);
    }

    if (request.method !== "POST") {
      return json({ error: "method not allowed" }, 405);
    }

    const authorization = request.headers.get("authorization") ?? "";
    const token = authorization.match(/^Bearer\s+(.+)$/i)?.[1] ?? "";
    if (!env.INGRESS_TOKEN || !constantTimeEqual(token, env.INGRESS_TOKEN)) {
      return unauthorized();
    }

    const contentType = request.headers.get("content-type") ?? "";
    if (!contentType.toLowerCase().startsWith("application/json")) {
      return json({ error: "content-type must be application/json" }, 415);
    }

    const text = await request.text();
    if (new TextEncoder().encode(text).byteLength > 16 * 1024) {
      return json({ error: "request body is too large" }, 413);
    }

    let input: { url?: unknown; note?: unknown; client_event_id?: unknown };
    try {
      input = JSON.parse(text);
    } catch {
      return json({ error: "invalid JSON" }, 400);
    }

    if (typeof input.url !== "string" || input.url.length > 2048 || !isHttpUrl(input.url)) {
      return json({ error: "url must be an http or https URL" }, 400);
    }
    if (input.note !== undefined && typeof input.note !== "string") {
      return json({ error: "note must be a string" }, 400);
    }
    if (input.client_event_id !== undefined && typeof input.client_event_id !== "string") {
      return json({ error: "client_event_id must be a string" }, 400);
    }

    const now = new Date().toISOString();
    const event = {
      specversion: "1.0",
      id: crypto.randomUUID(),
      source: "url-daily.manual",
      type: "url.research.requested",
      time: now,
      subject: input.url,
      data: {
        url: input.url,
        note: input.note ?? null,
        client_event_id: input.client_event_id ?? null,
      },
      ingestion: {
        provider: "manual-http",
        receivedAt: now,
        auth: {
          authMethod: "shared-secret",
          assurance: "prototype",
        },
      },
    };

    try {
      await env.EVENTS_QUEUE.send(event);
    } catch (error) {
      console.error("queue send failed", error);
      return json({ error: "queue send failed" }, 500);
    }

    return json(
      {
        event_id: event.id,
        status: "accepted",
        url: input.url,
      },
      202,
    );
  },
};
