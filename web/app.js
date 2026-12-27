const $ = (id) => document.getElementById(id);
let token = sessionStorage.token,
  guest = sessionStorage.guest === "true",
  busy = false;
async function api(path, body, method = body ? "POST" : "GET") {
  const r = await fetch("/api/" + path, {
    method,
    headers: {
      "Content-Type": "application/json",
      Authorization: "Bearer " + token,
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) {
    let d = (await r.json()).detail;
    throw Error(typeof d === "string" ? d : d[0].msg);
  }
  return path === "chat" || path.startsWith("events/") ? r : await r.json();
}
function node(parent, cls, text, tag = "div") {
  const el = document.createElement(tag);
  el.className = cls;
  el.textContent = text;
  parent.append(el);
  return el;
}
async function read(r, onLine) {
  const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
  let buf = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    const lines = (buf + value).split("\n");
    buf = lines.pop();
    for (const l of lines) if (l) onLine(l);
  }
}
function session(t, g) {
  sessionStorage.removeItem("favourites");
  sessionStorage.token = t;
  sessionStorage.guest = g;
  location.reload();
}
async function save(action) {
  const { email, password, ...p } = Object.fromEntries(
    new FormData($("profile")),
  );
  for (const k of ["lat", "lng"]) if (p[k] === "") p[k] = null;
  p.allergens = p.allergens
    .split(",")
    .map((x) => x.trim())
    .filter(Boolean);
  try {
    if (action === "profile") {
      await api("profile", p, "PUT");
      location.reload();
    } else
      session(
        (
          await api(
            action,
            action === "login"
              ? { email, password }
              : { email, password, profile: p },
          )
        ).token,
        false,
      );
  } catch (e) {
    $("error").textContent = e.message;
  }
}
$("profile").onsubmit = (e) => {
  e.preventDefault();
  save("profile");
};
$("login").onclick = () => save("login");
$("signup").onclick = () => save("signup");
$("logout").onclick = async () => {
  await api("logout", {});
  sessionStorage.clear();
  location.reload();
};
const icons = {
  play: "M7 4l12 8-12 8Z",
  pause: "M9 5v14M15 5v14",
  search: "M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0M16 16l6 6",
  store:
    "M3 10v11h18V10M2 9l3-6h14l3 6q-2 5-5 1-3 4-5 0-2 4-5 0-3 4-5-1M9 21v-6h6v6",
  offer: "M2 3h10l10 10-9 9L2 11ZM9 8a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0",
  compass:
    "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M16 8l-2.5 5.5L8 16l2.5-5.5z",
  receipt: "M5 3l3 2 4-2 4 2 3-2v18l-3-2-4 2-4-2-3 2zM9 9h6M9 13h5",
  pin: "M20 10Q20 15 12 22Q4 15 4 10a8 8 0 1 1 16 0M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
  user: "M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21v-2q0-5 8-5t8 5v2",
  fire: "M12 22Q0 20 7 8l2 4Q14 7 11 2q11 8 8 15-1 5-7 5ZM12 22q-5-3 1-8 5 6-1 8",
  magic:
    "M10 3Q11 11 19 12Q11 13 10 21Q9 13 1 12Q9 11 10 3ZM19 2v6m-3-3h6M20 16v5m-2-2.5h4",
  clock: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2",
  dice: "M7 3h10q4 0 4 4v10q0 4-4 4H7q-4 0-4-4V7q0-4 4-4zM8 8h.5M12 12h.5M16 16h.5M8 16h.5M16 8h.5",
  mic: "M9 5a3 3 0 1 1 6 0v6a3 3 0 1 1-6 0zM5 10v1a7 7 0 1 0 14 0v-1M12 18v4m-3 0h6",
  arrow: "M4 12h16m-7-7 7 7-7 7",
  down: "M6 9l6 6 6-6",
  sliders:
    "M3 7h4m5 0h9M3 17h10m5 0h3M7 7a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0M13 17a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0",
  heart: "M12 21L4 13C-2 6 6 0 12 6C18 0 26 6 20 13Z",
  bag: "M4 7h16l1 14H3zM8 10V6a4 4 0 1 1 8 0v4",
  edit: "M3 21l1-5L17 3q1-1 2 0l2 2q1 1 0 2L8 20zM14 6l4 4",
  sound: "M3 9h4l5-4v14l-5-4H3zM16 8q4 4 0 8m3-11q7 7 0 14",
  shield: "M12 2l8 3v7q0 6-8 10-8-4-8-10V5zM8 12l3 3 5-6",
  x: "M5 5l14 14M5 19L19 5",
};
function icon(el, name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("class", "ic");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svg.namespaceURI, "path");
  for (const [k, v] of Object.entries({
    d: icons[name],
    stroke: "currentColor",
    "stroke-width": "1.8",
    "stroke-linecap": "round",
    "stroke-linejoin": "round",
    fill: "inherit",
  }))
    path.setAttribute(k, v);
  svg.setAttribute("fill", "none");
  svg.append(path);
  el.prepend(svg);
}
document
  .querySelectorAll("[data-icon]")
  .forEach((el) => icon(el, el.dataset.icon));
