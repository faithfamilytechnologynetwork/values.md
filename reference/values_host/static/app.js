// The page. Everything from a package, a model or a tool is put into the page as text, with
// textContent, and never as markup.
"use strict";

const state = {
  offers: new Map(), // each offer by its identifier
  packages: new Map(), // each package's offer by its folder
  mostPanes: 5,
  off: null, // the message shown while live chat is switched off
  panes: [], // the panes shown, in order: {id, head, parts}
  live: false, // the service holds a conversation for these panes
  started: false, // a message has been sent in that conversation
  busy: false,
};

const LOST = "The connection to the service was lost before this pane finished.";

function byId(id) {
  return document.getElementById(id);
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

// A link the service built from its own settings, which are https addresses. Anything else is
// shown as text.
function link(text, url) {
  if (typeof url !== "string" || !url.startsWith("https://")) return element("span", null, text);
  const anchor = element("a", null, text);
  anchor.href = url;
  anchor.rel = "noopener noreferrer";
  return anchor;
}

function status(text) {
  byId("status").textContent = text;
}

async function readJson(response) {
  try {
    return await response.json();
  } catch {
    return { message: `The service answered with an error (HTTP ${response.status}).` };
  }
}

function post(path, body) {
  return fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    cache: "no-store",
  });
}

// Start.

async function load() {
  let data;
  try {
    const response = await fetch("/api/offers", { cache: "no-store" });
    if (!response.ok) throw new Error(String(response.status));
    data = await response.json();
  } catch {
    status("The service could not list what it offers. Reload the page to try again.");
    return;
  }
  for (const offer of data.offers) {
    state.offers.set(offer.id, offer);
    if (offer.kind === "package") state.packages.set(offer.folder, offer);
  }
  state.mostPanes = data.most_panes;
  state.off = data.off;
  byId("idle-minutes").textContent = String(data.idle_minutes);
  if (data.operator) {
    byId("operator").textContent = data.operator;
    byId("run-by").hidden = false;
  }
  byId("repository").replaceChildren(link("the project's repository", data.repository));
  if (data.commit) {
    byId("commit").replaceChildren(link(data.commit.sha, data.commit.url));
    byId("serving").hidden = false;
  }
  fillChooser(data);
  state.panes = data.first.map((id) => ({ id }));
  renderPanes();
  if (state.off) status(state.off);
}

function fillChooser(data) {
  const choice = byId("choice");
  for (const offer of data.offers) {
    const option = element("option", null, offer.name);
    option.value = offer.id;
    choice.append(option);
  }
  choice.addEventListener("change", showDetails);
  showDetails();
  const refused = byId("refused");
  for (const item of data.refused) {
    const why =
      item.outcome === "invalid"
        ? `refused: it breaks ${item.rules.join(", ")}`
        : "it targets a later version of the standard, which this service cannot judge";
    refused.append(element("li", null, `${item.folder}: ${why}`));
  }
  byId("refused-box").hidden = data.refused.length === 0;
}

// What the visitor is shown before a pane is added.

function showDetails() {
  const details = byId("details");
  details.replaceChildren();
  const offer = state.offers.get(byId("choice").value);
  if (!offer) return;
  if (offer.kind === "plain") {
    details.append(element("p", null, offer.head.lines[0]));
    return;
  }
  if (offer.kind === "declared") details.append(element("p", "gives-up", offer.gives_up));
  const pkg = state.packages.get(offer.folder);
  const list = element("dl");
  const add = (term, content) => {
    list.append(element("dt", null, term));
    const description = element("dd");
    if (typeof content === "string") description.textContent = content;
    else description.append(content);
    list.append(description);
  };
  add("Name", pkg.name);
  add("Description", pkg.description);
  add("Steward", pkg.steward.name);
  add("Kind of claim", pkg.steward.claim);
  add("Steward's address", pkg.steward.url || "not given");
  add("Version", pkg.version || "not given");
  add("Source", link(pkg.source.path, pkg.source.url));
  add("Tools it declares", lines(pkg.servers.map(serverText), "none"));
  add("Models it declares", lines(pkg.models.map(modelText), "none"));
  if (pkg.browser) add("In the collection's browser", link(pkg.name, pkg.browser));
  details.append(list);
}

function serverText(server) {
  if (server.local) return `${server.name}: a local server, which this service does not start`;
  return `${server.name}: ${server.type}, at ${server.url}`;
}

function modelText(model) {
  const parts = [
    `provider ${model.provider}, base ${model.base}, adapter ${model.adapter}, prompt: ${model.prompt || "not given"}`,
  ];
  if (model.description) parts.push(model.description);
  parts.push(model.offered ? "Offered here as a pane of its own, without the prompt." : "Not offered here.");
  return parts.join("\n");
}

