// Chat page: send questions, show answers (server-rendered, sanitized HTML), collect feedback.
(function () {
  "use strict";
  const form = document.getElementById("chat-form");
  if (!form) return;
  const box = document.getElementById("messages");
  const input = document.getElementById("question");
  const sendBtn = document.getElementById("send");
  const status = document.getElementById("status");
  const csrf = document.querySelector('meta[name="csrf-token"]').content;
  const scenarioId = form.dataset.scenario || null;
  const mobile = window.matchMedia("(max-width: 760px)");
  const client = mobile.matches ? "mobile" : "desktop";
  const help = document.getElementById("chat-help");
  if (help && mobile.matches) help.open = false;  // tips stay one tap away on small screens
  let chatSessionId = form.dataset.session || null;  // the restored chat continues (server-rendered history)
  let busy = false;

  function appendDocLinks(parent, docs, className, prefix) {
    if (!docs || !docs.length) return;
    const box = document.createElement("div");
    box.className = className;
    box.append(prefix);
    docs.forEach((s, i) => {
      if (i) box.append("; ");
      if (s.url) {  // official document on ibu.edu.ba (opens the original, not our copy)
        const a = document.createElement("a");
        a.href = s.url;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.textContent = s.label;
        a.title = "Otvori zvanični dokument";
        box.append(a);
      } else {
        box.append(s.label);
      }
    });
    parent.appendChild(box);
  }
  async function post(url, body) {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
      body: JSON.stringify(body),
      credentials: "same-origin",
    });
    let data = {};
    try { data = await res.json(); } catch (_) { /* non-JSON error */ }
    if (!res.ok) {
      const err = new Error(typeof data.detail === "string" ? data.detail : "Greška (" + res.status + ").");
      err.status = res.status;
      throw err;
    }
    return data;
  }

  function addMessage(cls, contentNode) {
    const el = document.createElement("div");
    el.className = "msg " + cls;
    el.appendChild(contentNode);
    box.appendChild(el);
    scrollToEnd();
    return el;
  }

  function scrollToEnd() {  // only the message list scrolls, never the page (mobile keyboards)
    box.scrollTo({ top: box.scrollHeight, behavior: "smooth" });
  }

  function autoGrow() {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 160) + "px";
  }

  function textNode(text) {
    const p = document.createElement("p");
    p.textContent = text;
    return p;
  }

  function addFeedback(container, interactionId) {
    const tpl = document.getElementById("feedback-template");
    const fbForm = tpl.content.firstElementChild.cloneNode(true);
    // unique input names per answer
    fbForm.querySelectorAll("input").forEach((r) => { r.dataset.field = r.name; r.name = r.name + "-" + interactionId; });
    const pick = (field) => {
      const el = fbForm.querySelector('input[data-field="' + field + '"]:checked');
      return el ? el.value : null;
    };
    // "Šta nije u redu?" only when the answer was not fully good
    const issuesBox = fbForm.querySelector(".fb-issues");
    fbForm.addEventListener("change", () => {
      const r = pick("resolved"), c = pick("correct");
      issuesBox.hidden = !((r && r !== "yes") || c === "partly" || c === "no");
      if (issuesBox.hidden) issuesBox.querySelectorAll("input").forEach((i) => { i.checked = false; });
    });
    fbForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const body = {
        interaction_id: interactionId,
        resolved: pick("resolved"),
        correct: pick("correct"),
        issues: [...fbForm.querySelectorAll('input[data-field="issues"]:checked')].map((i) => i.value),
        alternative: pick("alternative"),
        comment: fbForm.querySelector("textarea[name=comment]").value.trim() || null,
      };
      const btn = fbForm.querySelector("button");
      btn.disabled = true;
      try {
        const res = await post("/api/feedback", body);
        const done = document.createElement("p");
        done.className = "fb-done";
        done.textContent = "Hvala na ocjeni!" + (res.points_awarded ? " +" + res.points_awarded + " bodova" : "") +
          (res.scenario_completed ? " · Scenarij završen." : "");
        fbForm.replaceWith(done);
      } catch (err) {
        btn.disabled = false;
        status.textContent = err.message;
      }
    });
    container.appendChild(fbForm);
    scrollToEnd();
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (busy) return;
    const question = input.value.trim();
    if (!question) return;
    busy = true;
    sendBtn.disabled = true;
    addMessage("msg-user", textNode(question));
    input.value = "";
    autoGrow();
    const pending = addMessage("msg-bot", textNode("Tražim odgovor u dokumentima"));
    pending.firstChild.classList.add("typing");
    const slowTimer = setTimeout(() => { status.textContent = "Još radim — ponekad odgovor potraje do 20 sekundi."; }, 8000);
    try {
      const res = await post("/api/chat", { question, chat_session_id: chatSessionId, scenario_id: scenarioId, client });
      chatSessionId = res.chat_session_id;
      // "Novi razgovor" opened /chat?new=1; once it has a question, a reload must show this chat, not an empty one
      if (new URLSearchParams(location.search).has("new")) history.replaceState(null, "", location.pathname);
      pending.innerHTML = res.answer_html; // sanitized on the server (Markdown with raw HTML disabled)
      if (res.failed) pending.classList.add("msg-error");
      if (res.uncertain) pending.classList.add("msg-uncertain");
      appendDocLinks(pending, res.sources, "msg-sources", "Izvori: ");
      // with a refusal: the closest documents, clearly not presented as the basis of an answer
      appendDocLinks(pending, res.related, "msg-related", "Možda vam pomognu ovi dokumenti (ne sadrže nužno odgovor): ");
      if (!res.failed) addFeedback(pending, res.interaction_id);
      status.textContent = res.points_awarded ? "+" + res.points_awarded + " bodova" : "";
    } catch (err) {
      pending.replaceChildren(textNode(err.message));
      pending.classList.add("msg-error");
      status.textContent = "";
      if (err.status === 401) window.location.href = "/";
    } finally {
      clearTimeout(slowTimer);
      busy = false;
      sendBtn.disabled = false;
      if (!mobile.matches) input.focus();  // on phones, focusing reopens the keyboard over the answer
    }
  });

  // Restored history: rating forms for answers that were not rated yet, and start at the latest message
  document.querySelectorAll(".fb-slot").forEach((slot) => {
    const parent = slot.parentElement;
    slot.remove();
    addFeedback(parent, slot.dataset.interaction);
  });
  box.scrollTop = box.scrollHeight;

  // Example questions: one click asks them
  document.querySelectorAll(".example").forEach((b) => b.addEventListener("click", () => {
    if (busy) return;
    input.value = b.textContent;
    if (help && mobile.matches) help.open = false;
    form.requestSubmit();
  }));

  input.addEventListener("input", autoGrow);
  input.addEventListener("keydown", (e) => {
    // Enter sends on desktop; on phones Enter is a new line and the button sends
    if (e.key === "Enter" && !e.shiftKey && !mobile.matches) { e.preventDefault(); form.requestSubmit(); }
  });
})();
