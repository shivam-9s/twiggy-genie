// The spotlight only links to compatible dishes returned by commerce.
// All moving elements sit outside the chat form and the real checkout controls.
const showcase = (() => {
  const hero = $("hero"),
    pages = $("pages"),
    stage = $("dishes"),
    pick = $("featured");
  const duration = 2600;
  let deck = [],
    index = 0,
    elapsed = 0,
    px = 0,
    py = 0,
    mx = 0,
    my = 0;
  const art = {
    leaf: '<path fill="#7dbb4c" d="M10 82Q9 22 88 10Q96 78 10 82Z"/><path fill="#3c873a" d="M10 82Q61 58 88 10Q96 78 10 82Z"/><path d="M3 89Q43 50 76 25 M28 65L29 42 M29 66L54 62M48 49L52 29M47 48L71 43" stroke="#e5ed99" stroke-width="2.4" fill="none"/>',
    lime: '<circle cx="50" cy="50" r="44" fill="#83ab39"/><circle cx="50" cy="50" r="39" fill="#e7ef91" stroke="#fffcca" stroke-width="4"/><g stroke="#fffdd5" stroke-width="3"><path d="M50 11v78M11 50h78M22 22l56 56M22 78l56-56"/></g><circle cx="50" cy="50" r="6" fill="#fffde5"/><path d="M20 40l4-8m8-9l8-4m28 54l6-7" stroke="#f9ffd4" stroke-linecap="round" stroke-width="4"/>',
    chili:
      '<path fill="#fd5629" d="M75 25C99 49 59 95 7 84Q47 76 49 42C51 25 63 20 75 25Z"/><path fill="#bd3626" d="M7 84Q64 80 78 29C104 57 52 96 7 84Z"/><path fill="none" stroke="#ffad68" stroke-linecap="round" stroke-width="4" d="M59 36Q56 52 48 61"/><path fill="#84c24c" d="M52 29L62 20L72 20Q76 6 91 8L91 14Q79 12 78 24L84 35L71 31L68 37L63 29Z"/>',
    star: '<path d="M50 1Q55 44 99 50Q56 54 50 99Q43 55 1 50Q45 44 50 1" fill="#ffda79"/>',
    spice:
      '<path d="M10 78Q11 58 38 55T72 26M36 92Q40 73 64 70Q80 69 88 50M4 48Q9 34 33 31T57 7" stroke="#ffd080" stroke-width="6" stroke-linecap="round" fill="none"/>',
  };
  [
    "leaf",
    "chili",
    "lime",
    "leaf",
    "star",
    "star",
    "star",
    "spice",
    "leaf",
    "star",
  ].forEach((name, i) => {
    const wrap = node($("garnish"), "g g" + i, "", "span");
    wrap.innerHTML = '<svg viewBox="0 0 100 100">' + art[name] + "</svg>";
    wrap.style.setProperty("--i", i);
  });
  const theme = (d) =>
    /jamun|custard|brownie|rasmalai/i.test(d.name)
      ? "rose"
      : /noodle|rice|manchurian|chilli/i.test(d.name)
        ? "fire"
        : /dosa|idli|upma|vada|paratha/i.test(d.name)
          ? "indigo"
          : "mint";
  function choose(n) {
    if (!deck[n]) return;
    const dish = deck[n];
    index = n;
    elapsed = 0;
    hero.dataset.flavour = theme(dish);
    for (const [j, button] of [...pages.children].entries()) {
      button.setAttribute("aria-pressed", j === n);
      button.style.setProperty("--progress", 0);
    }
    for (const item of [...stage.children]) {
      if (!animated || item.classList.contains("outgoing")) item.remove();
      else {
        item.classList.add("outgoing");
        setTimeout(() => item.remove(), 850);
      }
    }
    const frame = node(stage, "dishFrame", "");
    const plate = node(frame, "plate", "");
    photo(plate, dish);
    $("featureName").textContent = dish.name.split(" (")[0];
    $("featurePrice").textContent =
      "₹" +
      dish.price +
      "  ·  " +
      dish.eta_minutes +
      " min  ·  ★ " +
      dish.rating;
    pick.setAttribute(
      "aria-label",
      "View " + dish.name + " for ₹" + dish.price,
    );
    if (animated)
      pick.querySelector(".dishDesc").animate(
        [
          { opacity: 0.35, transform: "translateY(6px)" },
          { opacity: 1, transform: "none" },
        ],
        { duration: 420 },
      );
  }
  function populate(list) {
    const sorted = [...list].sort(
      (a, b) =>
        (a.price > p.budget) - (b.price > p.budget) ||
        b.rating - a.rating ||
        a.eta_minutes - b.eta_minutes,
    );
    deck = [];
    const used = new Set();
    for (const re of [
      /paneer butter masala/i,
      /hakka noodles/i,
      /gulab jamun/i,
      /masala dosa/i,
      /fried rice/i,
      /rasmalai/i,
      /pav bhaji/i,
      /idli/i,
      /./,
    ]) {
      const dish = sorted.find(
        (d) => re.test(d.name) && !used.has(d.name.split(" (")[0]),
      );
      if (dish) {
        deck.push(dish);
        used.add(dish.name.split(" (")[0]);
      }
      if (deck.length === 4) break;
    }
    $("spot").hidden = !deck.length;
    hero.classList.toggle("loaded", !!deck.length);
    stage.replaceChildren();
    pages.replaceChildren();
    pages.hidden = deck.length < 2;
    deck.forEach((dish, i) =>
      btn(pages, "pageDot", "", () => choose(i), "Show " + dish.name),
    );
    choose(0);
  }
  pick.onclick = () => {
    if (deck[index]) detail(deck[index]);
  };
  hero.addEventListener("pointermove", (e) => {
    if (!animated || e.pointerType !== "mouse") return;
    const rect = hero.getBoundingClientRect();
    mx = (e.clientX - rect.x) / rect.width - 0.5;
    my = (e.clientY - rect.y) / rect.height - 0.5;
  });
  hero.addEventListener("pointerleave", () => {
    mx = my = 0;
  });
  // Auto-advance stops while choosing a dish, typing, viewing a modal or reading chat.
  function tick(dt) {
    if (
      !deck.length ||
      hero.classList.contains("open") ||
      document.querySelector("dialog[open]")
    )
      return;
    if (Math.abs(mx - px) + Math.abs(my - py) > 0.003) {
      px += (mx - px) * 0.14;
      py += (my - py) * 0.14;
      stage.style.translate = px * 18 + "px " + py * 14 + "px";
      $("garnish").style.translate = -px * 35 + "px " + -py * 34 + "px";
    }
    if (
      deck.length < 2 ||
      (hero.contains(document.activeElement) &&
        document.activeElement.matches(":focus-visible")) ||
      pick.matches(":hover") ||
      pages.matches(":hover")
    )
      return;
    elapsed += dt;
    if (elapsed >= duration) choose((index + 1) % deck.length);
    pages.children[index].style.setProperty("--progress", elapsed / duration);
  }
  function hot() {
    return deck.length && theme(deck[index]) !== "rose";
  }
  const watcher = new IntersectionObserver(
    (entries) => {
      let delay = 0;
      for (const { target, isIntersecting } of entries) {
        if (!isIntersecting) continue;
        watcher.unobserve(target);
        if (!animated) continue;
        target.style.setProperty("--lag", Math.min(delay++, 4) * 60 + "ms");
        target.classList.add("arrive");
        target.addEventListener(
          "animationend",
          () => target.classList.remove("arrive"),
          { once: true },
        );
      }
    },
    { rootMargin: "0px 0px 40px 0px" },
  );
  function reveal(el) {
    watcher.observe(el);
    el.addEventListener("pointermove", (e) => {
      if (!animated || e.pointerType !== "mouse") return;
      const rect = el.getBoundingClientRect();
      el.style.setProperty(
        "--rx",
        (0.5 - (e.clientY - rect.top) / rect.height) * 6 + "deg",
      );
      el.style.setProperty(
        "--ry",
        ((e.clientX - rect.left) / rect.width - 0.5) * 7 + "deg",
      );
    });
  }
  // Each filter rebuilds the grid. Release observations for discarded cards.
  const cleanup = new MutationObserver((changes) =>
    changes.forEach((c) =>
      c.removedNodes.forEach((n) => {
        if (n.nodeType === 1) watcher.unobserve(n);
      }),
    ),
  );
  for (const id of ["cards", "places"])
    cleanup.observe($(id), { childList: true });
  function burst(target) {
    if (!animated) return;
    const r = target.getBoundingClientRect();
    if (!r.width || r.top < 0 || r.top > innerHeight) return;
    const fx = node(document.body, "celebrate", "");
    fx.setAttribute("aria-hidden", "true");
    fx.style.left = r.x + r.width / 2 + "px";
    fx.style.top = r.y + r.height / 2 + "px";
    for (let i = 0; i < 12; i++) {
      const flake = node(fx, "", "", "i");
      flake.style.setProperty("--angle", 30 * i + "deg");
      flake.style.setProperty("--reach", 32 + Math.random() * 35 + "px");
    }
    setTimeout(() => fx.remove(), 800);
  }
  return { populate, tick, hot, reveal, burst };
})();
