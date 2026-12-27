/* Tickable Board checklists. Progress stays in this browser. */
(function () {
  "use strict";

  function pageKey() {
    return "board.checklist." + (location.pathname.replace(/\/+$/, "") || "/");
  }

  function itemText(li) {
    var span = li.querySelector("span");
    return (span ? span.textContent : li.textContent).replace(/\s+/g, " ").trim();
  }

  function enhanceList(ul, store) {
    var items = Array.prototype.slice.call(ul.querySelectorAll(":scope > li"));
    items.forEach(function (li, index) {
      if (li.querySelector("input[type=checkbox]")) return;
      var text = itemText(li);
      var id = "chk-" + index + "-" + text.slice(0, 24).replace(/\W+/g, "-").toLowerCase();
      var checked = !!store[id];
      li.className = "bops-check-item";
      li.innerHTML = "";
      var label = document.createElement("label");
      label.className = "bops-check-label";
      label.setAttribute("for", id);
      var input = document.createElement("input");
      input.type = "checkbox";
      input.id = id;
      input.checked = checked;
      var span = document.createElement("span");
      span.textContent = text;
      label.appendChild(input);
      label.appendChild(span);
      li.appendChild(label);
    });
  }

  function enhanceTimeline(root, store) {
    var articles = Array.prototype.slice.call(root.querySelectorAll("article"));
    articles.forEach(function (article, index) {
      if (article.querySelector("input[type=checkbox]")) return;
      var title = article.querySelector("h3");
      var text = title ? title.textContent.trim() : ("Phase " + (index + 1));
      var id = "phase-" + index;
      var label = document.createElement("label");
      label.className = "bops-check-label bops-check-label--phase";
      label.setAttribute("for", id);
      var input = document.createElement("input");
      input.type = "checkbox";
      input.id = id;
      input.checked = !!store[id];
      var span = document.createElement("span");
      span.textContent = "Mark " + text + " as reviewed";
      label.appendChild(input);
      label.appendChild(span);
      article.appendChild(label);
    });
  }

  function collect(root) {
    var store = {};
    Array.prototype.forEach.call(root.querySelectorAll("input[type=checkbox]"), function (input) {
      store[input.id] = !!input.checked;
    });
    return store;
  }

  function summary(root) {
    var boxes = root.querySelectorAll("input[type=checkbox]");
    var done = 0;
    Array.prototype.forEach.call(boxes, function (b) { if (b.checked) done += 1; });
    return { done: done, total: boxes.length };
  }

  function copyText(text, statusEl) {
    function done(ok) {
      if (statusEl) statusEl.textContent = ok ? "Copied. Paste it into an email or notes app." : "Copy did not work here. Select the list and copy it.";
    }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, legacy);
    } else legacy();
    function legacy() {
      var ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      document.body.removeChild(ta);
      done(ok);
    }
  }

  function boot() {
    var root = document.querySelector("[data-board-checklist]");
    if (!root) return;
    var key = pageKey();
    var store = {};
    try { store = JSON.parse(localStorage.getItem(key) || "{}") || {}; } catch (e) { store = {}; }

    Array.prototype.forEach.call(root.querySelectorAll("ul.space-y-3"), function (ul) {
      enhanceList(ul, store);
    });
    if (root.hasAttribute("data-board-checklist-timeline")) enhanceTimeline(root, store);

    var bar = document.createElement("div");
    bar.className = "bops-check-toolbar no-print";
    bar.innerHTML = '<p class="bops-check-progress" aria-live="polite"></p>' +
      '<div class="bops-check-actions">' +
      '<button type="button" data-copy>Copy checklist</button>' +
      '<button type="button" data-print>Print</button>' +
      "</div>";
    root.insertBefore(bar, root.firstChild);

    var progress = bar.querySelector(".bops-check-progress");
    var status = document.createElement("p");
    status.className = "bops-check-status";
    status.setAttribute("aria-live", "polite");
    bar.appendChild(status);

    function paint() {
      var s = summary(root);
      progress.textContent = s.done + " of " + s.total + " checked. Saved on this device.";
      try { localStorage.setItem(key, JSON.stringify(collect(root))); } catch (e) {}
    }
    root.addEventListener("change", paint);
    paint();

    bar.querySelector("[data-copy]").addEventListener("click", function () {
      var lines = [document.title, ""];
      Array.prototype.forEach.call(root.querySelectorAll("input[type=checkbox]"), function (input) {
        var label = root.querySelector('label[for="' + input.id + '"] span');
        lines.push((input.checked ? "[x] " : "[ ] ") + (label ? label.textContent : input.id));
      });
      copyText(lines.join("\n"), status);
    });
    bar.querySelector("[data-print]").addEventListener("click", function () { window.print(); });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