function btn(parent, cls, title, fn, label = title) {
  const el = node(parent, cls, title, "button");
  el.setAttribute("aria-label", label);
  el.onclick = fn;
  return el;
}
function photo(parent, d) {
  const el = node(parent, "photo", "");
  const name = d.name.toLowerCase();
  const cell = [
    /pani puri/,
    /chole bhature/,
    /vada pav|dabeli/,
    /manchurian/,
    /fried rice/,
    /paratha/,
    /dal makhani/,
    /medu vada/,
    /rasmalai/,
    /brownie/,
    /custard/,
    /upma/,
    /kathi roll/,
    /chettinad chicken|grilled chicken|pao chicken/,
    /bhel puri|chaat/,
    /fish fry/,
  ].findIndex((r) => r.test(name));
  if (cell >= 0) {
    el.classList.add("pantry");
    el.style.setProperty("--x", ((cell % 4) * 100) / 3 + "%");
    el.style.setProperty("--y", (Math.floor(cell / 4) * 100) / 3 + "%");
    el.title = "Illustrative cuisine photo";
    return el;
  }
  const index = [
    /dosa/,
    /paneer|dal |chole|butter chicken|kadai/,
    /noodles|manchurian|fried rice|pao/,
    /pav|chaat|puri|dabeli|roll/,
    /jamun|rasmalai|custard|brownie|chikki/,
    /biryani|rice/,
    /salad|sprouts|bowl|khichdi/,
    /prawn|crab|fish/,
    /idli|upma|vada/,
  ].findIndex((r) => r.test(name));
  const i = index < 0 ? 1 : index;
  el.style.setProperty("--x", (i % 3) * 50 + "%");
  el.style.setProperty("--y", Math.floor(i / 3) * 50 + "%");
  el.title = "Illustrative cuisine photo";
  return el;
}
let p,
  cart,
  menu = [],
  items = [],
  limit = 6,
  onlySaved = false,
  review = "",
  activeAnswer,
  actions,
  timer,
  orders = [],
  tracker = "",
  currentChoice;
