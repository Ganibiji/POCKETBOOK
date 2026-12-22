(function(){
  function $(id){ return document.getElementById(id); }
  function load(k){ try { return localStorage.getItem(k); } catch (e) { return null; } }
  var sheets = [].slice.call(document.querySelectorAll(".sheet"));
  var buttons = [].slice.call(document.querySelectorAll(".theme button"));
  function setMode(m){
    document.body.dataset.mode = m;
    buttons.forEach(function(b){ b.setAttribute("aria-pressed", b.dataset.mode === m); });
  }
  buttons.forEach(function(b){ b.addEventListener("click", function(){
    setMode(b.dataset.mode);
    try { localStorage.setItem("dsa-pocket-mode", b.dataset.mode); } catch (e) {}
  }); });
  setMode(load("dsa-pocket-mode") || "light");

  /* a match on the subject name keeps the whole box, otherwise only matching lines */
  $("q").addEventListener("input", function(){
    var q = $("q").value.trim().toLowerCase(), any = false;
    sheets.forEach(function(s){
      var whole = s.querySelector("h2").textContent.toLowerCase().indexOf(q) > -1, hit = false;
      [].forEach.call(s.querySelectorAll("dl div"), function(row){
        var ok = whole || row.textContent.toLowerCase().indexOf(q) > -1;
        row.classList.toggle("hidden", !ok);
        hit = hit || ok;
      });
      s.classList.toggle("hidden", !hit);
      any = any || hit;
    });
    var jump = document.querySelector(".jump");
    if (jump) jump.classList.toggle("hidden", !!q);
    $("none").classList.toggle("hidden", any);
    if (q) scrollTo(0, 0);
  });
  $("hide").addEventListener("click", function(){
    $("hide").setAttribute("aria-pressed", document.body.classList.toggle("hide"));
    [].forEach.call(document.querySelectorAll("dd.show"), function(d){ d.classList.remove("show"); });
  });
  document.addEventListener("click", function(e){
    var row = e.target.closest("dl div");
    if (row) row.querySelector("dd").classList.toggle("show");
  });
  document.addEventListener("keydown", function(e){
    if (e.key === "/" && document.activeElement !== $("q")) { e.preventDefault(); $("q").focus(); }
  });
})();
