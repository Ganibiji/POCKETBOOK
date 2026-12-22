(function(){
  function $(id){ return document.getElementById(id); }
  function load(k){ try { return localStorage.getItem(k); } catch (e) { return null; } }
  var cards = [].slice.call(document.querySelectorAll(".subject"));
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
  function progress(){
    cards.forEach(function(c){
      var n = 0, total = +c.dataset.total;
      try { n = Object.keys(JSON.parse(load(c.dataset.got)) || {}).length; } catch (e) {}
      n = Math.min(n, total);
      c.querySelector(".meter i").style.width = (total ? 100 * n / total : 0) + "%";
      c.querySelector(".done-text").textContent = n + " / " + total + " learned";
    });
  }
  progress();
  addEventListener("pageshow", progress);
  $("q").addEventListener("input", function(){
    var q = $("q").value.trim().toLowerCase(), any = false;
    cards.forEach(function(c){
      var hit = c.textContent.toLowerCase().indexOf(q) > -1;
      c.classList.toggle("hidden", !hit);
      any = any || hit;
    });
    [].forEach.call(document.querySelectorAll(".chapter"), function(s){
      s.classList.toggle("hidden", !s.querySelector(".subject:not(.hidden)"));
    });
    $("none").classList.toggle("hidden", any);
  });
  document.addEventListener("keydown", function(e){
    if (e.key === "/" && document.activeElement !== $("q")) { e.preventDefault(); $("q").focus(); }
  });
})();
