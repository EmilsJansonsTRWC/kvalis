/* Light/dark theme switch.
 * The choice is kept in the browser (localStorage). Without a choice the
 * device setting (prefers-color-scheme) decides, see static/css/laikon.css.
 */
(function () {
  var KEY = "laikon-theme";
  var root = document.documentElement;

  function saved() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }

  // The theme currently shown: the chosen one or the device setting.
  function effective() {
    var chosen = root.getAttribute("data-theme");
    if (chosen) { return chosen; }
    var dark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    return dark ? "dark" : "light";
  }

  // Apply the saved choice at once, before the page is drawn (no flash).
  var choice = saved();
  if (choice === "light" || choice === "dark") { root.setAttribute("data-theme", choice); }

  document.addEventListener("DOMContentLoaded", function () {
    var button = document.getElementById("theme-toggle");
    if (!button) { return; }
    function showLabel() {
      button.textContent = effective() === "dark" ? "Gaišs izskats" : "Tumšs izskats";
    }
    showLabel();
    button.addEventListener("click", function () {
      var next = effective() === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem(KEY, next); } catch (e) { /* storage unavailable */ }
      showLabel();
    });
  });
})();