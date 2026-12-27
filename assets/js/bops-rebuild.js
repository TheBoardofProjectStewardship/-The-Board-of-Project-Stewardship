/* Shared helpers for rebuilt Board tools: local save, Copy, Print, iframe height. */
(function (root) {
  "use strict";

  function copyText(text, statusEl) {
    function done(ok) {
      if (statusEl) statusEl.textContent = ok ? "Copied. Paste it into an email or notes app." : "Copy did not work here. Select the text and copy it.";
    }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, legacy);
    } else {
      legacy();
    }
    function legacy() {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "readonly");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      document.body.removeChild(ta);
      done(ok);
    }
  }

  function reportHeight(kind) {
    function report() {
      var h = Math.max(
        document.documentElement ? document.documentElement.scrollHeight : 0,
        document.body ? document.body.scrollHeight : 0
      );
      if (!h) return;
      try { window.parent.postMessage({ type: kind, height: h }, "*"); } catch (e) {}
    }
    window.addEventListener("load", report);
    window.addEventListener("resize", report);
    if (window.ResizeObserver && document.documentElement) {
      new ResizeObserver(report).observe(document.documentElement);
    }
    report();
  }

  function bindStore(key, rootEl, onChange) {
    function fields() {
      return Array.prototype.slice.call(rootEl.querySelectorAll("input, select, textarea"));
    }
    function save() {
      var data = {};
      fields().forEach(function (el) {
        if (!el.id && !el.name) return;
        var id = el.id || el.name;
        if (el.type === "checkbox" || el.type === "radio") data[id + ":" + (el.value || "on")] = !!el.checked;
        else data[id] = el.value;
      });
      try { localStorage.setItem(key, JSON.stringify(data)); } catch (e) {}
      if (onChange) onChange();
    }
    function restore() {
      var raw;
      try { raw = localStorage.getItem(key); } catch (e) { raw = null; }
      if (!raw) return;
      var data;
      try { data = JSON.parse(raw); } catch (e) { return; }
      fields().forEach(function (el) {
        var id = el.id || el.name;
        if (!id) return;
        if (el.type === "checkbox" || el.type === "radio") {
          var k = id + ":" + (el.value || "on");
          if (Object.prototype.hasOwnProperty.call(data, k)) el.checked = !!data[k];
        } else if (Object.prototype.hasOwnProperty.call(data, id)) {
          el.value = data[id];
        }
      });
      if (onChange) onChange();
    }
    rootEl.addEventListener("input", save);
    rootEl.addEventListener("change", save);
    restore();
    return { save: save, restore: restore };
  }

  root.BopsRebuild = { copyText: copyText, reportHeight: reportHeight, bindStore: bindStore };
})(window);
