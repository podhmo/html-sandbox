import {
  generateAuthenticationOptions,
  generateRegistrationOptions,
  verifyAuthenticationResponse,
  verifyRegistrationResponse,
  type AuthenticationResponseJSON,
  type RegistrationResponseJSON,
  type WebAuthnCredential,
} from "@simplewebauthn/server";

import appJs from "../public/app.js?raw";
import iconSvg from "../public/icon.svg?raw";
import indexHtml from "../public/index.html?raw";
import manifestJson from "../public/manifest.webmanifest?raw";
import styleCss from "../public/style.css?raw";
import serviceWorkerJs from "../public/sw.js?raw";
import { icon192Base64, icon512Base64 } from "./icons.js";

interface QueueBinding {
  send(body: unknown): Promise<void>;
}

interface KVNamespaceLike {
  get(key: string): Promise<string | null>;
  put(key: string, value: string, options?: { expirationTtl?: number }): Promise<void>;
  delete(key: string): Promise<void>;
}

interface Env {
  EVENTS_QUEUE: QueueBinding;
  AUTH_KV: KVNamespaceLike;
  SESSION_SECRET?: string;
  SETUP_TOKEN?: string;
}

interface SessionPayload {
  sub: string;
  cred: string;
  iat: number;
  exp: number;
  csrf: string;
}

interface StoredUser {
  credentialIds: string[];
  createdAt: string;
  updatedAt: string;
}

interface StoredCredentialJson {
  id: string;
  publicKey: string;
  counter: number;
  transports?: string[];
  deviceType?: string;
  backedUp?: boolean;
  createdAt: string;
  lastUsedAt?: string;
}

class HttpError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

const encoder = new TextEncoder();
const decoder = new TextDecoder();
const sessionCookieName = "url_input_session";
const sessionMaxAgeSeconds = 30 * 24 * 60 * 60;
const challengeTtlSeconds = 5 * 60;
const userKey = "user:owner";

function bytes(value: ArrayBuffer | Uint8Array): Uint8Array {
  return value instanceof Uint8Array ? value : new Uint8Array(value);
}

function base64urlEncode(value: ArrayBuffer | Uint8Array): string {
  const input = bytes(value);
  let binary = "";
  for (const byte of input) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

function base64urlDecode(value: string): Uint8Array<ArrayBuffer> {
  const base64 = value.replace(/-/g, "+").replace(/_/g, "/");
  const padded = base64.padEnd(Math.ceil(base64.length / 4) * 4, "=");
  const binary = atob(padded);
  const output = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) output[i] = binary.charCodeAt(i);
  return output;
}

function constantTimeEqualBytes(left: Uint8Array, right: Uint8Array): boolean {
  if (left.byteLength !== right.byteLength) return false;
  let difference = 0;
  for (let i = 0; i < left.byteLength; i += 1) difference |= left[i] ^ right[i];
  return difference === 0;
}

function constantTimeEqualStrings(left: string, right: string): boolean {
  return constantTimeEqualBytes(encoder.encode(left), encoder.encode(right));
}

