// A local, unranked six-shot exercise. No tickets, accounts or wallet calls.
async function startPractice(loadPlayer, options) {
  "use strict";
  const {art, layout, playerBytes} = options;
  const byId = id => document.getElementById(id);
  const panel = byId("practice"), enter = byId("enter"), aim = byId("aim");
  const range = byId("range"), rings = byId("rings").getContext("2d");
  const advice = byId("advice"), hits = byId("hits"), jade = byId("jade");
  const [width, height] = layout.size;
  const urls = [];
  const unity = byId("unity-container");
  unity.inert = true;

  function place(el, [x, y, w, h]) {
    Object.assign(el.style, {
      left: x * 100 / width + "%", top: y * 100 / height + "%",
      width: w * 100 / width + "%", height: h * 100 / height + "%"
    });
  }
  place(enter, layout.titlePlaqueRect);
  place(byId("track"), layout.progressTrackRect);
  place(hits, layout.percentRect);
  place(advice, layout.tipRect);
  function failed(reason) {
    console.warn("Buyu practice", reason);
    panel.dataset.failed = "true";
    enter.textContent = "重新连接";
    enter.disabled = false;
    enter.onclick = () => location.reload();
    advice.textContent = "载入失败，请检查网络后重试";
    advice.style.textShadow = byId("harbor").src ? "none" : "";
    if (byId("harbor").src) advice.style.color = "#643a24";
  }
  async function loadImage({url, hash}, image) {
    const response = await fetch(url, {cache:"no-cache"});
    if (!response.ok) throw Error(url);
    const png = new Uint8Array(await response.arrayBuffer());
    const sha = new Uint8Array(await crypto.subtle.digest("SHA-256", png));
    if (Array.from(sha, b => b.toString(16).padStart(2, "0")).join("") !== hash)
      throw Error("PNG checksum mismatch");
    const objectURL = URL.createObjectURL(new Blob([png], {type:"image/png"}));
    urls.push(objectURL);
    image.src = objectURL;
    await image.decode();
    return png;
  }
  try {
    const [fill, backdrop] = await Promise.all([
      loadImage(art[0], jade), loadImage(art[1], byId("harbor")),
      document.fonts.load("28px Wenkai")
    ]);
    globalThis.buyuBootPng = [fill, backdrop];
  } catch (error) { failed(error); return; }

  // Pixel positions of the six fish on the approved 1920 x 1080 loading shell.
  const targets = [[1215,508], [459,652], [1328,434], [869,532], [1708,659], [1128,568]];
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let turn = 0, hitsInRow = 0, best = 0, time = 0, last = performance.now();
  let waiting = false, wave = null, frame;
  function meter(t, label) {
    jade.style.clipPath = "inset(0 " + (100 - 100 * t) + "% 0 0)";
    hits.textContent = label;
  }
  function next() {
    const [x,y] = targets[turn];
    place(aim, [x - 68, y - 68, 136, 136]);
    time = 0;
  }
  function circle(x, y, r, line, color) {
    rings.beginPath();
    rings.arc(x, y, r, 0, Math.PI * 2);
    rings.lineWidth = line;
    rings.strokeStyle = color;
    rings.stroke();
  }
  function tick(now) {
    const dt = Math.max(0, Math.min(60, now - last));
    last = now;
    time += dt;
    rings.clearRect(0, 0, width, height);
    const [x,y] = targets[turn];
    const radius = reduce ? 58 : 58 + 5 * Math.sin(time / 210);
    circle(x,y,radius,11,"#66401d99");
    circle(x,y,radius,7,"#ffbf36");
    circle(x,y,radius-2,3,"#fffde4");
    if (!reduce) circle(x,y,72 + time % 1600 / 60,3,"rgba(255,255,235," + (1-time%1600/1600) + ")");
    if (wave) {
      const t = (now - wave.start) / 420;
      if (t > 1) wave = null;
      else if (!reduce) {
        rings.globalAlpha = 1 - t;
        circle(wave.x,wave.y,16+90*t,6,wave.hit ? "#fff6a4" : "#e1fbff");
        for (let i = 0; i < 10; i++) {
          const a = i * Math.PI / 5;
          circle(wave.x + Math.cos(a)*130*t,wave.y + Math.sin(a)*110*t - 85*t + 65*t*t,7-4*t,3,"white");
        }
        rings.globalAlpha = 1;
      }
    }
    frame = requestAnimationFrame(tick);
  }
  function shoot(x,y) {
    if (panel.dataset.failed || waiting) return;
    const [cx,cy] = targets[turn];
    const hit = Math.hypot(x-cx,y-cy) <= 68;
    wave = {x,y,hit,start:performance.now()};
    hitsInRow = hit ? hitsInRow + 1 : 0;
    best = Math.max(best, hitsInRow);
    if (hit) turn = (turn + 1) % targets.length;
    meter(hitsInRow / 6, hitsInRow + " / 6");
    advice.textContent = hit ? "连中 " + hitsInRow + " 尾　最佳 " + best + " 尾" : "脱靶了，瞄准金环再试一次";
    if (hitsInRow === 6) {
      advice.textContent = "六发全中！再练一轮，或进入仙港";
      hitsInRow = 0;
    }
    next();
  }
  range.addEventListener("click", event => {
    if (event.target === enter) return;
    if (!event.detail && event.target === aim) { shoot(...targets[turn]); return; }
    const box = range.getBoundingClientRect();
    const x = (event.clientX - box.left) * width / box.width;
    const y = (event.clientY - box.top) * height / box.height;
    if (y < layout.titlePlaqueRect[1] || event.target === aim) shoot(x,y);
  });

  next();
  aim.hidden = false;
  enter.disabled = false;
  enter.textContent = "进入仙港";
  enter.title = "游戏程序 " + (playerBytes / 1048576).toFixed(2) + " MiB，另需下载仙港资源";
  advice.textContent = "点金环练准头，随时可进入仙港";
  meter(0, "0 / 6");
  panel.dataset.ready = "true";
  frame = requestAnimationFrame(tick);
  enter.onclick = () => {
    if (waiting) return;
    waiting = true;
    enter.disabled = true;
    aim.hidden = true;
    cancelAnimationFrame(frame);
    rings.clearRect(0, 0, width, height);
    enter.textContent = "正在启航";
    advice.textContent = "加载游戏 " + (playerBytes / 1048576).toFixed(2) + " MiB，随后下载仙港资源";
    meter(0, "0%");
    loadPlayer(p => meter(p, Math.round(100*p) + "%"), () => {
      unity.inert = false;
      panel.remove();
      urls.forEach(url => URL.revokeObjectURL(url));
      byId("unity-canvas").focus();
    }, failed);
  };
}
