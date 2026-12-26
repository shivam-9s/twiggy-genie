const reduced = matchMedia("(prefers-reduced-motion: reduce)");
let animated =
  !reduced.matches && localStorage.getItem("twiggy-motion") !== "off";
const canvas = $("steam"),
  ctx = canvas.getContext("2d");
let visible = false,
  frame = 0,
  prior = 0,
  clock = 0;
// Alpha-weighted particles rise from the bowl, diffuse and drift with height.
const puff = document.createElement("canvas");
puff.width = puff.height = 96;
const pc = puff.getContext("2d"),
  fog = pc.createRadialGradient(48, 48, 0, 48, 48, 48);
fog.addColorStop(0, "rgba(255,252,231,.38)");
fog.addColorStop(0.4, "rgba(255,248,221,.19)");
fog.addColorStop(1, "rgba(255,248,221,0)");
pc.fillStyle = fog;
pc.fillRect(0, 0, 96, 96);
function animate(t) {
  frame = requestAnimationFrame(animate);
  if (t - prior < 33) return;
  const dt = prior ? t - prior : 0;
  clock += Math.min(dt, 100) / 1000;
  showcase.tick(dt);
  prior = t;
  const w = canvas.width,
    h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  if (showcase.hot())
    for (let plume = 0; plume < 5; plume++) {
      for (let n = 0; n < 34; n++) {
        const a = (n / 34 + clock * (0.23 + plume * 0.015)) % 1;
        const y = h * ((innerWidth <= 600 ? 0.27 : 0.45) - a * 0.55);
        const x =
          w * (0.7 + plume * 0.033) +
          h *
            (0.044 * Math.sin(5 * a + clock + plume) +
              0.05 * a * Math.cos(10 * a + clock * 0.6 + plume) +
              a * 0.04);
        const size = h * (0.045 + 0.27 * a);
        ctx.globalAlpha = 0.275 * Math.sin(a * Math.PI);
        ctx.drawImage(puff, x - size / 2, y - size / 2, size, size);
      }
    }
  for (let i = 1; i < 52; i++) {
    const a = (i * 0.618 + clock * 0.12) % 1;
    ctx.globalAlpha =
      Math.sin(Math.PI * a) * (0.6 + 0.37 * Math.cos(i + clock * 1.1));
    ctx.fillStyle = "#ffdf91";
    ctx.beginPath();
    ctx.arc(
      w * (0.38 + ((i * 0.137) % 1) * 0.6) + Math.sin(clock + i) * 15,
      h * (1 - a),
      (i % 3) * 0.63 + 1,
      0,
      Math.PI * 2,
    );
    ctx.fill();
  }
  ctx.globalAlpha = 1;
}
function syncMotion() {
  cancelAnimationFrame(frame);
  prior = 0;
  document.documentElement.classList.toggle("still", !animated);
  $("motion").replaceChildren();
  icon($("motion"), animated ? "pause" : "play");
  $("motion").title = animated ? "Pause animation" : "Play animation";
  $("motion").setAttribute("aria-label", $("motion").title);
  document
    .getElementById("hero")
    .classList.toggle("dormant", !visible || document.hidden);
  if (visible && animated && !document.hidden)
    frame = requestAnimationFrame(animate);
  else ctx.clearRect(0, 0, canvas.width, canvas.height);
}
new ResizeObserver(() => {
  canvas.width = Math.min(canvas.clientWidth * 1.5, 1800);
  canvas.height = canvas.clientHeight * 1.5;
}).observe(canvas);
new IntersectionObserver(([entry]) => {
  visible = entry.isIntersecting;
  syncMotion();
}).observe(canvas);
document.addEventListener("visibilitychange", syncMotion);
reduced.onchange = () => {
  animated =
    !reduced.matches && localStorage.getItem("twiggy-motion") !== "off";
  syncMotion();
};
$("motion").onclick = () => {
  animated = !animated;
  localStorage.setItem("twiggy-motion", animated ? "on" : "off");
  syncMotion();
};
syncMotion();
function reward(x) {
  if (!animated) return;
  const target = innerWidth <= 780 ? $("mobile") : $("count");
  const to = target.getBoundingClientRect(),
    from = document
      .querySelector('[data-dish="' + x.id + '"] .photo')
      ?.getBoundingClientRect();
  if (
    from &&
    from.top > 0 &&
    from.top < innerHeight &&
    to.width &&
    to.top > 0 &&
    to.top < innerHeight
  ) {
    const shot = photo(document.body, x);
    shot.classList.add("flight");
    const dx = to.x - from.x - from.width / 2,
      dy = to.y - from.y - from.height / 2;
    shot.style.left = from.x + from.width / 2 - 25 + "px";
    shot.style.top = from.y + from.height / 2 - 25 + "px";
    shot.animate(
      [
        { transform: "scale(1)" },
        {
          transform:
            "translate(" +
            dx * 0.48 +
            "px," +
            (dy * 0.45 - 70) +
            "px) scale(.9)",
        },
        {
          transform: "translate(" + dx + "px," + dy + "px) scale(.25)",
          opacity: 0.15,
        },
      ],
      { duration: 560, easing: "cubic-bezier(.4,.05,.46,1)" },
    ).onfinish = () => shot.remove();
  }
  target.animate(
    [
      { transform: "scale(1)" },
      { transform: "scale(1.16)" },
      { transform: "scale(1)" },
    ],
    { duration: 360, delay: 260 },
  );
}
// Illustration follows simulated order stages. No live location is collected.
function ride(parent, o, stage) {
  const scene = node(parent, "ride s" + stage, "");
  const title = [
    "Your order is in",
    "The kitchen accepted",
    "Cooking your meal",
    "On the way",
    "Delivered",
  ][stage];
  node(scene, "rideTitle", title, "strong");
  node(scene, "rideLabel", "Simulated delivery", "small");
  const art = node(scene, "street", "");
  art.innerHTML = `<svg aria-hidden="true" viewBox="0 0 600 168" preserveAspectRatio="xMidYMax slice">
 <circle fill="#ffca66" cx="470" cy="46" r="27"/>
 <g fill="#fff9e9" class="cloud"><path d="M292 41q5-19 20-10 14-29 38 0 14 0 16 10z"/><path d="M480 74q6-21 19-9 12-22 28 0 17-3 20 9z"/></g>
 <path fill="#c8d8ba" d="M0 122l88-48 50 21 61-17 65 20 111-34 140 44 85-28v61H0Z"/>
 <g fill="#a0c6b5"><path d="M0 139V85h32v13h9V61h28v64h80V96h44v26h16V87h21v-9h22v51h20V58h11V44h21v14h12v50h13V85h40v16h14V62h39v53h62V94h35V60h44v30h37v49Z"/></g>
 <g stroke="#d9ebd2" stroke-width="6" stroke-dasharray="6 6"><path d="M284 67v57m18-57v57m94-52v55m15-55v55m-65-33v26M226 93v34"/></g>
 <path fill="#78a57b" d="M0 141v-18q21-26 49 0t47 0 56 0 48 0 53 0 40 0 59 0 53 0 50 0 52 0 60 0 60 0v20Z"/>
 <path fill="#435457" d="M0 140h600v28H0z"/><path stroke="#edeac7" stroke-width="2" stroke-dasharray="15 21" d="M0 157h600"/>
 <g stroke="#224038" stroke-width="2.5" stroke-linejoin="round">
 <path fill="#ffeecc" d="M55 140V90h87v50z"/><path fill="#4a7764" d="M70 140v-32h19v32m10-32h31v19H99z"/>
 <path fill="#fc6942" d="M48 97l10-22h81l10 22q-8 12-17 0-8 12-17 0-8 12-17 0-8 12-17 0-8 12-17 0-8 12-16 0z"/>
 <path stroke="#fff0d9" stroke-width="8" d="M76 78l-4 17m27-17v17m21-17 4 17"/>
 <path fill="#ffe9c2" d="M471 140V94l39-32 39 32v46Z"/><path fill="#ec7443" d="M460 96l50-44 51 44h-14l-37-31-37 31Z"/>
 <path fill="#40654b" d="M504 140v-32h16v32m-38-31h12v13h-12zm47 0h12v13h-12z"/>
 <g class="rider"><g fill="#233832"><circle cx="0" cy="141" r="12"/><circle cx="57" cy="141" r="12"/></g>
 <g stroke="#ffd295" stroke-width="3"><path d="M-5 141H5m52-5v10"/></g>
 <path fill="#fb642f" d="M-14 135q4-26 33-22l8 15h13l-1-23h10l12 28q-13-1-18 8H12q-3-10-26-6Z"/>
 <path fill="#16503c" d="M11 108l22 4 2 15H25l-4-10-15-2z"/>
 <g class="helm"><path fill="#ffa76d" d="M16 76h18v15H16z"/><path fill="#ff6a32" d="M12 84q-2-23 16-20 8 1 10 13H26v8Z"/>
 <path fill="#27795c" d="M5 110q0-24 12-22l9 2 9 10 12-3v7l-15 4-9-6-2 9Z"/></g>
 <rect x="-18" y="90" width="24" height="24" rx="3" fill="#fc8241"/><path stroke="#fff" d="M-12 102h12m-6-6v12"/></g></g></svg>`;
}
