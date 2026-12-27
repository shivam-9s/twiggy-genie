# Twiggy Genie architecture

## Boundaries

The FastAPI process serves three interfaces. The web client sends authenticated messages to /api/chat and uses the commerce REST endpoints for the side panel. Genie opens a fresh official MCP ClientSession over Streamable HTTP for every turn. The client forwards the bearer token to the configured loopback URL. Never point MCP_URL at an untrusted host. External assistants use /mcp directly. Both transports call the same functions in commerce.py. FastMCP derives schemas from annotations and Pydantic return types. The REST adapter derives JSON body models from those signatures.

The signed-in principal is resolved before dispatch, including MCP initialization. A ContextVar carries identity into each tool. No tool accepts user_id. Passwords use salted scrypt, session tokens use 256 random bits and only their SHA-256 digests enter the sessions table. Sessions expire after 24 hours. Browser storage is per tab. The app starts with an isolated guest account. Signing in switches accounts without merging carts.

## Catalogue and transaction model

The supplied JSON files are read into ID maps at startup. Descriptions are removed on ingestion and never enter a model, search response, or the browser. The browser inserts chat text with textContent. Restaurant is_open is authoritative for this snapshot. Unavailable restaurants have empty orderable menus. The address label is displayed at checkout. ETA uses the supplied coordinates or a fixed centre for the selected city. Travel time in minutes is the ceiling of the Haversine distance in km times 2.5 (24 km/h). Dishes prepare in parallel at one restaurant. The cart uses the slowest dish ETA and has no extra fees.

The active database holds users, profile and cart JSON, live confirmation tickets, dialogue state, sessions, extras and order receipts. DATABASE_URL selects PostgreSQL. The private twiggy schema uses identity keys and double-precision timestamps. The application reuses up to six connections per process with named preparation disabled for transaction pooling. Each authenticated commerce transaction locks the customer row with SELECT FOR UPDATE before reading cart or ticket state. Competing redemptions therefore see the committed ticket rotation or consumption. Startup DDL is serialized by a transaction-scoped advisory lock. Database initialization must succeed before the app starts. The health route reports process and catalogue readiness without continuously waking an idle cloud database.

With no DATABASE_URL, local SQLite uses BEGIN IMMEDIATE. A failed validation rolls back the entire transaction on either backend. A single worker serializes chat turns using striped locks. Multi-worker deployments would also require shared dialogue coordination and rate limiting. A database change is a new store. No local database is uploaded.


## Policy and consent

Every added item and every checkout passes the same profile, location, open-state and allergen checks. Vegetarian excludes egg and meat. Jain additionally requires the dataset flag. Eggetarian permits veg and egg. Nonveg permits all categories. The service normalizes common aliases and checks some explicit ingredient names in addition to supplied labels. Unsupported profile allergens fail validation. This demo cannot establish cross-contact safety or verify unlisted ingredients.

Preview creates a random, expiring capability for the user's exact receipt. Cart edits invalidate it even if the same items are restored. A new preview supersedes it. Profile changes clear the cart. Placement compares the digest and expiry under a write lock and recomputes the receipt. An item subtotal above ₹2,000 or a discounted total above the profile budget rotates the ID on the first approval and returns CONFIRM_AGAIN. Only the second ID can commit. Insertion, cart clearing and ticket consumption commit together. A scheduler is unnecessary for the simulation. The clock determines each 15-second stage and an SSE endpoint emits changes. Cancellation is final before dispatch.

Genie saves a pending ID only after a preview or extra confirmation request. A non-affirmative turn clears the pending approval. An external MCP client is responsible for presenting the prompt and collecting human consent. A bearer-authenticated client can itself call both tools. A confirmation ID proves the API sequence, not human presence. A production payment flow would require a separate trusted approval surface.

## Ask versus act

A deterministic parser extracts dish words, cuisine, quantities, exclusions, spice, budget and time. It uses search results to rank eligible options, preferring items within the default budget, then rating, ETA and price. An explicit cap filters the total. Ambiguity, an absent edit target or a missing restaurant prompts one question. A matched order request adds items, previews, then waits. Swaps are atomic. “My usual” repeats a single-line latest non-cancelled order only when the most recent receipt qualifies. The agent has limited vocabulary, cannot reliably interpret arbitrary negation or complex combinations, and supports a single selection per turn. Use the profile for persistent restrictions. The default path runs locally. No orders are sent to restaurants.

