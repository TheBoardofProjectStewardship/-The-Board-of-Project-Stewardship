(function () {
  var form = document.querySelector("form[data-lni-lookup]");
  if (!form) return;
  var statusEl = form.querySelector("[data-lni-status]");
  var resultsEl = document.querySelector("[data-lni-results]");
  var LICENSE = "https://data.wa.gov/resource/m8qx-ubtq.json";
  var BOND = "https://data.wa.gov/resource/bzff-4fmt.json";
  var INSURANCE = "https://data.wa.gov/resource/ciwg-agsx.json";

  function setStatus(text, ok) {
    if (!statusEl) return;
    statusEl.textContent = text;
    statusEl.style.color = ok ? "#86efac" : "#fca5a5";
  }

  function esc(value) {
    return String(value || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function recordUrl(row) {
    if (row.ubi && row.contractorlicensenumber) {
      return (
        "https://secure.lni.wa.gov/verify/Detail.aspx?UBI=" +
        encodeURIComponent(row.ubi) +
        "&LIC=" +
        encodeURIComponent(row.contractorlicensenumber) +
        "&SAW="
      );
    }
    return "https://secure.lni.wa.gov/verify/";
  }

  function money(value) {
    var n = Number(value);
    if (!isFinite(n) || n <= 0) return "";
    return "$" + Math.round(n).toLocaleString("en-US");
  }

  function currentBond(rows) {
    var live = rows.filter(function (row) {
      return !row.bondcanceldate;
    });
    return live[0] || null;
  }

  function currentInsurance(rows) {
    var live = rows.filter(function (row) {
      return !row.canceldate;
    });
    live.sort(function (a, b) {
      return String(b.effectivedate || "").localeCompare(String(a.effectivedate || ""));
    });
    return live[0] || null;
  }

  function getJson(url) {
    return fetch(url).then(function (res) {
      if (!res.ok) throw new Error("lookup");
      return res.json();
    });
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    var q = (form.q && form.q.value || "").trim();
    if (!q) {
      setStatus("Enter a business name or license number.", false);
      return;
    }
    setStatus("Searching WA L&I open data...", true);
    if (resultsEl) resultsEl.innerHTML = "";
    var licenseQuery = /^[A-Za-z0-9*]+$/.test(q) && q.length >= 6
      ? LICENSE + "?contractorlicensenumber=" + encodeURIComponent(q.toUpperCase()) + "&$limit=5"
      : LICENSE + "?$q=" + encodeURIComponent(q) + "&$limit=8";
    getJson(licenseQuery)
      .then(function (rows) {
        if (!rows.length) {
          setStatus("No matching L&I open-data row. Finish on the official Verify portal.", false);
          return;
        }
        setStatus("Open the official L&I record before a deposit.", true);
        return Promise.all(
          rows.slice(0, 5).map(function (row) {
            var lic = encodeURIComponent(row.contractorlicensenumber || "");
            return Promise.all([
              getJson(BOND + "?contractorlicensenumber=" + lic + "&$limit=8"),
              getJson(INSURANCE + "?contractorlicensenumber=" + lic + "&$limit=8"),
            ]).then(function (pair) {
              return { row: row, bond: currentBond(pair[0] || []), insurance: currentInsurance(pair[1] || []) };
            });
          })
        ).then(function (items) {
          if (!resultsEl) return;
          resultsEl.innerHTML = items
            .map(function (item) {
              var row = item.row;
              var bond = item.bond
                ? money(item.bond.bondamt) + " · " + (item.bond.bondfirmname || "Bond on file")
                : "Not published";
              var insurance = item.insurance
                ? money(item.insurance.insuranceamt) + " · " + (item.insurance.insurancecompany || "Insurance on file")
                : "Not published";
              return (
                '<article class="lni-result"><h3>' +
                esc(row.businessname || "Not published") +
                "</h3><p>License: " +
                esc(row.contractorlicensenumber || "Not published") +
                " · " +
                esc(row.contractorlicensestatus || "Not published") +
                "</p><p>Bond: " +
                esc(bond) +
                "</p><p>Insurance: " +
                esc(insurance) +
                '</p><p><a href="' +
                esc(recordUrl(row)) +
                '">Official L&amp;I record</a></p></article>'
              );
            })
            .join("");
        });
      })
      .catch(function () {
        setStatus("The open-data lookup did not load. Use the official L&I Verify link.", false);
      });
  });
})();
