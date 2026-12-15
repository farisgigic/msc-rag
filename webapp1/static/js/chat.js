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
  const client = window.matchMedia("(max-width: 760px)").matches ? "mobile" : "desktop";
  let chatSessionId = null;
  let busy = false;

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
    el.scrollIntoView({ block: "end", behavior: "smooth" });
    return el;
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
    const pending = addMessage("msg-bot", textNode("Tražim odgovor u dokumentima"));
    pending.firstChild.classList.add("typing");
    const slowTimer = setTimeout(() => { status.textContent = "Još radim — ponekad odgovor potraje do 20 sekundi."; }, 8000);
    try {
      const res = await post("/api/chat", { question, chat_session_id: chatSessionId, scenario_id: scenarioId, client });
      chatSessionId = res.chat_session_id;
      pending.innerHTML = res.answer_html; // sanitized on the server (Markdown with raw HTML disabled)
      if (res.failed) pending.classList.add("msg-error");
      if (res.uncertain) pending.classList.add("msg-uncertain");
      if (res.sources && res.sources.length) {
        const src = document.createElement("div");
        src.className = "msg-sources";
        src.append("Izvori: ");
        res.sources.forEach((s, i) => {
          if (i) src.append("; ");
          if (s.url) {  // official document on ibu.edu.ba (opens the original, not our copy)
            const a = document.createElement("a");
            a.href = s.url;
            a.target = "_blank";
            a.rel = "noopener noreferrer";
            a.textContent = s.label;
            a.title = "Otvori zvanični dokument";
            src.append(a);
          } else {
            src.append(s.label);
          }
        });
        pending.appendChild(src);
      }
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
      input.focus();
    }
  });

  // Example questions: one click asks them
  document.querySelectorAll(".example").forEach((b) => b.addEventListener("click", () => {
    if (busy) return;
    input.value = b.textContent;
    form.requestSubmit();
  }));

  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); }
  });
})();
