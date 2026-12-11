(() => {
  const authStatus = document.querySelector("#auth-status");
  const registerPanel = document.querySelector("#register-panel");
  const setupTokenInput = document.querySelector("#setup-token");
  const registerButton = document.querySelector("#register-button");
  const loginButton = document.querySelector("#login-button");
  const logoutButton = document.querySelector("#logout-button");
  const urlForm = document.querySelector("#url-form");
  const urlInput = document.querySelector("#url-input");
  const noteInput = document.querySelector("#note-input");
  const saveButton = document.querySelector("#save-button");
  const flushButton = document.querySelector("#flush-button");
  const outboxCount = document.querySelector("#outbox-count");
  const outboxList = document.querySelector("#outbox-list");
  const sharedNotice = document.querySelector("#shared-notice");
  const statusNode = document.querySelector("#status");

  const state = {
    authenticated: false,
    registrationRequired: false,
    csrfToken: null,
    flushing: false,
  };

  function setStatus(message, isError = false) {
    statusNode.textContent = message;
    statusNode.classList.toggle("error", isError);
  }

  function base64urlToBuffer(value) {
    const base64 = value.replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64.padEnd(Math.ceil(base64.length / 4) * 4, "=");
    const binary = atob(padded);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
    return bytes.buffer;
  }

  function bufferToBase64url(buffer) {
    const bytes = new Uint8Array(buffer);
    let binary = "";
    for (const byte of bytes) binary += String.fromCharCode(byte);
    return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
  }

  function decodeCreationOptions(publicKey) {
    const converted = structuredClone(publicKey);
    converted.challenge = base64urlToBuffer(converted.challenge);
    converted.user.id = base64urlToBuffer(converted.user.id);
    for (const credential of converted.excludeCredentials ?? []) {
      credential.id = base64urlToBuffer(credential.id);
    }
    return converted;
  }

  function decodeRequestOptions(publicKey) {
    const converted = structuredClone(publicKey);
    converted.challenge = base64urlToBuffer(converted.challenge);
    for (const credential of converted.allowCredentials ?? []) {
      credential.id = base64urlToBuffer(credential.id);
    }
    return converted;
  }

  function credentialToJSON(credential) {
    const json = {
      id: credential.id,
      rawId: bufferToBase64url(credential.rawId),
      type: credential.type,
      response: {
        clientDataJSON: bufferToBase64url(credential.response.clientDataJSON),
      },
      clientExtensionResults: credential.getClientExtensionResults(),
    };
    if (credential.authenticatorAttachment) json.authenticatorAttachment = credential.authenticatorAttachment;
    if (credential.response.attestationObject) {
      json.response.attestationObject = bufferToBase64url(credential.response.attestationObject);
      if (typeof credential.response.getTransports === "function") {
        json.response.transports = credential.response.getTransports();
      }
    }
    if (credential.response.authenticatorData) {
      json.response.authenticatorData = bufferToBase64url(credential.response.authenticatorData);
      json.response.signature = bufferToBase64url(credential.response.signature);
      if (credential.response.userHandle) json.response.userHandle = bufferToBase64url(credential.response.userHandle);
    }
    return json;
  }

  async function parseResponse(response) {
    const text = await response.text();
    let body = null;
    try {
      body = text ? JSON.parse(text) : null;
    } catch {
      body = null;
    }
    if (!response.ok) {
      throw new Error(body?.error ?? `HTTP ${response.status}`);
    }
    return body;
  }

  async function postJSON(path, body, includeCsrf = true) {
    const headers = { "content-type": "application/json" };
    if (includeCsrf && state.csrfToken) headers["x-csrf-token"] = state.csrfToken;
    return parseResponse(await fetch(path, {
      method: "POST",
      headers,
      body: JSON.stringify(body),
      credentials: "same-origin",
    }));
  }

  function openOutboxDB() {
    return new Promise((resolve, reject) => {
      const request = indexedDB.open("url-input", 1);
      request.onupgradeneeded = () => {
        const db = request.result;
        if (!db.objectStoreNames.contains("outbox")) {
          db.createObjectStore("outbox", { keyPath: "id" });
        }
      };
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
  }

  function readShareRecord(key) {
    try {
      return JSON.parse(localStorage.getItem(key) ?? "null");
    } catch {
      return null;
    }
  }

  function requestAsPromise(request) {
    return new Promise((resolve, reject) => {
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
  }

  async function addOutboxEntry(entry) {
    const db = await openOutboxDB();
    try {
      await new Promise((resolve, reject) => {
        const transaction = db.transaction("outbox", "readwrite");
        transaction.objectStore("outbox").put(entry);
        transaction.oncomplete = resolve;
        transaction.onerror = () => reject(transaction.error);
      });
    } finally {
      db.close();
    }
  }

  async function deleteOutboxEntry(id) {
    const db = await openOutboxDB();
    try {
      await new Promise((resolve, reject) => {
        const transaction = db.transaction("outbox", "readwrite");
        transaction.objectStore("outbox").delete(id);
        transaction.oncomplete = resolve;
        transaction.onerror = () => reject(transaction.error);
      });
    } finally {
      db.close();
    }
  }

  async function updateOutboxEntry(entry) {
    await addOutboxEntry(entry);
  }

  async function listOutboxEntries() {
    const db = await openOutboxDB();
    try {
      const transaction = db.transaction("outbox", "readonly");
      const entries = await requestAsPromise(transaction.objectStore("outbox").getAll());
      return entries.sort((left, right) => left.createdAt.localeCompare(right.createdAt));
    } finally {
      db.close();
    }
  }

  async function renderOutbox() {
    const entries = await listOutboxEntries();
    outboxCount.textContent = String(entries.length);
    outboxList.replaceChildren(...entries.slice(0, 5).map((entry) => {
      const item = document.createElement("li");
      const url = document.createElement("div");
      url.textContent = entry.url;
      item.append(url);
      if (entry.lastError) {
        const error = document.createElement("div");
        error.className = "error";
        error.textContent = entry.lastError;
        item.append(error);
      }
      return item;
    }));
  }

  function normalizeUrl(value) {
    try {
      const url = new URL(value);
      if (url.protocol !== "https:" && url.protocol !== "http:") return null;
      return url.toString();
    } catch {
      return null;
    }
  }

  function extractUrl(...values) {
    for (const value of values) {
      if (!value) continue;
      const match = value.match(/https?:\/\/[^\s<>()"']+/i);
      if (!match) continue;
      return normalizeUrl(match[0].replace(/[.,;!?()\[\]{}"'<>]+$/g, ""));
    }
    return null;
  }

  async function flushOutbox() {
    if (state.flushing) return;
    state.flushing = true;
    flushButton.disabled = true;
    try {
      const entries = await listOutboxEntries();
      if (entries.length === 0) return;
      if (!state.authenticated) {
        setStatus("Sign in before sending waiting URLs.", true);
        return;
      }
      let sent = 0;
      for (const entry of entries) {
        try {
          await postJSON("/api/urls", {
            url: entry.url,
            note: entry.note,
            client_event_id: entry.id,
          });
          await deleteOutboxEntry(entry.id);
          if (entry.shareKey) {
            localStorage.setItem(`share:${entry.shareKey}`, JSON.stringify({ id: entry.id, status: "sent" }));
          }
          sent += 1;
        } catch (error) {
          entry.attempts = (entry.attempts ?? 0) + 1;
          entry.lastError = error instanceof Error ? error.message : String(error);
          await updateOutboxEntry(entry);
          if (/unauthorized|csrf|sign/i.test(entry.lastError)) break;
        }
      }
      await renderOutbox();
      const remaining = (await listOutboxEntries()).length;
      if (sent > 0 && remaining === 0) setStatus(`Sent ${sent} URL${sent === 1 ? "" : "s"}.`);
      else if (sent > 0) setStatus(`Sent ${sent}; ${remaining} still waiting.`);
      else setStatus("Nothing could be sent yet.", true);
    } finally {
      state.flushing = false;
      flushButton.disabled = false;
    }
  }

  async function refreshAuthState() {
    const auth = await parseResponse(await fetch("/api/auth/state", { credentials: "same-origin" }));
    state.authenticated = auth.authenticated;
    state.registrationRequired = auth.registration_required;
    state.csrfToken = auth.csrf_token ?? null;

    registerPanel.hidden = state.authenticated || !state.registrationRequired;
    loginButton.hidden = state.authenticated || state.registrationRequired;
    logoutButton.hidden = !state.authenticated;
    saveButton.disabled = false;

    if (state.authenticated) authStatus.textContent = "Signed in with a passkey.";
    else if (state.registrationRequired) authStatus.textContent = "Create this device's passkey once.";
    else authStatus.textContent = "Sign in with this device's passkey.";
  }

  async function registerPasskey() {
    if (!window.PublicKeyCredential || !navigator.credentials) {
      setStatus("This browser does not support passkeys.", true);
      return;
    }
    registerButton.disabled = true;
    setStatus("Creating passkey…");
    try {
      const setupToken = setupTokenInput.value.trim();
      if (!setupToken) throw new Error("Enter the setup token.");
      const optionsResponse = await postJSON("/api/auth/register/options", { setup_token: setupToken }, false);
      const credential = await navigator.credentials.create({
        publicKey: decodeCreationOptions(optionsResponse.publicKey),
      });
      if (!credential) throw new Error("Passkey creation was cancelled.");
      const verified = await postJSON("/api/auth/register/verify", {
        challenge_id: optionsResponse.challenge_id,
        credential: credentialToJSON(credential),
      }, false);
      state.csrfToken = verified.csrf_token;
      setupTokenInput.value = "";
      setStatus("Passkey created.");
      await refreshAuthState();
      await flushOutbox();
    } catch (error) {
      setStatus(error instanceof Error ? error.message : String(error), true);
    } finally {
      registerButton.disabled = false;
    }
  }

  async function loginPasskey() {
    loginButton.disabled = true;
    setStatus("Waiting for passkey…");
    try {
      const optionsResponse = await postJSON("/api/auth/login/options", {}, false);
      const credential = await navigator.credentials.get({
        publicKey: decodeRequestOptions(optionsResponse.publicKey),
      });
      if (!credential) throw new Error("Passkey sign-in was cancelled.");
      const verified = await postJSON("/api/auth/login/verify", {
        challenge_id: optionsResponse.challenge_id,
        credential: credentialToJSON(credential),
      }, false);
      state.csrfToken = verified.csrf_token;
      setStatus("Signed in.");
      await refreshAuthState();
      await flushOutbox();
    } catch (error) {
      setStatus(error instanceof Error ? error.message : String(error), true);
    } finally {
      loginButton.disabled = false;
    }
  }

  async function logout() {
    await postJSON("/api/auth/logout", {});
    state.authenticated = false;
    state.csrfToken = null;
    await refreshAuthState();
    setStatus("Signed out.");
  }

  async function queueUrl(url, note, id = crypto.randomUUID(), shareKey = null) {
    await addOutboxEntry({
      id,
      url,
      note,
      shareKey,
      createdAt: new Date().toISOString(),
      attempts: 0,
      lastError: null,
    });
    await renderOutbox();
  }

  async function handleSharedTarget() {
    if (location.pathname !== "/share") return;
    const params = new URLSearchParams(location.search);
    const sharedUrl = extractUrl(params.get("url"), params.get("text"));
    if (!sharedUrl) {
      sharedNotice.hidden = false;
      sharedNotice.textContent = "The shared content did not contain an HTTP or HTTPS URL.";
      return;
    }

    const shareMaterial = `${params.get("url") ?? ""}\n${params.get("text") ?? ""}\n${params.get("title") ?? ""}`;
    const shareKey = bufferToBase64url(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(shareMaterial)));
    const stored = readShareRecord(`share:${shareKey}`);
    if (stored?.status === "sent") {
      sharedNotice.hidden = false;
      sharedNotice.textContent = "This shared URL was already sent.";
      urlInput.value = sharedUrl;
      return;
    }

    const id = stored?.id ?? crypto.randomUUID();
    const textWithoutUrl = (params.get("text") ?? "").replace(sharedUrl, "").trim();
    const note = [params.get("title"), textWithoutUrl].filter(Boolean).join("\n").slice(0, 4000);
    urlInput.value = sharedUrl;
    noteInput.value = note;
    sharedNotice.hidden = false;
    sharedNotice.textContent = "Shared URL received. It is in the outbox.";
    localStorage.setItem(`share:${shareKey}`, JSON.stringify({ id, status: "pending" }));
    await queueUrl(sharedUrl, note, id, shareKey);
  }

  urlForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const url = normalizeUrl(urlInput.value.trim());
    if (!url) {
      setStatus("Enter an HTTP or HTTPS URL.", true);
      return;
    }
    await queueUrl(url, noteInput.value.trim().slice(0, 4000));
    urlForm.reset();
    setStatus("URL is in the outbox.");
    await flushOutbox();
  });

  registerButton.addEventListener("click", registerPasskey);
  loginButton.addEventListener("click", loginPasskey);
  logoutButton.addEventListener("click", logout);
  flushButton.addEventListener("click", flushOutbox);
  window.addEventListener("online", flushOutbox);

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }

  (async () => {
    try {
      await refreshAuthState();
    } catch (error) {
      authStatus.textContent = "Sign-in state could not be loaded.";
      setStatus(error instanceof Error ? error.message : String(error), true);
    }
    await handleSharedTarget();
    await renderOutbox();
    await flushOutbox();
  })();
})();
