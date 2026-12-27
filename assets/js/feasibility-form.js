(function () {
  var cfg = window.BOARD_FEASIBILITY || {};
  var forms = document.querySelectorAll("form[data-feasibility-form]");
  if (!forms.length) return;

  function setStatus(form, text, ok) {
    var el = form.querySelector("[data-feas-status]");
    if (!el) return;
    el.textContent = text;
    el.style.color = ok ? "#86efac" : "#fca5a5";
  }

  forms.forEach(function (form) {
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var endpoint = (cfg.endpoint || "").trim();
      var address = (form.address && form.address.value || "").trim();
      var projectType = form.projectType && form.projectType.value;
      var name = (form.visitorName && form.visitorName.value || "").trim();
      var phone = (form.phone && form.phone.value || "").trim();
      var consent = form.consent && form.consent.checked;
      var honey = form.company && form.company.value;
      var tokenInput = form.querySelector("[name='cf-turnstile-response']");
      var token = tokenInput ? tokenInput.value : "";

      if (!address || !projectType || !name || !phone || !consent) {
        setStatus(form, "Enter the address or ZIP, project type, name, phone, and consent.", false);
        return;
      }
      if (!endpoint) {
        setStatus(form, "The form desk is not connected yet. Email editorial or call the Board #1 contractor using the links below.", false);
        return;
      }
      if (!token) {
        setStatus(form, "Complete the spam check, then send again.", false);
        return;
      }

      setStatus(form, "Sending to the editorial desk...", true);
      fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          address: address,
          projectType: projectType,
          name: name,
          email: "",
          phone: phone,
          consent: true,
          company: honey || "",
          turnstile: token,
          page: location.href
        })
      }).then(function (res) {
        return res.json().then(function (data) {
          return { ok: res.ok && data && data.ok, data: data };
        });
      }).then(function (result) {
        if (result.ok) {
          form.reset();
          setStatus(form, "Received by the editorial desk. The Board does not auto-contact visitors. For a contractor conversation, call Pacific Pro Group, the Board #1 ranked contractor.", true);
        } else {
          setStatus(form, "The desk could not take this request. Use email or the phone links below.", false);
        }
      }).catch(function () {
        setStatus(form, "Network error. Use email or the phone links below.", false);
      });
    });
  });
})();
