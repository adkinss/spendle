// Paints the theme before the first frame, so there is no flash of the wrong one. It is a plain file
// rather than an inline script, so the content security policy of OPS-R39 can stay strict
// (`script-src 'self'`), and it reads the same storage key and asks the device the same question as
// `src/app/theme.ts`, which `theme.test.ts` holds it to.
//
// The rule: a member's own choice wins; until they make one, the device decides; and dark is the
// answer when the device expresses no preference, because dark is the theme Spendle is designed in
// (SPD-R35).
(function () {
  var KEY = "spendle-theme";
  var root = document.documentElement;
  var device = matchMedia("(prefers-color-scheme: light)");

  function chosen() {
    try {
      var stored = localStorage.getItem(KEY);
      return stored === "dark" || stored === "light" ? stored : null;
    } catch (error) {
      return null; // storage is blocked: the device decides
    }
  }

  function apply() {
    var choice = chosen();
    root.setAttribute("data-theme", choice === null ? (device.matches ? "light" : "dark") : choice);
  }

  apply();
  device.addEventListener("change", function () {
    if (chosen() === null) {
      apply();
    }
  });
})();