async function hmacSHA256(secret: string, value: string): Promise<Uint8Array> {
  const key = await crypto.subtle.importKey(
    "raw",
    encoder.encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  return new Uint8Array(await crypto.subtle.sign("HMAC", key, encoder.encode(value)));
}

async function sha256Base64url(value: string): Promise<string> {
  return base64urlEncode(await crypto.subtle.digest("SHA-256", encoder.encode(value)));
}

function securityHeaders(contentSecurityPolicy?: string): Headers {
  const headers = new Headers();
  headers.set("x-content-type-options", "nosniff");
  headers.set("referrer-policy", "no-referrer");
  headers.set("permissions-policy", "camera=(), microphone=(), geolocation=()");
  headers.set("cross-origin-resource-policy", "same-origin");
  if (contentSecurityPolicy) headers.set("content-security-policy", contentSecurityPolicy);
  return headers;
}

function json(data: unknown, status = 200, extraHeaders?: Headers): Response {
  const headers = securityHeaders();
  headers.set("content-type", "application/json; charset=utf-8");
  headers.set("cache-control", "no-store");
  if (extraHeaders) {
    for (const [name, value] of extraHeaders) headers.set(name, value);
  }
  return new Response(JSON.stringify(data), { status, headers });
}

function assetResponse(
  body: BodyInit | null,
  contentType: string,
  request: Request,
  cacheControl: string,
  html = false,
): Response {
  const headers = securityHeaders(
    html
      ? "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; manifest-src 'self'; worker-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
      : undefined,
  );
  headers.set("content-type", contentType);
  headers.set("cache-control", cacheControl);
  return new Response(request.method === "HEAD" ? null : body, { status: 200, headers });
}

function parseCookies(request: Request): Map<string, string> {
  const cookies = new Map<string, string>();
  for (const part of (request.headers.get("cookie") ?? "").split(";")) {
    const index = part.indexOf("=");
    if (index === -1) continue;
    cookies.set(part.slice(0, index).trim(), part.slice(index + 1).trim());
  }
  return cookies;
}

async function signSession(payload: SessionPayload, secret: string): Promise<string> {
  const encodedPayload = base64urlEncode(encoder.encode(JSON.stringify(payload)));
  const signature = await hmacSHA256(secret, encodedPayload);
  return `${encodedPayload}.${base64urlEncode(signature)}`;
}

async function createSession(env: Env, credentialId: string): Promise<{ payload: SessionPayload; value: string }> {
  if (!env.SESSION_SECRET) throw new HttpError(503, "authentication is not configured");
  const now = Math.floor(Date.now() / 1000);
  const payload: SessionPayload = {
    sub: "owner",
    cred: credentialId,
    iat: now,
    exp: now + sessionMaxAgeSeconds,
    csrf: crypto.randomUUID(),
  };
  return { payload, value: await signSession(payload, env.SESSION_SECRET) };
}

function sessionCookie(request: Request, value: string, maxAge = sessionMaxAgeSeconds): string {
  const secure = new URL(request.url).protocol === "https:" ? "; Secure" : "";
  return `${sessionCookieName}=${value}; Path=/; Max-Age=${maxAge}; HttpOnly; SameSite=Lax${secure}`;
}

function sessionHeaders(request: Request, value: string): Headers {
  const headers = new Headers();
  headers.append("set-cookie", sessionCookie(request, value));
  return headers;
}

async function readSession(request: Request, env: Env): Promise<SessionPayload | null> {
  if (!env.SESSION_SECRET) return null;
  const value = parseCookies(request).get(sessionCookieName);
  if (!value) return null;
  const separator = value.lastIndexOf(".");
  if (separator === -1) return null;
  const encodedPayload = value.slice(0, separator);
  const signature = value.slice(separator + 1);
  const expected = base64urlEncode(await hmacSHA256(env.SESSION_SECRET, encodedPayload));
  if (!constantTimeEqualStrings(signature, expected)) return null;

  try {
    const payload = JSON.parse(decoder.decode(base64urlDecode(encodedPayload))) as SessionPayload;
    if (
      payload.sub !== "owner"
      || typeof payload.cred !== "string"
      || typeof payload.csrf !== "string"
      || typeof payload.exp !== "number"
      || payload.exp <= Math.floor(Date.now() / 1000)
    ) {
      return null;
    }
    return payload;
  } catch {
    return null;
  }
}

async function requireSession(request: Request, env: Env): Promise<SessionPayload> {
  const session = await readSession(request, env);
  if (!session || !(await loadCredential(env, session.cred))) throw new HttpError(401, "unauthorized");
  return session;
}

function assertCsrf(request: Request, session: SessionPayload): void {
  const token = request.headers.get("x-csrf-token") ?? "";
  if (!token || !constantTimeEqualStrings(token, session.csrf)) {
    throw new HttpError(403, "csrf token mismatch");
  }
}

function assertBrowserPost(request: Request): void {
  const expectedOrigin = new URL(request.url).origin;
  if (request.headers.get("origin") !== expectedOrigin) throw new HttpError(403, "origin mismatch");
  const fetchSite = request.headers.get("sec-fetch-site");
  if (fetchSite && fetchSite !== "same-origin") throw new HttpError(403, "cross-site fetch");
}

async function readJsonBody(request: Request, maxBytes = 16 * 1024): Promise<Record<string, unknown>> {
  const contentType = request.headers.get("content-type") ?? "";
  if (!contentType.toLowerCase().startsWith("application/json")) {
    throw new HttpError(415, "content-type must be application/json");
  }
  const text = await request.text();
  if (encoder.encode(text).byteLength > maxBytes) throw new HttpError(413, "request body is too large");
  try {
    const value = JSON.parse(text) as unknown;
    if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("not an object");
    return value as Record<string, unknown>;
  } catch {
    throw new HttpError(400, "invalid JSON object");
  }
}

async function readJsonKey<T>(env: Env, key: string): Promise<T | null> {
  const text = await env.AUTH_KV.get(key);
  if (!text) return null;
  try {
    return JSON.parse(text) as T;
  } catch {
    return null;
  }
}

async function loadUser(env: Env): Promise<StoredUser | null> {
  const user = await readJsonKey<StoredUser>(env, userKey);
  if (!user || !Array.isArray(user.credentialIds)) return null;
  return user;
}

async function loadCredential(env: Env, credentialId: string): Promise<WebAuthnCredential | null> {
  const stored = await readJsonKey<StoredCredentialJson>(env, `credential:${credentialId}`);
  if (!stored || typeof stored.publicKey !== "string" || typeof stored.counter !== "number") return null;
  return {
    id: stored.id,
    publicKey: base64urlDecode(stored.publicKey),
    counter: stored.counter,
    transports: stored.transports,
  };
}

async function loadCredentials(env: Env): Promise<WebAuthnCredential[]> {
  const user = await loadUser(env);
  if (!user) return [];
  const credentials = await Promise.all(user.credentialIds.map((id) => loadCredential(env, id)));
  return credentials.filter((credential): credential is WebAuthnCredential => credential !== null);
}

function serializeCredential(
  credential: WebAuthnCredential,
  deviceType: string | undefined,
  backedUp: boolean | undefined,
): StoredCredentialJson {
  return {
    id: credential.id,
    publicKey: base64urlEncode(credential.publicKey),
    counter: credential.counter,
    transports: credential.transports,
    deviceType,
    backedUp,
    createdAt: new Date().toISOString(),
  };
}

async function updateCredentialCounter(env: Env, credentialId: string, counter: number): Promise<void> {
  const stored = await readJsonKey<StoredCredentialJson>(env, `credential:${credentialId}`);
  if (!stored) return;
  stored.counter = counter;
  stored.lastUsedAt = new Date().toISOString();
  await env.AUTH_KV.put(`credential:${credentialId}`, JSON.stringify(stored));
}

async function storeChallenge(env: Env, kind: "registration" | "authentication", challenge: string): Promise<string> {
  const challengeId = crypto.randomUUID();
  await env.AUTH_KV.put(
    `challenge:${kind}:${challengeId}`,
    JSON.stringify({ challenge, expiresAt: Date.now() + challengeTtlSeconds * 1000 }),
    { expirationTtl: challengeTtlSeconds },
  );
  return challengeId;
}

async function consumeChallenge(
  env: Env,
  kind: "registration" | "authentication",
  challengeId: unknown,
): Promise<string> {
  if (typeof challengeId !== "string" || challengeId.length > 100) throw new HttpError(400, "invalid challenge");
  const key = `challenge:${kind}:${challengeId}`;
  const stored = await readJsonKey<{ challenge?: unknown; expiresAt?: unknown }>(env, key);
  await env.AUTH_KV.delete(key);
  if (!stored || typeof stored.challenge !== "string" || typeof stored.expiresAt !== "number") {
    throw new HttpError(400, "challenge expired");
  }
  if (stored.expiresAt <= Date.now()) throw new HttpError(400, "challenge expired");
  return stored.challenge;
}

async function assertRateLimit(
  env: Env,
  request: Request,
  action: string,
  limit: number,
  windowSeconds: number,
): Promise<void> {
  const ip = request.headers.get("cf-connecting-ip") ?? "unknown";
  const ipHash = await sha256Base64url(ip);
  const windowId = Math.floor(Date.now() / 1000 / windowSeconds);
  const key = `rate:${action}:${ipHash}:${windowId}`;
  const current = Number.parseInt((await env.AUTH_KV.get(key)) ?? "0", 10) || 0;
  if (current >= limit) throw new HttpError(429, "rate limit exceeded");
  await env.AUTH_KV.put(key, String(current + 1), { expirationTtl: windowSeconds * 2 });
}

function relyingParty(request: Request): { rpID: string; origin: string } {
  const url = new URL(request.url);
  return { rpID: url.hostname, origin: url.origin };
}

function requireAuthConfiguration(env: Env): void {
  if (!env.SESSION_SECRET || !env.SETUP_TOKEN) throw new HttpError(503, "authentication is not configured");
}

async function registrationOptions(request: Request, env: Env): Promise<Response> {
  requireAuthConfiguration(env);
  assertBrowserPost(request);
  await assertRateLimit(env, request, "register", 12, 10 * 60);
  const input = await readJsonBody(request, 4 * 1024);
  if (typeof input.setup_token !== "string" || input.setup_token.length > 256) {
    throw new HttpError(400, "setup_token must be a string");
  }
  if (!constantTimeEqualStrings(input.setup_token, env.SETUP_TOKEN ?? "")) {
    throw new HttpError(401, "unauthorized");
  }

  const user = await loadUser(env);
  if (user && user.credentialIds.length > 0) throw new HttpError(409, "passkey is already registered");

  const { rpID } = relyingParty(request);
  const options = await generateRegistrationOptions({
    rpName: "URL Input",
    rpID,
    userName: "owner",
    userID: encoder.encode("owner"),
    userDisplayName: "Owner",
    attestationType: "none",
    authenticatorSelection: {
      residentKey: "required",
      userVerification: "required",
    },
    preferredAuthenticatorType: "localDevice",
  });
  const challengeId = await storeChallenge(env, "registration", options.challenge);
  return json({ challenge_id: challengeId, publicKey: options });
}

async function registrationVerify(request: Request, env: Env): Promise<Response> {
  requireAuthConfiguration(env);
  assertBrowserPost(request);
  await assertRateLimit(env, request, "register", 12, 10 * 60);
  const input = await readJsonBody(request, 64 * 1024);
  const challenge = await consumeChallenge(env, "registration", input.challenge_id);
  const { rpID, origin } = relyingParty(request);

  let verification;
  try {
    verification = await verifyRegistrationResponse({
      response: input.credential as RegistrationResponseJSON,
      expectedChallenge: challenge,
      expectedOrigin: origin,
      expectedRPID: rpID,
      requireUserVerification: true,
    });
  } catch {
    throw new HttpError(400, "passkey verification failed");
  }
  if (!verification.verified || !verification.registrationInfo) throw new HttpError(400, "passkey verification failed");

  const existingUser = await loadUser(env);
  if (existingUser && existingUser.credentialIds.length > 0) throw new HttpError(409, "passkey is already registered");

  const registration = verification.registrationInfo;
  const credential = serializeCredential(
    registration.credential,
    registration.credentialDeviceType,
    registration.credentialBackedUp,
  );
  const now = new Date().toISOString();
  await env.AUTH_KV.put(`credential:${credential.id}`, JSON.stringify(credential));
  await env.AUTH_KV.put(
    userKey,
    JSON.stringify({
      credentialIds: [credential.id],
      createdAt: existingUser?.createdAt ?? now,
      updatedAt: now,
    } satisfies StoredUser),
  );

  const session = await createSession(env, credential.id);
  return json(
    { authenticated: true, csrf_token: session.payload.csrf },
    200,
    sessionHeaders(request, session.value),
  );
}

async function authenticationOptions(request: Request, env: Env): Promise<Response> {
  requireAuthConfiguration(env);
  assertBrowserPost(request);
  await assertRateLimit(env, request, "login", 12, 10 * 60);
  await readJsonBody(request, 4 * 1024);
  const credentials = await loadCredentials(env);
  if (credentials.length === 0) throw new HttpError(404, "passkey is not registered");

  const { rpID } = relyingParty(request);
  const options = await generateAuthenticationOptions({
    rpID,
    allowCredentials: credentials.map((credential) => ({
      id: credential.id,
      transports: credential.transports,
    })),
    userVerification: "required",
  });
  const challengeId = await storeChallenge(env, "authentication", options.challenge);
  return json({ challenge_id: challengeId, publicKey: options });
}

async function authenticationVerify(request: Request, env: Env): Promise<Response> {
  requireAuthConfiguration(env);
  assertBrowserPost(request);
  await assertRateLimit(env, request, "login", 12, 10 * 60);
  const input = await readJsonBody(request, 64 * 1024);
  const challenge = await consumeChallenge(env, "authentication", input.challenge_id);
  const response = input.credential as AuthenticationResponseJSON;
  if (!response || typeof response.id !== "string") throw new HttpError(400, "invalid passkey response");
  const credential = await loadCredential(env, response.id);
  if (!credential) throw new HttpError(401, "unauthorized");
  const { rpID, origin } = relyingParty(request);

  let verification;
  try {
    verification = await verifyAuthenticationResponse({
      response,
      expectedChallenge: challenge,
      expectedOrigin: origin,
      expectedRPID: rpID,
      credential,
      requireUserVerification: true,
    });
  } catch {
    throw new HttpError(400, "passkey verification failed");
  }
  if (!verification.verified) throw new HttpError(401, "unauthorized");

  await updateCredentialCounter(env, credential.id, verification.authenticationInfo.newCounter);
  const session = await createSession(env, credential.id);
  return json(
    { authenticated: true, csrf_token: session.payload.csrf },
    200,
    sessionHeaders(request, session.value),
  );
}

function isHttpUrl(value: string): boolean {
  try {
    const url = new URL(value);
    return (url.protocol === "https:" || url.protocol === "http:") && !url.username && !url.password;
  } catch {
    return false;
  }
}

async function acceptUrl(request: Request, env: Env): Promise<Response> {
  assertBrowserPost(request);
  const session = await requireSession(request, env);
  assertCsrf(request, session);
  await assertRateLimit(env, request, "url", 120, 60 * 60);
  const input = await readJsonBody(request);

  if (typeof input.url !== "string" || input.url.length > 2048 || !isHttpUrl(input.url)) {
    throw new HttpError(400, "url must be an http or https URL");
  }
  if (input.note !== undefined && input.note !== null && typeof input.note !== "string") {
    throw new HttpError(400, "note must be a string");
  }
  if (typeof input.note === "string" && input.note.length > 4000) {
    throw new HttpError(400, "note is too long");
  }
  if (
    input.client_event_id !== undefined
    && (typeof input.client_event_id !== "string" || !/^[A-Za-z0-9_-]{8,100}$/.test(input.client_event_id))
  ) {
    throw new HttpError(400, "client_event_id must be an alphanumeric identifier");
  }

  const normalizedUrl = new URL(input.url).toString();
  const now = new Date().toISOString();
  const event = {
    specversion: "1.0",
    id: crypto.randomUUID(),
    source: "url-input.pwa",
    type: "url.research.requested",
    time: now,
    subject: normalizedUrl,
    data: {
      url: normalizedUrl,
      note: typeof input.note === "string" && input.note.trim() ? input.note.trim() : null,
      client_event_id: input.client_event_id ?? null,
    },
    ingestion: {
      provider: "pwa",
      receivedAt: now,
      auth: {
        authMethod: "webauthn-passkey",
        assurance: "production-single-user",
        subject: session.sub,
        credentialId: session.cred,
      },
    },
  };

  try {
    await env.EVENTS_QUEUE.send(event);
  } catch (error) {
    console.error("queue send failed", error);
    throw new HttpError(500, "queue send failed");
  }

  return json({ event_id: event.id, status: "accepted", url: normalizedUrl }, 202);
}

async function handleApi(request: Request, env: Env, pathname: string): Promise<Response> {
  if (request.method === "GET" && pathname === "/api/auth/state") {
    const user = await loadUser(env);
    const session = await readSession(request, env);
    const sessionIsValid = session !== null && (await loadCredential(env, session.cred)) !== null;
    return json({
      authenticated: sessionIsValid,
      registration_required: !user || user.credentialIds.length === 0,
      csrf_token: sessionIsValid ? session.csrf : null,
    });
  }

  if (request.method !== "POST") throw new HttpError(405, "method not allowed");

  switch (pathname) {
    case "/api/auth/register/options":
      return registrationOptions(request, env);
    case "/api/auth/register/verify":
      return registrationVerify(request, env);
    case "/api/auth/login/options":
      return authenticationOptions(request, env);
    case "/api/auth/login/verify":
      return authenticationVerify(request, env);
    case "/api/auth/logout": {
      assertBrowserPost(request);
      const headers = new Headers();
      headers.append("set-cookie", sessionCookie(request, "", 0));
      return json({ authenticated: false }, 200, headers);
    }
    case "/api/urls":
      return acceptUrl(request, env);
    default:
      throw new HttpError(404, "not found");
  }
}

function decodeBase64(value: string): Uint8Array<ArrayBuffer> {
  const binary = atob(value);
  const output = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) output[i] = binary.charCodeAt(i);
  return output;
}