## Additional safeguards in version 2

The UI sends a review reference alongside its confirmation text. Each preview rotates that reference. Retired reviews are labelled and lose their action buttons. The server rejects an outdated browser reference before it can spend the current ticket. The reference is independent of the MCP confirmation ID. MCP clients still follow the documented preview and placement sequence. The dialogue retains the current price, time and dietary limits across cart changes. Server checks also cover direct cart quantity changes.

With Gemini enabled, an explicit opt-in sends the current eligible search message to Google. No stored customer profile, account identifiers, menu descriptions, previous dialogue or tickets are appended. Obvious credential and contact patterns skip the provider. Do not enter private data. The app limits outgoing model calls to ten per rolling minute per process and waits at most eight seconds. Opting out, provider errors and quota limits preserve local parsing. This limit does not replace provider quotas or public API abuse controls.

For discovery, the parser can optionally invoke a model with a single typed search function. The model has no mutation, cancellation or checkout tools. Pydantic rejects unknown keys and invalid numeric ranges. Explicitly parsed constraints take precedence, and MCP still enforces the account profile. Ranked suggestions are saved by dish ID, so choosing “the second one” selects the actual offered item. If no item matches a cuisine or dish, Genie may relax only that part of the search to show alternatives, then waits for selection. The model path uses the same confirmation code as local discovery.

The web client streams the current order over authenticated fetch and server-sent events. Reloading fetches the latest receipts and resumes tracking. Earlier orders refresh when the Orders tab is opened. A meal-time preference for surprise picks is computed using UTC+05:30. Photos are illustrative and never used for ingredient validation.

## Walkthrough

1. In a fresh Bengaluru guest chat request “spicy paneer”, then “make it two”, then “swap the paneer for something less spicy”. Inspect the updated total and trace.
2. Clear the cart, request “10 masala dosa”, then reply “yes” twice. Show that the first reply leaves the cart intact. Ask “track order” or “cancel my order”.
3. Show the unavailable Paneer Biryani in Pune in sample 5. Replacing it silently would violate the dish request. Genie now asks for a different dish. The separate high-value test uses seven D0001 portions to verify the ₹2,000 path with real stock.
4. Show test_clock.py for the race and expiry checks and test_genie.py for cross-account access and injection tests. A manual multi-turn check revealed that an edit could exceed an earlier explicit cap. Genie now carries the cap across chat quantity edits and asks for a revised budget.

## Paging and switching restaurants

The conversation stores the active search arguments, current options and remaining dish IDs, scoped to one user. Each page rechecks availability through search_restaurants. A selection from the browser includes the current list reference. The web client preserves a read-only summary of previous results and removes their controls.

If the current restaurant cannot provide a requested dish, the next search removes the restaurant restriction while retaining the dish, profile and requested constraints. For a replacement, the original price ceiling applies to the proposed new cart. A proposed switch expires after five minutes. The switch operation on add_to_cart compares the old cart and proposed item and validates the new cart in one database transaction. A cart edit invalidates the proposal. A successful switch clears outstanding checkout tickets. The next preview requires fresh order approval.

## Storefront and checkout

At startup the app adds an extras table keyed by user and name. No existing receipt is rewritten. Cart defaults allow older receipts to load. The web client reads offers, favourites and the current city's address book from GET /api/preferences. PUT /api/favourite/{dish_id} toggles a saved dish. PUT /api/address validates the address and checks the new ETA against active limits before committing the address and cart review reset. DELETE /api/address removes a saved label only. The current profile remains the destination until changed.

PUT /api/delivery validates the coupon, delivery instructions, handoff and payment choice. The web client estimates savings from published rules. The server recalculates every amount from catalogue prices in whole rupees, rechecks limits and revokes previous confirmations on every change. Only an eligible coupon reduces the bill. A coupon remains selected if a quantity edit temporarily puts the subtotal below its minimum. Clearing, switching restaurants or placing the order resets delivery options. The web checkout calls preview_order through the same chat path as a typed request. No payment information is collected. Restaurant and courier activity is simulated.

Live status updates drive the delivery illustration. The half-minute and one-minute simulation milestones are independent of the displayed catalogue ETA. PUT /api/orders/{order_id}/rating checks ownership and delivered status before recording one private rating per receipt. The browser draws food steam in a canvas, pauses rendering when hidden and uses local WebP assets. No map, geocoding, payment or animation service is needed.
