(function () {
  var desktop = window.matchMedia("(min-width: 768px)");
  function sync() {
    document.querySelectorAll("details.home-mobile-collapse").forEach(function (item) {
      if (desktop.matches) item.open = true;
    });
  }
  if (desktop.addEventListener) desktop.addEventListener("change", sync);
  else if (desktop.addListener) desktop.addListener(sync);
  sync();
})();
