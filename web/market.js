let prefs,
  chosen = "",
  foodType,
  checkoutDraft = null;
const flags = new Set();
const tests = {
  quick: (x) => x.eta_minutes < 30,
  good: (x) => x.rating >= 4.5,
  hot: (x) => x.spice_level >= 4,
  value: (x) => x.price < 250,
  jain: (x) => x.jain_friendly && x.veg_type === "veg",
};
function passFilters(x) {
  return (
    (!foodType || foodType.test(x.name)) && [...flags].every((f) => tests[f](x))
  );
}
async function loadProfile() {
  prefs = await api("preferences");
  favorites.clear();
  prefs.saved.forEach((id) => favorites.add(id));
  $("location").title =
    p.address + ", " + p.city + " · Change delivery address";
}
function clearFlags() {
  flags.clear();
  chosen = "";
  foodType = null;
  document.querySelectorAll("[data-flag],.cuisine").forEach((el) => {
    el.classList.remove("active");
    el.setAttribute("aria-pressed", "false");
  });
}
function categoryRail() {
  const defs = [
    ["Dosa", /dosa/i],
    ["Paneer", /paneer/i],
    ["Noodles", /noodles/i],
    ["Pav bhaji", /pav bhaji/i],
    ["Biryani", /biryani/i],
    ["Desserts", /gulab|rasmalai|custard|brownie/i],
    ["Idli", /idli/i],
    ["Paratha", /paratha/i],
    ["Chaat", /chaat|puri/i],
    ["Fried rice", /fried rice/i],
    ["Vada pav", /vada pav/i],
    ["Dal", /dal /i],
    ["Salads", /salad/i],
    ["Seafood", /prawn|crab|fish/i],
    ["Chicken", /chicken/i],
    ["Rolls", /roll/i],
    ["Upma", /upma/i],
    ["Rice", /rice/i],
  ];
  const rail = $("categories");
  rail.replaceChildren();
  for (const [title, re] of defs) {
    const dish = items.find((x) => re.test(x.name));
    if (!dish) continue;
    const tile = btn(
      rail,
      "cuisine",
      "",
      () => {
        const was = chosen === title;
        $("lookup").value = "";
        $("category").selectedIndex = 0;
        onlySaved = false;
        $("saved").classList.remove("on");
        clearFlags();
        if (!was) {
          chosen = title;
          foodType = re;
          tile.classList.add("active");
          tile.setAttribute("aria-pressed", "true");
        }
        filters();
        $("dishTitle").scrollIntoView();
      },
      title,
    );
    tile.style.setProperty("--i", rail.childElementCount - 1);
    photo(tile, dish);
    node(tile, "", title, "span");
  }
  const arrows = () => {
    $("back").disabled = rail.scrollLeft <= 2;
    $("next").disabled =
      rail.scrollLeft + rail.clientWidth >= rail.scrollWidth - 2;
  };
  rail.onscroll = arrows;
  new ResizeObserver(arrows).observe(rail);
  $("next").onclick = () => rail.scrollBy({ left: rail.clientWidth * 0.7 });
  $("back").onclick = () => rail.scrollBy({ left: -rail.clientWidth * 0.7 });
}
document.querySelectorAll("[data-flag]").forEach((el) => {
  el.onclick = () => {
    const name = el.dataset.flag;
    if (flags.has(name)) flags.delete(name);
    else flags.add(name);
    el.classList.toggle("active", flags.has(name));
    el.setAttribute("aria-pressed", flags.has(name));
    filters();
  };
});
$("restaurants").onclick = () => {
  home();
  requestAnimationFrame(() => $("local").scrollIntoView());
};
$("searchTop").onclick = () => {
  home();
  $("reset").click();
  if (onlySaved) $("saved").click();
  if ($("filterbox").hidden) $("filters").click();
  $("dishTitle").scrollIntoView();
  $("lookup").focus({ preventScroll: true });
};
$("lookup").addEventListener("input", () => {
  if (chosen) {
    clearFlags();
    filters();
  }
});
$("category").addEventListener("change", () => {
  if (chosen) {
    clearFlags();
    filters();
  }
});
const sheet = $("sheet");
function page(title, style = "") {
  sheet.className = style;
  $("sheetError").textContent = "";
  $("sheetTitle").textContent = title;
  const box = $("sheetContent");
  box.replaceChildren();
  if (!sheet.open) sheet.showModal();
  sheet.scrollTop = 0;
  return box;
}
$("sheetClose").onclick = () => sheet.close();
sheet.addEventListener("close", () => (checkoutDraft = null));
function showError(e) {
  $("sheetError").textContent = e.message;
}
function field(box, title, name, value = "", tag = "input") {
  const label = node(box, "", title, "label");
  const input = node(label, "", "", tag);
  input.name = name;
  input.value = value;
  return input;
}
function select(box, title, name, value, list) {
  const el = field(box, title, name, "", "select");
  list.forEach((v) => node(el, "", v, "option"));
  el.value = value;
  return el;
}
async function openRestaurant(r) {
  const box = page(r.name, "restaurantMenu");
  const cover = photo(box, r.dishes[0]);
  cover.classList.add("banner");
  node(
    box,
    "",
    r.cuisine +
      "  ·  ★ " +
      r.rating +
      "  ·  " +
      r.distance_km +
      " km  ·  From " +
      r.eta_minutes +
      " min",
    "p",
  );
  const query = field(box, "Search this menu", "menuQuery");
  query.placeholder = "Filter dishes by name";
  const list = node(box, "menuList", "");
  try {
    const data = await api("get_menu", { restaurant_id: r.id });
    function menuRows() {
      list.replaceChildren();
      const lines = data.dishes.filter((d) =>
        d.name.toLowerCase().includes(query.value.trim().toLowerCase()),
      );
      if (!lines.length) node(list, "", "No matching dishes.", "p");
      for (const x of lines) {
        const row = node(list, "menuRow", "");
        photo(row, x);
        const info = node(row, "", "");
        node(info, "", x.name, "h3");
        node(
          info,
          "",
          "₹" + x.price + " · ★ " + x.rating + " · " + x.eta_minutes + " min",
          "p",
        );
        node(
          info,
          "sub",
          diet[x.veg_type] + " · Spice " + x.spice_level + "/5",
        );
        if (x.allergens.length)
          node(
            info,
            "sub",
            "Contains " + x.allergens.join(", ").replaceAll("_", " "),
          );
        btn(row, "add", "+ Add", () => {
          sheet.close();
          change(x, 1);
        });
      }
    }
    query.oninput = menuRows;
    menuRows();
  } catch (e) {
    showError(e);
  }
}
function addOns() {
  const extras = items
    .filter(
      (x) =>
        x.restaurant_id === cart.items[0].restaurant_id &&
        !cart.items.some(
          (i) => i.name.split(" (")[0] === x.name.split(" (")[0],
        ) &&
        x.price + cart.total <= cart.budget,
    )
    .sort((a, b) => b.rating - a.rating);
  if (!extras.length) return;
  const best = extras[0];
  const el = node($("upsell"), "row addon", "");
  photo(el, best);
  const info = node(el, "", "");
  node(info, "", "From the same kitchen", "small");
  node(info, "", best.name, "strong");
  btn(el, "add", "+ ₹" + best.price, () => detail(best));
}
function addressBook(returnToCheckout = false) {
  if (returnToCheckout !== true) returnToCheckout = false;
  const box = page("Deliver to");
  node(box, "", p.city + " · " + p.address, "p");
  btn(box, "linkDeal", "Change city or diet", () => {
    sheet.close();
    $("settings").showModal();
  });
  async function apply(value) {
    try {
      cart = await api("address", value, "PUT");
      p = await api("profile");
      syncProfileForm();
      stopReview();
      await loadProfile();
      menu = (await api("search_restaurants", {})).restaurants;
      items = menu.flatMap((r) =>
        r.dishes.map((d) => ({ ...d, cuisine: r.cuisine })),
      );
      showcase.populate(items);
      render();
      places();
      showCart();
      if (returnToCheckout) checkout();
      else sheet.close();
      toast("Delivery address updated");
    } catch (e) {
      showError(e);
    }
  }
  for (const a of prefs.addresses) {
    const row = node(box, "row savedplace", "");
    const choose = btn(row, "choosePlace", a.label, () => apply(a));
    node(choose, "", a.address, "small");
    btn(row, "removePlace", "Remove", async () => {
      try {
        await api(
          "address?label=" + encodeURIComponent(a.label),
          null,
          "DELETE",
        );
        await loadProfile();
        addressBook(returnToCheckout);
      } catch (e) {
        showError(e);
      }
    });
  }
  node(box, "sectionTitle", "Save an address in " + p.city, "h3");
  const tag = field(
    box,
    "Label",
    "label",
    prefs.addresses.length ? "" : "Home",
  );
  tag.maxLength = 24;
  tag.placeholder = "Home, office or hostel";
  const street = field(box, "Building, street and area", "street");
  street.placeholder = "Enter a demo address";
  street.maxLength = 200;
  const coords = node(box, "", "", "details");
  node(coords, "", "Coordinates for a precise ETA", "summary");
  const pair = node(coords, "row", "");
  const lat = field(pair, "Latitude", "latitude"),
    lng = field(pair, "Longitude", "longitude");
  node(
    box,
    "",
    "Without coordinates, ETA uses the city centre. Use demo details only.",
    "p",
  );
  btn(box, "primary wide", "Save & deliver here", () => {
    if (
      prefs.addresses.some(
        (a) => a.label.toLowerCase() === tag.value.trim().toLowerCase(),
      ) &&
      !confirm("Update the saved address with this label?")
    )
      return;
    apply({
      label: tag.value,
      address: street.value,
      lat: lat.value || null,
      lng: lng.value || null,
    });
  });
  if (returnToCheckout) btn(box, "small", "Back to checkout", checkout);
}
$("location").onclick = () => addressBook();
function money(box, k, v, style = "") {
  const row = node(box, "row cost " + style, "");
  node(row, "", k);
  node(row, "", v);
}
function breakdown(box, c) {
  node(box, "sectionTitle", "Bill details", "h3");
  money(box, "Item subtotal", "₹" + (c.subtotal || c.total));
  money(box, "Delivery", "Free", "credit");
  if (c.discount) money(box, c.delivery.coupon, "− ₹" + c.discount, "credit");
  money(box, "Total", "₹" + c.total, "grand");
}
function quote(c, code) {
  const rule = prefs.offers[code];
  const discount =
    rule && c.subtotal >= rule.minimum
      ? Math.min(rule.maximum, Math.floor((c.subtotal * rule.percent) / 100))
      : 0;
  return {
    ...c,
    discount,
    total: c.subtotal - discount,
    delivery: { ...c.delivery, coupon: code },
  };
}
function offers() {
  const box = page("Offers for you", "vouchers");
  node(box, "", "Apply one code per simulated order.", "p");
  for (const [code, offer] of Object.entries(prefs.offers)) {
    const card = node(box, "voucher", "");
    const discount = quote(cart, code).discount;
    node(card, "coupon", code);
    node(
      card,
      "",
      offer.percent === 100
        ? "₹" + offer.maximum + " off"
        : "Save " + offer.percent + "% up to ₹" + offer.maximum,
      "h2",
    );
    node(card, "", "On food orders of ₹" + offer.minimum + " or more.", "p");
    const active = cart.delivery.coupon === code;
    const action = btn(
      card,
      "small",
      active
        ? "Remove offer"
        : discount
          ? "Apply · Save ₹" + discount
          : "Add ₹" + (offer.minimum - cart.subtotal) + " more",
      async () => {
        try {
          cart = await api(
            "delivery",
            { ...cart.delivery, coupon: active ? "" : code },
            "PUT",
          );
          stopReview();
          showCart();
          sheet.close();
          toast(active ? "Offer removed" : "You saved ₹" + cart.discount);
        } catch (e) {
          showError(e);
        }
      },
    );
    action.disabled = !active && !discount;
  }
  btn(
    box,
    "primary wide",
    cart.items.length ? "Go to checkout" : "Browse dishes",
    () => {
      if (cart.items.length) checkout();
      else {
        sheet.close();
        home();
        $("dishTitle").scrollIntoView();
      }
    },
  );
}
$("offers").onclick = $("deal").onclick = offers;
function checkout() {
  if (!cart.items.length || busy) return;
  const box = page("Checkout", "checkout");
  const del = checkoutDraft || cart.delivery;
  const loc = node(box, "row savedplace", "");
  const dest = node(loc, "", "");
  node(dest, "", "Deliver to " + p.city, "strong");
  node(dest, "", cart.address, "p");
  btn(loc, "edit", "Change", () => {
    checkoutDraft = chosenDetails();
    addressBook(true);
  });
  node(
    box,
    "sectionTitle",
    cart.items[0].restaurant + " · " + cart.eta_minutes + " min",
    "h3",
  );
  for (const x of cart.items)
    money(box, x.quantity + " × " + x.name, "₹" + x.price * x.quantity);
  const method = select(box, "Delivery preference", "handoff", del.handoff, [
    "Meet at door",
    "Leave at door",
    "Meet at gate",
  ]);
  const note = field(
    box,
    "Instructions for delivery (optional)",
    "instructions",
    del.instructions,
  );
  note.placeholder = "e.g. Call at the main gate";
  note.maxLength = 140;
  const cutlery = field(box, "Include cutlery", "cutlery");
  cutlery.type = "checkbox";
  cutlery.checked = del.cutlery;
  cutlery.parentNode.className = "checkrow";
  const pay = select(
    box,
    "Payment preference · simulation",
    "payment",
    del.payment,
    ["Cash on delivery", "UPI on delivery"],
  );
  const promo = field(box, "Available coupons", "coupon", "", "select");
  const empty = node(promo, "", "No coupon", "option");
  empty.value = "";
  for (const [code, rule] of Object.entries(prefs.offers)) {
    const d = quote(cart, code).discount;
    const opt = node(
      promo,
      "",
      code + (d ? " · Save ₹" + d : " · Minimum ₹" + rule.minimum),
      "option",
    );
    opt.value = code;
    opt.disabled = !d;
    if (del.coupon === code && d) opt.selected = true;
  }
  const bill = node(box, "sum", "");
  const chosenDetails = () => ({
    instructions: note.value.trim(),
    cutlery: cutlery.checked,
    handoff: method.value,
    payment: pay.value,
    coupon: promo.value,
  });
  const confirmBtn = btn(box, "primary wide", "Review with Genie", async () => {
    confirmBtn.disabled = true;
    try {
      cart = await api("delivery", chosenDetails(), "PUT");
      stopReview();
      showCart();
      sheet.close();
      home();
      await send("Preview order");
    } catch (e) {
      showError(e);
      confirmBtn.disabled = false;
    }
  });
  const recalc = () => {
    const result = quote(cart, promo.value);
    bill.replaceChildren();
    breakdown(bill, result);
    if (result.total > cart.budget || result.subtotal > 2000)
      node(bill, "tag warn", "Two confirmations required");
    confirmBtn.textContent = "Review with Genie · ₹" + result.total;
    confirmBtn.setAttribute("aria-label", confirmBtn.textContent);
  };
  promo.onchange = recalc;
  recalc();
  node(
    box,
    "",
    "You’ll confirm the final order in chat. No money will be collected.",
    "p",
  );
}
function receiptView(o) {
  const box = page("Order receipt", "receiptSheet");
  const c = o.cart;
  node(
    box,
    "",
    "Simulation · #" + o.order_id + " · " + o.status.replaceAll("_", " "),
    "p",
  );
  node(box, "sectionTitle", c.items[0].restaurant, "h3");
  node(
    box,
    "",
    new Date(o.created * 1000).toLocaleString("en-IN") + " · " + c.city,
    "p",
  );
  for (const x of c.items)
    money(box, x.quantity + " × " + x.name, "₹" + x.price * x.quantity);
  breakdown(box, c);
  node(box, "sectionTitle", c.address, "h3");
  node(
    box,
    "",
    c.delivery.handoff +
      " · " +
      c.delivery.payment +
      " · " +
      (c.delivery.cutlery ? "Cutlery included" : "No cutlery"),
    "p",
  );
  if (c.delivery.instructions) node(box, "", c.delivery.instructions, "p");
  node(box, "", "Demo receipt only. No payment or real delivery.", "p");
  btn(box, "primary wide", "Print or save as PDF", () => window.print());
}

