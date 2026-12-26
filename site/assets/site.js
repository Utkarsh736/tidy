/* Copy buttons only. The page works without this file. */
(function () {
  "use strict";
  var buttons = document.querySelectorAll("[data-copy]");
  var status = document.querySelector("[data-copy-status]");
  var timer = null;

  function announce(message) {
    if (!status) return;
    status.textContent = message;
  }

  buttons.forEach(function (button) {
    button.addEventListener("click", function () {
      var text = button.getAttribute("data-copy");
      if (!text) return;

      function done(ok) {
        var label = button.querySelector("[data-copy-label]");
        if (label) {
          label.textContent = ok ? "Copied" : "Copy failed";
          window.clearTimeout(timer);
          timer = window.setTimeout(function () {
            label.textContent = "Copy";
          }, 2000);
        }
        announce(
          ok
            ? "Copied to clipboard: " + text
            : "Copy failed. Select the command text and copy it yourself."
        );
      }

      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(
          function () { done(true); },
          function () { done(false); }
        );
        return;
      }

      var area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "absolute";
      area.style.left = "-9999px";
      document.body.appendChild(area);
      area.select();
      var ok = false;
      try {
        ok = document.execCommand("copy");
      } catch (err) {
        ok = false;
      }
      document.body.removeChild(area);
      done(ok);
    });
  });
})();