const favorites = new Set();
const diet = {
  veg: "Vegetarian",
  nonveg: "Non-vegetarian",
  jain: "Jain",
  eggetarian: "Eggetarian",
  egg: "Egg",
};
function toast(msg) {
  clearTimeout(timer);
  $("toast").textContent = msg;
  $("toast").hidden = false;
  timer = setTimeout(() => ($("toast").hidden = true), 3800);
}
function stopReview() {
  review = "";
  if (activeAnswer) {
    activeAnswer.classList.add("obsolete");
    activeAnswer.textContent =
      "Earlier preview · " +
      activeAnswer.textContent
        .split(" Place this")[0]
        .split(" Please reply")[0]
        .split(" Reply “switch")[0];
    activeAnswer = null;
  }
  if (actions) {
    actions.remove();
    actions = null;
  }
  if (currentChoice) {
    currentChoice.textContent = currentChoice.dataset.summary;
    currentChoice.className = "trace";
    currentChoice = null;
  }
}
function more() {
  limit += 6;
  render();
}
function render() {
  const target = $("cards");
  target.replaceChildren();
  const search = $("lookup").value.toLowerCase().trim(),
    category = $("category").value;
  let matches = items.filter(
    (x) =>
      passFilters(x) &&
      (!onlySaved || favorites.has(x.id)) &&
      (!category || x.cuisine === category) &&
      [x.name, x.restaurant, x.cuisine]
        .join(" ")
        .toLowerCase()
        .includes(search),
  );
  const mode = $("sort").selectedIndex;
  const priority = (x) =>
    [
      "masala dosa",
      "paneer butter masala",
      "hakka noodles",
      "pav bhaji",
      "gulab jamun",
      "idli sambar",
      "biryani",
      "salad",
      "prawn curry",
    ].findIndex((k) => x.name.toLowerCase().includes(k));
  const rank = (x) =>
    (x.price > p.budget ? 100 : 0) +
    (priority(x) < 0 ? 15 : priority(x)) +
    (x.name.includes("(") ? 0.2 : 0);
  matches.sort(
    (a, b) =>
      [
        rank(a) - rank(b) || b.rating - a.rating || a.price - b.price,
        a.eta_minutes - b.eta_minutes,
        a.price - b.price,
        b.rating - a.rating,
      ][mode],
  );
  if (!mode && !onlySaved && !search) {
    const seen = new Set(),
      rest = [];
    matches = matches
      .filter((x) => {
        const key = x.name.split(" (")[0].replace("Mysore ", "");
        if (seen.has(key)) {
          rest.push(x);
          return false;
        }
        seen.add(key);
        return true;
      })
      .concat(rest);
  }
  $("picks").textContent = onlySaved
    ? "Saved dishes"
    : chosen ||
      category ||
      (search || mode || flags.size ? "Matching dishes" : "Picked for you");
  $("more").hidden = matches.length <= limit;
  if (!matches.length) {
    const empty = node(
      target,
      "",
      onlySaved
        ? "Tap a heart on a dish to save it."
        : "No matching dishes. Try another search or check your preferences.",
      "p",
    );
    empty.style.gridColumn = "1 / -1";
  }
  for (const x of matches.slice(0, limit)) {
    const card = node(target, "card", "", "article");
    showcase.reveal(card);
    card.dataset.dish = x.id;
    const image = photo(card, x);
    const eta = node(image, "eta", x.eta_minutes + " min");
    icon(eta, "clock");
    const heart = btn(
      card,
      "like",
      "",
      async (e) => {
        e.stopPropagation();
        heart.disabled = true;
        try {
          const saved = await api("favourite/" + x.id, {}, "PUT");
          if (saved.includes(x.id)) showcase.burst(heart);
          favorites.clear();
          saved.forEach((id) => favorites.add(id));
          render();
        } catch (err) {
          toast(err.message);
          heart.disabled = false;
        }
      },
      "Save " + x.name,
    );
    heart.classList.toggle("on", favorites.has(x.id));
    heart.setAttribute("aria-pressed", favorites.has(x.id));
    icon(heart, "heart");
    const body = node(card, "info", ""),
      row = node(body, "row", "");
    const name = btn(row, "dishName", x.name, () => detail(x));
    name.title = "View dish details";
    node(row, "rating", "★ " + x.rating.toFixed(1));
    const by = btn(body, "byline", x.restaurant + "  ›", (e) => {
      e.stopPropagation();
      openRestaurant(menu.find((r) => r.id === x.restaurant_id));
    });
    by.title = "Browse this restaurant";
    const marker = node(
      image,
      "dietmark " + (x.veg_type === "veg" ? "green" : "meat"),
      "",
    );
    marker.title = diet[x.veg_type];
    marker.setAttribute("aria-label", marker.title);
    const price = node(body, "price", "₹" + x.price);
    btn(
      price,
      "add",
      "+ Add",
      (e) => {
        e.stopPropagation();
        change(x, 1);
      },
      "Add " + x.name,
    );
    card.onclick = (e) => {
      if (!e.target.closest("button")) detail(x);
    };
  }
}
function detail(x) {
  const body = $("detailbody");
  body.replaceChildren();
  photo(body, x);
  node(body, "", x.name, "h2");
  node(
    body,
    "",
    x.restaurant + " · ★ " + x.rating + " · " + x.eta_minutes + " min",
    "p",
  );
  for (const t of [
    diet[x.veg_type],
    x.jain_friendly ? "Jain-friendly" : "",
    "Spice " + x.spice_level + "/5",
  ].filter(Boolean))
    node(body, "tag", t);
  node(
    body,
    "",
    "Listed allergens: " +
      (x.allergens.join(", ").replaceAll("_", " ") || "None listed"),
    "h3",
  );
  node(
    body,
    "",
    "Cuisine image for illustration. Menu labels cannot rule out cross-contact.",
    "p",
  );
  const step = node(body, "row servings", "Portions"),
    amount = node(step, "step", "");
  let qty = 1;
  btn(amount, "", "−", () => adjust(-1), "One fewer portion");
  const counter = node(amount, "", "1", "b");
  btn(amount, "", "+", () => adjust(1), "One more portion");
  function adjust(n) {
    qty = Math.max(1, Math.min(100, qty + n));
    counter.textContent = qty;
    add.textContent = "Add to cart · ₹" + qty * x.price;
  }
  const add = btn(body, "primary wide", "Add to cart · ₹" + x.price, () => {
    $("detail").close();
    change(x, qty);
  });
  $("detail").showModal();
}
function pick(parent, x, select, label = "Add") {
  const row = node(parent, "row pick", "");
  photo(row, x);
  const desc = node(row, "", "");
  node(desc, "", x.name, "h3");
  node(
    desc,
    "",
    x.restaurant + " · ₹" + x.price + " each · " + x.eta_minutes + " min",
    "p",
  );
  btn(row, "add", label, select);
}
function places() {
  $("near").textContent = menu.length + " open";
  $("places").replaceChildren();
  for (const r of [...menu].sort((a, b) => a.distance_km - b.distance_km)) {
    const el = btn($("places"), "place", "", () => openRestaurant(r), r.name);
    showcase.reveal(el);
    const cover = photo(el, r.dishes[0]);
    node(cover, "eta", r.eta_minutes + " min");
    const row = node(el, "row", "");
    node(row, "", r.name, "strong");
    node(row, "rating", "★ " + r.rating);
    node(el, "", r.cuisine + " · " + r.distance_km + " km", "p");
  }
}
function filters() {
  limit = 6;
  render();
}
$("filters").onclick = () => {
  $("filters").classList.toggle("on", $("filterbox").hidden);
  $("filterbox").hidden = !$("filterbox").hidden;
  if (!$("filterbox").hidden) $("lookup").focus();
};
$("reset").onclick = () => {
  $("category").selectedIndex = $("sort").selectedIndex = 0;
  clearFlags();
  $("lookup").value = "";
  filters();
};
$("saved").onclick = () => {
  onlySaved = !onlySaved;
  $("saved").classList.toggle("on", onlySaved);
  filters();
};
$("lookup").oninput = $("category").onchange = $("sort").onchange = filters;
$("more").onclick = more;
document.querySelector(".x").onclick = () => $("detail").close();
function showCart() {
  $("upsell").replaceChildren();
  $("lines").replaceChildren();
  $("bill").replaceChildren();
  const n = cart.items.reduce((n, x) => n + x.quantity, 0);
  $("count").textContent = n;
  $("empty").hidden = !!n;
  $("preview").disabled = !n;
  $("mobile").textContent = "View cart (" + n + ")   ·   ₹" + cart.total;
  $("mobile").hidden = !n || !$("past").hidden;
  $("clear").hidden = !n;
  if (!n) return;
  node(
    $("lines"),
    "sub",
    cart.items[0].restaurant + " · " + cart.eta_minutes + " min",
  );
  for (const x of cart.items) {
    const el = node($("lines"), "row line", "");
    photo(el, x);
    const body = node(el, "", "");
    node(body, "", x.name, "h3");
    node(body, "sub", "₹" + x.price * x.quantity);
    const step = node(el, "step", "");
    btn(
      step,
      "",
      "−",
      () => change(x, x.quantity - 1, "set"),
      "Decrease " + x.name,
    );
    node(step, "", x.quantity, "b");
    btn(
      step,
      "",
      "+",
      () => change(x, x.quantity + 1, "set"),
      "Increase " + x.name,
    );
  }
  addOns();
  btn(
    $("bill"),
    "addressBtn",
    cart.address + ", " + cart.city + "  ›",
    addressBook,
  );
  if (cart.discount)
    node(
      $("bill"),
      "tag green",
      "You save ₹" + cart.discount + " · " + cart.delivery.coupon,
    );
  else if (cart.delivery.coupon)
    node(
      $("bill"),
      "tag warn",
      cart.delivery.coupon + " below minimum · no discount",
    );
  btn(
    $("bill"),
    "linkDeal",
    cart.discount ? "Change offer" : "Apply coupon",
    offers,
  );
  const fill = node(node($("bill"), "meter", ""), "", "");
  fill.style.width = Math.min(100, (cart.total / cart.budget) * 100) + "%";
  if (cart.over_budget) fill.style.background = "var(--orange)";
  node(
    $("bill"),
    "sub",
    "₹" +
      Math.abs(cart.total - cart.budget) +
      (cart.over_budget ? " over budget" : " left in budget"),
  );
  if (cart.over_budget || cart.subtotal > 2000)
    node($("bill"), "tag warn", "Two confirmations required");
  node(node($("bill"), "row total", "Total"), "", "₹" + cart.total);
}
async function refresh() {
  const next = await api("view_cart", {});
  if (cart && JSON.stringify(cart) !== JSON.stringify(next)) stopReview();
  cart = next;
  showCart();
}
async function change(x, quantity, mode = "add") {
  if (busy) return;
  if (
    mode === "add" &&
    cart.items.length &&
    x.restaurant_id !== cart.items[0].restaurant_id
  ) {
    if ($("discovery").hidden) home();
    await send("Select dish " + x.id + " quantity " + quantity);
    return;
  }
  busy = true;
  try {
    cart = await api("add_to_cart", { dish_id: x.id, quantity, mode });
    stopReview();
    showCart();
    if (mode === "add") {
      reward(x);
      showcase.burst($("count"));
    }
    toast(mode === "add" ? x.name + " added" : "Cart updated · ₹" + cart.total);
  } catch (e) {
    toast(e.message);
  } finally {
    busy = false;
  }
}
function showChat(on = true) {
  if ($("stage").hidden) home();
  $("conversation").hidden = !on;
  $("welcome").hidden = on;
  $("hero").classList.toggle("open", on);
  $("resume").hidden = on || !$("feed").childElementCount;
  if (on) {
    $("hero").scrollIntoView({ block: "start" });
    bottom();
  }
}
function bottom() {
  $("feed").scrollTop = $("feed").scrollHeight;
}
function say(text, cls = "bubble") {
  const el = node($("feed"), cls, text);
  bottom();
  return el;
}
async function send(text) {
  if (busy || !text.trim()) return;
  busy = true;
  $("send").disabled = true;
  const marker = review;
  stopReview();
  showChat();
  $("message").value = "";
  say(text, "bubble me");
  const trace = node($("feed"), "trace", "", "details"),
    label = node(trace, "", "Checking your request…", "summary");
  let answer,
    receipt,
    suggestions,
    selection,
    morePages,
    switchMarker,
    lead,
    qty,
    callCount = 0,
    ms = 0,
    order;
  try {
    await read(
      await api("chat", { text, review: marker, smart: $("smart").checked }),
      (line) => {
        const event = JSON.parse(line);
        if (event.planner) node(trace, "", event.planner);
        if (event.tool) {
          callCount++;
          ms += event.ms;
          label.textContent =
            callCount +
            " tool " +
            (callCount === 1 ? "call" : "calls") +
            " · " +
            ms +
            " ms";
          node(
            trace,
            "",
            (event.ok ? "✓ " : "× ") +
              event.tool +
              " · " +
              event.ms +
              " ms " +
              (Object.keys(event.inputs).length
                ? JSON.stringify(event.inputs)
                : ""),
          );
        }
        if (event.switch) switchMarker = event.switch;
        if (event.review) receipt = event;
        if (event.choices) {
          suggestions = event.choices;
          selection = event.selection;
          lead = event.lead;
          morePages = event.more;
          qty = event.quantity;
        }
        if (event.order) order = event.order;
        if (event.delta) {
          if (!callCount) trace.hidden = true;
          answer ??= say("");
          answer.textContent += event.delta;
          bottom();
        }
      },
    );
    await refresh();
    if (receipt && cart.total === receipt.preview) {
      review = receipt.review;
      activeAnswer = answer;
      actions = say("", "actions");
      btn(
        actions,
        "primary",
        (receipt.second ? "Confirm again" : "Yes, confirm") +
          " · ₹" +
          cart.total,
        () => send("yes"),
      );
      btn(actions, "small", "No, keep editing", () => send("no"));
    } else if (switchMarker) {
      review = switchMarker;
      actions = say("", "actions");
      activeAnswer = answer;
      btn(actions, "primary", "Switch cart", () => send("switch cart"));
      btn(actions, "small", "Keep my cart", () => send("no"));
    } else if (suggestions) {
      review = selection;
      answer.textContent = lead + " Which would you like?";
      currentChoice = say("", "choices");
      currentChoice.dataset.summary = suggestions
        .map(
          (x, i) =>
            i +
            1 +
            ". " +
            x.name +
            " · " +
            x.restaurant +
            " · ₹" +
            x.price * qty,
        )
        .join("   /   ");
      suggestions.forEach((x, i) => {
        const changing =
          cart.items.length && cart.items[0].restaurant_id !== x.restaurant_id;
        pick(
          currentChoice,
          { ...x, name: i + 1 + ". " + x.name },
          () => send("choose " + (i + 1)),
          changing ? "Select" : qty > 1 ? "Add × " + qty : "Add",
        );
      });
      if (morePages)
        btn(currentChoice, "small", "Show more items", () =>
          send("show more items"),
        );
    }
    if (order || text.toLowerCase().includes("cancel")) await history();
    if (order && orders[0]?.order_id === order) {
      const live = say("", "progress");
      live.id = "live-" + order + "-" + Date.now();
      live.dataset.track = order;
      progress(live, orders[0]);
      btn($("feed"), "viewBill", "View delivery & receipt →", () => {
        home();
        $("tracking").scrollIntoView({ block: "center" });
      });
    }
    if ($("speak").checked && window.speechSynthesis && answer) {
      speechSynthesis.cancel();
      speechSynthesis.speak(new SpeechSynthesisUtterance(answer.textContent));
    }
    bottom();
  } catch (e) {
    say(e.message);
    trace.hidden = !callCount;
  } finally {
    busy = false;
    $("send").disabled = false;
  }
}
$("composer").onsubmit = (e) => {
  e.preventDefault();
  send($("message").value);
};
document
  .querySelectorAll("[data-text]")
  .forEach((el) => (el.onclick = () => send(el.dataset.text)));