function rateMeal(o) {
  const box = page("How was your meal?");
  node(box, "sectionTitle", o.cart.items[0].restaurant, "h3");
  node(box, "", o.cart.items.map((x) => x.name).join(", "), "p");
  const stars = node(box, "stars", "");
  const caption = node(
    box,
    "",
    "Choose a rating from 1 to 5. Only you can see it.",
    "p",
  );
  let value = o.stars;
  const buttons = Array.from({ length: 5 }, (_, i) =>
    btn(stars, "", "★", () => select(i + 1), i + 1 + " out of 5"),
  );
  const submit = btn(box, "primary wide", "Save rating", async () => {
    submit.disabled = true;
    try {
      const data = await api(
        "orders/" + o.order_id + "/rating",
        { stars: value },
        "PUT",
      );
      const item = orders.find((x) => x.order_id === o.order_id);
      if (item) item.stars = data.stars;
      renderHistory();
      sheet.close();
      toast("Thanks! Your rating has been saved.");
    } catch (e) {
      showError(e);
      submit.disabled = false;
    }
  });
  function select(n) {
    value = n;
    buttons.forEach((b, i) => {
      b.classList.toggle("lit", i < n);
      b.setAttribute("aria-pressed", i + 1 === n);
    });
    if (n)
      caption.textContent =
        ["", "Poor", "Fair", "Good", "Very good", "Excellent"][n] +
        " · Private rating";
    submit.disabled = !n;
  }
  select(value);
}