function staticAsset(request: Request, pathname: string): Response | null {
  const isGetLike = request.method === "GET" || request.method === "HEAD";
  if (!isGetLike) return null;

  if (pathname === "/" || pathname === "/share") {
    return assetResponse(indexHtml, "text/html; charset=utf-8", request, "no-cache", true);
  }
  if (pathname === "/app.js") {
    return assetResponse(appJs, "text/javascript; charset=utf-8", request, "no-cache");
  }
  if (pathname === "/style.css") {
    return assetResponse(styleCss, "text/css; charset=utf-8", request, "public, max-age=3600");
  }
  if (pathname === "/sw.js") {
    return assetResponse(serviceWorkerJs, "text/javascript; charset=utf-8", request, "no-cache");
  }
  if (pathname === "/manifest.webmanifest") {
    return assetResponse(manifestJson, "application/manifest+json; charset=utf-8", request, "no-cache");
  }
  if (pathname === "/icon.svg") {
    return assetResponse(iconSvg, "image/svg+xml", request, "public, max-age=86400");
  }
  if (pathname === "/icon-192.png") {
    return assetResponse(decodeBase64(icon192Base64), "image/png", request, "public, max-age=86400");
  }
  if (pathname === "/icon-512.png") {
    return assetResponse(decodeBase64(icon512Base64), "image/png", request, "public, max-age=86400");
  }
  return null;
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    try {
      const url = new URL(request.url);
      if (request.method === "GET" && url.pathname === "/health") {
        return json({ ok: true });
      }

      const staticResponse = staticAsset(request, url.pathname);
      if (staticResponse) return staticResponse;

      if (url.pathname.startsWith("/api/")) {
        return await handleApi(request, env, url.pathname);
      }

      throw new HttpError(404, "not found");
    } catch (error) {
      if (error instanceof HttpError) {
        return json({ error: error.message }, error.status);
      }
      console.error("request failed", error);
      return json({ error: "internal error" }, 500);
    }
  },
};
