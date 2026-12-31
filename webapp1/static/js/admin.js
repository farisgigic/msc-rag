// Admin student management: open/close the add, edit and delete dialogs and fill them from the row's data.
(function () {
  "use strict";

  function fill(dialog, data) {
    dialog.querySelectorAll("[data-field]").forEach((el) => { el.textContent = data[el.dataset.field] || ""; });
  }

  // "Po stranici" select: apply immediately (a button is shown without JavaScript)
  document.querySelectorAll(".js-autosubmit").forEach((el) => el.addEventListener("change", () => el.form.submit()));

  document.querySelectorAll("[data-open]").forEach((btn) => {
    btn.addEventListener("click", () => document.getElementById(btn.dataset.open).showModal());
  });
  document.querySelectorAll("dialog [data-close]").forEach((btn) => {
    btn.addEventListener("click", () => btn.closest("dialog").close());
  });
  // click on the backdrop closes the dialog
  document.querySelectorAll("dialog.modal").forEach((dlg) => {
    dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
  });

  const edit = document.getElementById("dlg-edit");
  document.querySelectorAll(".js-edit").forEach((btn) => {
    btn.addEventListener("click", () => {
      const d = btn.dataset;
      const form = edit.querySelector("form");
      form.action = "/admin/students/" + d.id + "/edit";
      form.elements.display_name.value = d.name;
      form.elements.status.value = d.status;
      form.elements.points_total.value = d.points;
      form.elements.note.value = "";
      fill(edit, d);
      edit.showModal();
    });
  });

  const del = document.getElementById("dlg-delete");
  document.querySelectorAll(".js-delete").forEach((btn) => {
    btn.addEventListener("click", () => {
      const d = btn.dataset;
      const form = del.querySelector("form");
      form.action = "/admin/students/" + d.id + "/delete";
      form.elements.confirm.value = "";
      fill(del, d);
      del.showModal();
    });
  });

  // a points change needs a reason
  if (edit) {
    edit.querySelector("form").addEventListener("submit", (e) => {
      const f = e.target;
      const btn = document.querySelector('.js-edit[data-id="' + f.action.split("/").slice(-2)[0] + '"]');
      if (btn && f.elements.points_total.value !== btn.dataset.points && !f.elements.note.value.trim()) {
        e.preventDefault();
        f.elements.note.focus();
        f.elements.note.setCustomValidity("Upišite razlog promjene bodova.");
        f.elements.note.reportValidity();
      }
    });
    edit.querySelector("input[name=note]").addEventListener("input", (e) => e.target.setCustomValidity(""));
  }
})();