$("preview").onclick = () => {
  checkout();
};
$("clear").onclick = () => change({ id: "" }, 0, "clear");
$("dismiss").onclick = () => showChat(false);
$("resume").onclick = () => showChat();
$("mobile").onclick = () => $("basket").scrollIntoView();
const observe = new IntersectionObserver(([entry]) => {
  $("mobile").style.visibility = entry.isIntersecting ? "hidden" : "";
});
observe.observe($("basket"));
const states = [
  "PLACED",
  "ACCEPTED",
  "PREPARING",
  "OUT_FOR_DELIVERY",
  "DELIVERED",
];
const labels = ["Placed", "Accepted", "Preparing", "On the way", "Delivered"];
function progress(el, o) {
  el.replaceChildren();
  const stage = states.indexOf(o.status);
  if (stage < 0) {
    el.textContent = "Cancelled";
    return;
  }
  labels.forEach((label, i) => node(el, i <= stage ? "done" : "", label));
}
function renderOrder(parent, o) {
  const stage = states.indexOf(o.status);
  if (stage >= 0 && (parent.id === "tracking" || stage < 4))
    ride(parent, o, stage);
  node(
    parent,
    "sub",
    "#" +
      o.order_id.slice(-6) +
      " · " +
      new Date(o.created * 1000).toLocaleString("en-IN"),
  );
  node(parent, "", o.cart.items[0].restaurant + " · ₹" + o.cart.total, "h3");
  node(
    parent,
    "",
    o.cart.items.map((x) => x.quantity + " × " + x.name).join(", "),
    "p",
  );
  btn(parent, "viewBill", "View receipt", () => receiptView(o));
  if (stage === 4)
    btn(
      parent,
      "small reviewMeal",
      o.stars ? "Your rating · " + o.stars + "/5 ★" : "Rate your meal",
      () => rateMeal(o),
    );
  if (stage < 0) node(parent, "tag warn", "Cancelled");
  else {
    const bar = node(parent, "progress", "");
    progress(bar, o);
    if (stage < 3)
      btn(parent, "small", "Cancel order", async () => {
        if (
          !confirm(
            "Cancel the simulated order from " +
              o.cart.items[0].restaurant +
              "?",
          )
        )
          return;
        try {
          await api("cancel_order", { order_id: o.order_id });
          await history();
        } catch (e) {
          toast(e.message);
        }
      });
  }
}
function renderHistory() {
  $("records").replaceChildren();
  if (!orders.length)
    node($("records"), "receipt", "Your first order will appear here.");
  for (const o of orders) {
    renderOrder(node($("records"), "receipt", ""), o);
    document.querySelectorAll("[data-track]").forEach((el) => {
      if (el.dataset.track === o.order_id) progress(el, o);
    });
  }
  const latest = orders[0];
  if (latest && latest.status !== "CANCELLED" && latest.cart.items.length === 1)
    btn($("records").firstChild, "small", "Order again", () => {
      home();
      send("My usual");
    });
  $("tracking").replaceChildren();
  $("tracking").hidden = !latest;
  if (latest) renderOrder($("tracking"), latest);
}
async function history() {
  orders = await api("orders");
  renderHistory();
  const o = orders[0];
  if (
    !o ||
    tracker === o.order_id ||
    ["DELIVERED", "CANCELLED"].includes(o.status)
  )
    return;
  tracker = o.order_id;
  api("events/" + tracker)
    .then((r) =>
      read(r, (line) => {
        const status = line.slice(6);
        if (orders[0]?.order_id === o.order_id && orders[0].status !== status) {
          orders[0].status = status;
          renderHistory();
          say(
            "Order #" +
              o.order_id.slice(-6) +
              " · " +
              (labels[states.indexOf(status)] || "Cancelled"),
            "trace",
          );
        }
      }),
    )
    .catch(() => {
      tracker = "";
      toast("Tracking disconnected. Open Orders to reconnect.");
    });
}
function home(past = false) {
  $("home").classList.toggle("active", !past);
  $("orders").classList.toggle("active", past);
  $("stage").hidden = past;
  $("past").hidden = !past;
  $("discovery").hidden = past;
  showCart();
  window.scrollTo(0, 0);
}
$("home").onclick = () => home();
$("orders").onclick = () => {
  home(true);
  history().catch((e) => toast(e.message));
};
$("account").onclick = $("edit").onclick = () => $("settings").showModal();
$("close").onclick = () => $("settings").close();
const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
function hint(text) {
  $("hint").hidden = !text;
  $("hint").textContent = text;
}
let listening;
$("voice").onclick = () => {
  if (listening) {
    listening.stop();
    return;
  }
  if (!Speech) {
    hint(
      "Speech recognition isn’t available here. On Windows, focus the input and press Win + H.",
    );
    $("message").focus();
    return;
  }
  try {
    const r = (listening = new Speech());
    r.lang = "en-IN";
    r.onstart = () => {
      hint("Listening… Your words will appear for review.");
      $("voice").classList.add("listening");
    };
    r.onresult = (e) => {
      $("message").value = e.results[0][0].transcript;
      hint("Check the transcript before sending.");
      $("message").focus();
    };
    r.onerror = (e) =>
      hint(
        ({
          "not-allowed":
            "Allow microphone access in the site controls next to the address bar, then try again.",
          "audio-capture":
            "Choose a working microphone in your browser and Windows sound settings.",
          network: "Speech recognition could not reach its service.",
          "no-speech":
            "I didn’t hear anything. Try speaking closer to the microphone.",
        }[e.error] || "Speech recognition stopped.") +
          " You can also click the text field and press Win + H on Windows.",
      );
    r.onend = () => {
      listening = null;
      $("voice").classList.remove("listening");
      if ($("hint").textContent.startsWith("Listening")) hint("");
    };
    r.start();
  } catch {
    listening = null;
    hint("Click the message field and try Win + H for Windows dictation.");
  }
};
function syncProfileForm() {
  for (const k of Object.keys(p))
    if ($("profile").elements[k]) $("profile").elements[k].value = p[k] ?? "";
}
async function start() {
  if (token) {
    try {
      p = await api("profile");
    } catch (e) {
      if (!e.message.includes("Bearer")) throw e;
      token = null;
      favorites.clear();
      sessionStorage.clear();
      toast("Previous session expired. Using a new guest cart.");
    }
  }
  if (!token) {
    token = (await api("eval/token", { city: "Bengaluru", diet: "veg" })).token;
    sessionStorage.token = token;
    guest = true;
    sessionStorage.guest = true;
  }
  if (!p) p = await api("profile");
  syncProfileForm();
  $("town").textContent = p.city;
  $("auth").textContent = guest ? "Sign in" : "Profile";
  $("credentials").hidden = $("signup").hidden = $("login").hidden = !guest;
  $("logout").hidden = guest;
  node($("prefs"), "tag green", diet[p.diet]);
  node($("prefs"), "tag", "₹" + p.budget + " budget");
  for (const a of p.allergens)
    node($("prefs"), "tag warn", "No " + a.replace("_", " "));
  const hour = new Date().getHours();
  $("greeting").textContent =
    hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  const features = await api("features");
  $("ai").hidden = !features.smart;
  if (features.smart)
    document.querySelector('label[for="smart"]').textContent = features.provider + " suggestions";
  $("smart").onchange = () => {
    if ($("smart").checked)
      $("smart").checked = confirm(
        `Send food search messages to ${features.provider} for suggestions? Avoid private details. Free-tier providers may use requests to improve their models. You still choose each dish and confirm checkout.`,
      );
  };
  await loadProfile();
  await refresh();
  menu = (await api("search_restaurants", {})).restaurants;
  items = menu.flatMap((r) =>
    r.dishes.map((d) => ({ ...d, cuisine: r.cuisine })),
  );
  for (const c of [...new Set(menu.map((r) => r.cuisine))].sort())
    node($("category"), "", c, "option");
  categoryRail();
  showcase.populate(items);
  render();
  places();
  await history();
  window.addEventListener("focus", () => {
    if (!busy) refresh().catch((e) => toast(e.message));
  });
}
const responsive = () => {
  $("message").placeholder =
    innerWidth <= 930
      ? "Ask Genie for a meal…"
      : "Ask Genie for a dish, a budget or an ETA…";
};
responsive();
window.addEventListener("resize", responsive);
window.addEventListener("DOMContentLoaded", () =>
  start().catch((e) => {
    if (e.message.includes("Bearer")) sessionStorage.clear();
    hint(e.message + ". Reload to reconnect.");
  }),
);