function lines(texts, none) {
  if (texts.length === 0) return element("span", null, none);
  const list = element("ul");
  for (const text of texts) list.append(element("li", null, text));
  return list;
}

// The panes.

function renderPanes() {
  const container = byId("panes");
  const switcher = byId("switcher");
  container.replaceChildren();
  switcher.replaceChildren();
  state.panes.forEach((shown, index) => {
    const offer = state.offers.get(shown.id);
    const root = element("article", "pane");
    const head = element("header", "pane-head");
    const actions = element("div", "pane-actions");
    const sentButton = element("button", null, "What was sent");
    const removeButton = element("button", null, "Remove");
    sentButton.type = "button";
    removeButton.type = "button";
    sentButton.addEventListener("click", () => showSent(index));
    removeButton.addEventListener("click", () => removePane(index));
    actions.append(sentButton, removeButton);
    const sentView = element("div", "sent-view");
    sentView.hidden = true;
    const transcript = element("div", "transcript");
    if (offer.kind === "declared") transcript.append(element("p", "gives-up", offer.gives_up));
    root.append(head, actions, sentView, transcript);
    container.append(root);
    shown.parts = { root, head, transcript, sentView, removeButton };
    fillHead(shown, shown.head || offer.head);
    const tab = element("button", null, `${index + 1}. ${offer.head.title}`);
    tab.type = "button";
    tab.addEventListener("click", () => root.scrollIntoView({ behavior: "smooth", block: "nearest", inline: "start" }));
    switcher.append(tab);
  });
  updateControls();
}

function fillHead(shown, head) {
  const node = shown.parts.head;
  node.replaceChildren(element("h2", null, head.title));
  for (const line of head.lines) node.append(element("p", null, line));
  if (head.source) {
    const source = element("p", null, "Source: ");
    source.append(link(head.source.path, head.source.url));
    node.append(source);
  }
  if (head.tools.length > 0) {
    const tools = element("ul", "tools");
    for (const line of head.tools) tools.append(element("li", null, line));
    node.append(tools);
  }
}

function addPane() {
  const id = byId("choice").value;
  if (state.busy || state.panes.length >= state.mostPanes || !state.offers.has(id)) return;
  state.panes.push({ id });
  panesChanged();
}

function removePane(index) {
  if (state.busy || state.panes.length <= 1) return;
  state.panes.splice(index, 1);
  panesChanged();
}

// A change to the panes starts a new conversation in every pane, at the next message.
function panesChanged() {
  const started = state.started;
  state.live = false;
  state.started = false;
  for (const shown of state.panes) delete shown.head;
  renderPanes();
  status(started ? "The panes changed, so a new conversation starts in every pane." : "");
}

// The service let the conversation go: the panes stay, and the next message starts a new one.
function conversationEnded() {
  state.live = false;
  state.started = false;
  for (const shown of state.panes) {
    shown.parts.transcript.replaceChildren();
    shown.parts.sentView.hidden = true;
  }
}

function updateControls() {
  const full = state.panes.length >= state.mostPanes;
  byId("add").disabled = state.busy || full;
  byId("choice").disabled = state.busy;
  byId("send").disabled = state.busy || Boolean(state.off);
  for (const shown of state.panes) shown.parts.removeButton.disabled = state.busy || state.panes.length <= 1;
}

function setBusy(busy) {
  state.busy = busy;
  updateControls();
}

// A message.

async function send(event) {
  event.preventDefault();
  const box = byId("message");
  const text = box.value;
  if (state.busy || state.off || !text.trim()) return;
  setBusy(true);
  try {
    if (!state.live && !(await startConversation())) return;
    status("");
    await turn(text, box);
  } catch {
    status("The connection to the service was lost. Try again.");
  } finally {
    setBusy(false);
  }
}

async function startConversation() {
  status("Setting up the panes…");
  const response = await post("/api/conversation", { panes: state.panes.map((shown) => shown.id) });
  const data = await readJson(response);
  if (!response.ok) {
    status(data.message);
    return false;
  }
  data.panes.forEach((head, index) => {
    state.panes[index].head = head;
    fillHead(state.panes[index], head);
  });
  state.live = true;
  state.started = false;
  return true;
}

