(function () {
  var path = location.pathname.replace(/\/+$/, "") || "/";
  if (path !== "/") return;
  try {
    if (localStorage.getItem("fdToken")) location.replace("/?app=1");
  } catch (e) {}
})();
