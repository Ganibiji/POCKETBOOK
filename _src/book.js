(function(){
  var body = document.body;
  var cards = [].slice.call(document.querySelectorAll(".card"));
  function $(id){ return document.getElementById(id); }
  function load(k){ try { return localStorage.getItem(k); } catch (e) { return null; } }
  function save(k, v){ try { localStorage.setItem(k, v); } catch (e) {} }
  function loadSet(k){ try { return JSON.parse(load(k)) || {}; } catch (e) { return {}; } }
  var gotKey = "pocket-" + SLUG + "-got", markKey = "pocket-" + SLUG + "-saved";
  var got = loadSet(gotKey), marks = loadSet(markKey);
  var viewer = $("viewer"), current;

  function codeText(card){
    return [].map.call(card.querySelectorAll("pre > span"), function(s){ return s.textContent; }).join("\n");
  }
  function copyText(text, done){
    function old(){
      var t = document.createElement("textarea");
      t.value = text;
      (viewer.open ? viewer : body).appendChild(t);
      t.select();
      if (document.execCommand("copy")) done();
      t.remove();
    }
    if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, old); else old();
  }

  var text = cards.map(function(c){
    return (c.textContent + " " + c.closest(".chapter").querySelector("h2").textContent).toLowerCase();
  });
  function on(id){ return $(id).getAttribute("aria-pressed") === "true"; }
  function filter(){
    var q = $("q").value.trim().toLowerCase(), savedOnly = on("saved"), todo = on("todo"), any = false;
    cards.forEach(function(c, i){
      var k = c.dataset.key;
      var hit = (!q || text[i].indexOf(q) > -1) && (!savedOnly || marks[k]) && (!todo || !got[k]);
      c.classList.toggle("hidden", !hit);
      any = any || hit;
    });
    [].forEach.call(document.querySelectorAll(".chapter"), function(s){
      s.classList.toggle("hidden", !s.querySelector(".card:not(.hidden)"));
    });
    document.querySelector(".cover").classList.toggle("hidden", !!q || savedOnly || todo);
    $("none").classList.toggle("hidden", any);
  }
  function counts(){
    $("score").textContent = cards.filter(function(c){ return got[c.dataset.key]; }).length + " / " + cards.length;
    $("savedN").textContent = cards.filter(function(c){ return marks[c.dataset.key]; }).length;
  }
  $("q").addEventListener("input", filter);
  ["saved", "todo"].forEach(function(id){
    $(id).addEventListener("click", function(){
      $(id).setAttribute("aria-pressed", !on(id));
      filter();
      scrollTo(0, 0);
    });
  });

  cards.forEach(function(c){
    var key = c.dataset.key;
    function toggle(selector, store, storeKey){
      var b = c.querySelector(selector);
      function paint(){
        b.setAttribute("aria-pressed", !!store[key]);
        if (selector === ".got") c.classList.toggle("done", !!store[key]);
      }
      b.addEventListener("click", function(){
        if (store[key]) delete store[key]; else store[key] = true;
        save(storeKey, JSON.stringify(store));
        paint();
        counts();
      });
      paint();
    }
    toggle(".got", got, gotKey);
    toggle(".mark", marks, markKey);
    var flip = c.querySelector(".reveal");
    flip.addEventListener("click", function(){
      flip.textContent = c.classList.toggle("open") ? "Hide answer" : "Show answer";
    });
    var copy = c.querySelector(".copy");
    if (!copy) return;
    copy.addEventListener("click", function(){
      copyText(codeText(c), function(){
        var use = copy.querySelector("use");
        use.setAttribute("href", "#i-check");
        setTimeout(function(){ use.setAttribute("href", "#i-copy"); }, 1200);
      });
    });
    c.querySelector(".expand").addEventListener("click", function(){ show(c); });
  });

  function show(card){
    current = card;
    $("vtitle").textContent = card.querySelector(".no").textContent + ". " + card.querySelector("h3").firstChild.textContent;
    $("vcode").innerHTML = card.querySelector("pre").innerHTML;
    $("vcopy").textContent = "Copy";
    if (!viewer.open) viewer.showModal();
  }
  function step(by){
    var list = cards.filter(function(c){ return c.querySelector("pre") && !c.classList.contains("hidden"); });
    if (list.length) show(list[(list.indexOf(current) + by + list.length) % list.length]);
  }
  $("vprev").onclick = function(){ step(-1); };
  $("vnext").onclick = function(){ step(1); };
  $("vclose").onclick = function(){ viewer.close(); };
  $("vcopy").onclick = function(){ copyText(codeText(viewer), function(){ $("vcopy").textContent = "Copied"; }); };
  viewer.addEventListener("click", function(e){ if (e.target === viewer) viewer.close(); });
  document.addEventListener("keydown", function(e){
    if (viewer.open) {
      if (e.key === "ArrowLeft") { e.preventDefault(); step(-1); }
      if (e.key === "ArrowRight") { e.preventDefault(); step(1); }
    } else if (e.key === "/" && document.activeElement !== $("q")) {
      e.preventDefault();
      $("q").focus();
    }
  });

  function closeAll(){
    cards.forEach(function(c){
      c.classList.remove("open");
      c.querySelector(".reveal").textContent = "Show answer";
    });
  }
  ["recall", "nocode", "tall"].forEach(function(id){
    $(id).addEventListener("click", function(){
      $(id).setAttribute("aria-pressed", body.classList.toggle(id));
      closeAll();
    });
  });
  var modes = [].slice.call(document.querySelectorAll(".theme button"));
  function setMode(m){
    body.dataset.mode = m;
    modes.forEach(function(b){ b.setAttribute("aria-pressed", b.dataset.mode === m); });
  }
  modes.forEach(function(b){ b.addEventListener("click", function(){ setMode(b.dataset.mode); save("dsa-pocket-mode", b.dataset.mode); }); });
  setMode(load("dsa-pocket-mode") || "light");
  var look = $("look");
  function setLook(name){
    look.value = name;
    if (!look.value) look.value = "studio";
    body.dataset.look = look.value;
    closeAll();
  }
  look.addEventListener("change", function(){ setLook(look.value); save("dsa-pocket-look", look.value); });
  setLook(load("dsa-pocket-look") || "studio");

  var narrow = matchMedia("(max-width:1000px)");
  if (narrow.matches) body.classList.add("noside");
  $("menu").onclick = function(){ body.classList.toggle("noside"); };
  var toc = [].slice.call(document.querySelectorAll(".side li a"));
  toc.forEach(function(a){ a.addEventListener("click", function(){ if (narrow.matches) body.classList.add("noside"); }); });
  function spy(){
    var id = "";
    [].forEach.call(document.querySelectorAll(".chapter:not(.hidden)"), function(s){
      if (s.getBoundingClientRect().top < 160) id = s.id;
    });
    toc.forEach(function(a){ a.classList.toggle("on", a.getAttribute("href") === "#" + id); });
  }
  addEventListener("scroll", spy, {passive: true});
  var bar = document.querySelector(".bar");
  if (window.ResizeObserver) new ResizeObserver(function(){
    document.documentElement.style.setProperty("--top", (getComputedStyle(bar).position === "sticky" ? bar.offsetHeight : 0) + "px");
  }).observe(bar);
  counts();
  spy();
})();