async function turn(text, box) {
  const response = await post("/api/turn", { text });
  if (!response.ok) {
    const data = await readJson(response);
    if (data.ended) conversationEnded();
    status(data.message);
    return;
  }
  const first = !state.started;
  state.started = true;
  box.value = "";
  const waiting = state.panes.map((shown) => {
    shown.parts.transcript.append(message("You", text, "user"));
    const pending = element("p", "pending", "Waiting for this pane's answer…");
    shown.parts.transcript.append(pending);
    return pending;
  });
  // A conversation's first message brings the panes into view, so the answers are what the
  // visitor sees.
  if (first) byId("window").scrollIntoView({ block: "start" });
  let done = false;
  try {
    for await (const line of jsonLines(response)) {
      if (line.done) done = true;
      else showOutcome(line, waiting[line.pane]);
    }
  } finally {
    if (!done) {
      for (const pending of waiting) if (pending.isConnected) pending.replaceWith(element("p", "stopped", LOST));
      status(LOST);
    }
  }
}

async function* jsonLines(response) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += decoder.decode(value, { stream: true });
    let end;
    while ((end = buffer.indexOf("\n")) >= 0) {
      const line = buffer.slice(0, end);
      buffer = buffer.slice(end + 1);
      if (line) yield JSON.parse(line);
    }
  }
}

function showOutcome(line, pending) {
  const shown = state.panes[line.pane];
  shown.head = line.head;
  fillHead(shown, line.head);
  const nodes = line.notices.map((notice) => element("p", "notice", notice));
  for (const use of line.tools) nodes.push(toolUse(use));
  if (line.reply) nodes.push(message("Model", line.reply.text ?? "(The model sent a reply with no text.)", "model"));
  if (line.stopped) nodes.push(element("p", "stopped", `This pane stopped. ${line.stopped}`));
  pending.replaceWith(...nodes);
}

function message(who, text, className) {
  const node = element("div", `message ${className}`);
  node.append(element("p", "who", who), element("p", "text", text));
  return node;
}

function toolUse(use) {
  const node = element("details", use.failed ? "tool failed" : "tool");
  const server = use.server ? `, to the server ${use.server}` : "";
  node.append(element("summary", null, `Tool call: ${use.name}${server}${use.failed ? " (failed)" : ""}`));
  node.append(element("p", "label", "Arguments"), element("pre", null, use.arguments));
  node.append(element("p", "label", "What came back"), element("pre", null, use.result));
  return node;
}

// What a pane's model was last sent, exactly.

async function showSent(index) {
  const view = state.panes[index].parts.sentView;
  if (!view.hidden) {
    view.hidden = true;
    return;
  }
  view.replaceChildren();
  if (!state.live) {
    view.append(element("p", null, "Nothing has been sent from this pane yet."));
    view.hidden = false;
    return;
  }
  let response;
  try {
    response = await fetch(`/api/sent/${index}`, { cache: "no-store" });
  } catch {
    status("The connection to the service was lost. Try again.");
    return;
  }
  const data = await readJson(response);
  if (!response.ok) {
    if (data.ended) conversationEnded();
    status(data.message);
    return;
  }
  if (data.sent === null) view.append(element("p", null, "Nothing has been sent from this pane yet."));
  else view.append(...sentParts(data.sent));
  view.hidden = false;
}

function sentParts(sent) {
  const parts = [element("h3", null, "What this pane's model was last sent")];
  const settings = {};
  for (const [key, value] of Object.entries(sent)) {
    if (!["model", "messages", "tools"].includes(key)) settings[key] = value;
  }
  parts.push(element("p", "label", "Model"), element("pre", null, sent.model));
  parts.push(element("p", "label", "Generation settings"), element("pre", null, JSON.stringify(settings, null, 2)));
  parts.push(element("p", "label", "Tools"), element("pre", null, sent.tools ? JSON.stringify(sent.tools, null, 2) : "none"));
  sent.messages.forEach((each, number) => {
    parts.push(element("p", "label", `Message ${number + 1}: ${each.role}`));
    if (Array.isArray(each.content)) {
      each.content.forEach((block, place) => {
        parts.push(element("p", "label", `Block ${place + 1}, ${block.type}`), element("pre", null, block.text));
      });
    } else if (each.content !== null && each.content !== undefined) {
      parts.push(element("pre", null, each.content));
    }
    if (each.tool_calls) parts.push(element("p", "label", "Tool calls"), element("pre", null, JSON.stringify(each.tool_calls, null, 2)));
    if (each.tool_call_id) parts.push(element("p", "label", `In answer to the tool call ${each.tool_call_id}`));
  });
  return parts;
}

// The controls.

byId("add").addEventListener("click", addPane);
byId("compose").addEventListener("submit", send);
byId("message").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) byId("compose").requestSubmit();
});
load();
