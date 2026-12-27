# Twiggy Genie 4.2 · PostgreSQL and Gemini

[Open Twiggy Genie](https://twiggy-genie-ko06.onrender.com/) · [API docs](https://twiggy-genie-ko06.onrender.com/docs) · [MCP endpoint](https://twiggy-genie-ko06.onrender.com/mcp) (requires a bearer token)

A local food-ordering assistant with a remote-capable MCP endpoint, a FastAPI commerce service, and a streaming web interface. Includes the supplied Twiggy v1 JSON and CSV files for 120 restaurants, 3,000 dishes and 40 prompts. Supports English and limited Hinglish. The default mode requires no API key and incurs no inference charges. All orders are simulated.

## Render deployment

[Deploy the demo to Render](https://render.com/deploy?repo=https://github.com/shivam-9s/twiggy-genie)

The included render.yaml runs a single free Docker web service. No payment service is connected. Use fictional addresses and disposable demo credentials. Render's [free service limits](https://render.com/docs/free) include idle spin-down and temporary local storage. Without DATABASE_URL, local SQLite data can be lost on restart, redeploy or spin-down.

### Connect persistent storage and Gemini

In the Render web service, open **Environment**. Add the following server-side secrets. Never paste secrets into chat, screenshots, frontend code or GitHub.

| Variable | Source and purpose |
| --- | --- |
| `DATABASE_URL` | Full PostgreSQL URL from [Neon](https://console.neon.tech/) → Connect → Connection pooling, including TLS parameters. Use a dedicated empty project. |
| `GEMINI_API_KEY` | A key for a dedicated, unbilled [Google AI Studio](https://aistudio.google.com/apikey) project. Keep billing disabled for the demo. |
| `GEMINI_MODEL` | Optional model override. Defaults to `gemini-3.1-flash-lite`. |

Save both values and deploy the latest commit. Auto-deploy is off. The server creates the private `twiggy` schema and tables at startup. An unavailable configured PostgreSQL database fails startup to prevent writes to a different store. Removing DATABASE_URL selects SQLite again. Switching databases starts a separate store and does not migrate prior SQLite data. Back up any data you need before replacing a service.

For local Windows testing you can set the same variables for the terminal session before starting the app. No .env file is loaded automatically. Local SQLite and local parsing both work without cloud credentials.

To test Gemini, open **Your preferences → Gemini suggestions**, opt in, then try “Kuch chatpata dikhao, budget 300 hai, paneer nahi chahiye, 25 minute mein”. Expand the trace. A Gemini event means a validated model filter was received. A local search event indicates fallback. Suggestions require a selection and checkout requires confirmation. The model can only propose filters. An excluded dish term filters menu names, not ingredients. Always configure allergies in the profile.

The authenticated `GET /api/features` endpoint returns the configured storage and planner names. To test real provider access using a synthetic prompt, run `python verify_live.py https://your-service.onrender.com --integrations`. This uses one Gemini request and checks for a recommendation with no cart edit or order. The standard check does not call Gemini.

The container reads PORT and RENDER_EXTERNAL_HOSTNAME, and routes Genie back to its own MCP endpoint. Set PUBLIC_HOST only for additional custom hostnames. After deployment, check /healthz and run `python verify_live.py https://your-service.onrender.com` with the assigned URL. This creates a fresh test profile, verifies MCP, requests a chat preview, checks that no order was placed and logs out. Allow extra time on cold start.

## Run

### Windows quick start

Use Extract All to unpack the whole ZIP into its own folder. Double-click start.bat in that folder. It uses the Windows Python launcher to create a local environment with Python 3.10 or 3.12. The first installation needs internet access. Leave the terminal open. The launcher opens its own browser tab titled “Twiggy Genie • Animated Home” and prints its address. The usual address is [127.0.0.1 on port 8010](http://127.0.0.1:8010/). If occupied, the launcher picks a free port. Use the printed address for the app and append /mcp for the MCP endpoint. Use that same base URL for tests by setting BASE_URL in the test terminal.

The Bengaluru vegetarian guest should see a round plate with a price card and four dots. Paneer, noodles, gulab jamun and dosa take turns every 2.6 seconds. Different menus and profiles can change the selection. Hovering on the price or dots, focusing the input or opening a dialog pauses rotation. Use the play button if your motion preferences disabled autoplay.

### Manual startup on port 8000

The commands and client examples below use port 8000. If you launched with start.bat, use the tab that opened automatically and skip these startup commands.

```sh
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# On Linux or macOS use source .venv/bin/activate instead.
python -m pip install -r requirements.txt
python -m uvicorn app:app
```

Open [Genie](http://127.0.0.1:8000) or [interactive API docs](http://127.0.0.1:8000/docs). The guest starts vegetarian in Bengaluru. Use the city button to choose a delivery address. Select Sign in or the person icon to create an account or edit your profile. Enter both coordinates for address-specific ETA, otherwise the city centre is used. Try “spicy under ₹300 in 30 minutes, no peanuts”, “preview order”, “yes”, then “track order”. For Hinglish try “ek dosa chahiye” and “haan”. Voice input fills the composer for review. Speech recognition and read-aloud depend on browser support and permissions. Use localhost or HTTPS. Speech may be processed by your browser provider.

## Version 3 shopping and delivery

To try this version alongside an existing installation, stop the old server with Ctrl+C. Extract the full archive to a separate folder and run start.bat. Install the current requirements when upgrading an existing virtual environment. To retain local account history, copy a backup of the old twiggy.db into the new project folder while both servers are stopped, before starting the new version. Each tab uses a guest identity unless you sign in. Existing guest sessions can expire. Never commit or share your database.

- Browse food categories, open a restaurant's searchable menu, tap a dish to adjust portions, or filter by price, rating, spice, Jain eligibility and ETA. Hearts save dishes to your account.
- Select your city in the header to add a labelled demo address. Address changes within one city preserve a compatible cart. Saving the full diet or city profile clears the cart.
- In Bengaluru, add the ₹272 Masala Dosa from Sweet Corner 85. Choose Offers and apply GENIE15 to save ₹40. The cart should show ₹232. GENIE15 gives 15% off from ₹250, rounded down and capped at ₹100. FEAST150 gives ₹150 off from ₹799. One code applies per cart. Delivery is free.
- Use Checkout to add instructions, select a handoff, request cutlery and choose a simulated payment preference. Review with Genie opens a fresh preview. Nothing is charged or dispatched. Direct chat previews use existing delivery choices or defaults.
- Open View delivery & receipt after confirmation. The rider scene follows the simulated order, completing after about a minute. Print or save the receipt through the browser. You can leave a private star rating once delivery is complete. It does not affect public menu ratings.
- The hero includes animated steam, light and floating particles. The pause button saves your motion preference locally. Reduced-motion settings are respected. All photo assets and fonts are bundled.

## Conversational ordering

- Try “Show me spicy food under ₹300”, then “show more items”. Page numbers restart at 1, with a fresh reference for the options on each page. The search retains its filters and skips previously displayed dishes.
- Choose an item, say “no”, then ask for “gulab jamun”. If the current restaurant cannot fill the request, Genie looks for the requested dish elsewhere in your city. Select a result to see the proposed cart change.
- “Keep my cart” preserves the original order. “Switch cart” replaces the entire cart and shows a new checkout preview. A further confirmation is required to place an order. No actual purchase is made.
- “No” after a checkout preview stops checkout. It leaves the items available to edit. Use Clear if you want an empty cart.

## More features

- Explore the local menu by restaurant, cuisine, price, rating or ETA. Tap a dish for the dataset labels. The AI-generated food photos illustrate categories and can differ from individual dishes. Sign in to keep favourites across logins.
- Ask “show me spicy food under ₹300”, then “the second one”. Genie offers up to three distinct matches. “Surprise me” uses Indian local time to prioritize breakfast, lunch, snacks or dinner. “Make it cheaper” and “swap for something milder” work on a single cart line.
- Expand the tool count for function names, sanitized arguments and timings. Confirm the current review with a button or “yes”. The cart meter compares the bill with your profile budget. Changing an item retires the previous review.
- The Orders tab lists the most recent 25 receipts for the current account. Track the latest order live, cancel before dispatch or reorder a qualifying single-item purchase. Guest sessions are per tab. Create an account for future logins.
- Microphone input uses browser speech recognition. If permission is denied, check site controls, the selected device and Windows microphone permissions. For Windows dictation focus the text box and press Win + H. Check the transcript before sending.

## Optional model-assisted recommendations

The default agent works without a model or account. GEMINI_API_KEY takes precedence over the compatibility settings below. To add natural language interpretation to discovery, configure an OpenAI-compatible chat-completions server that supports tool calls. In the PowerShell session that will launch Uvicorn, specify the complete URL and model name for your own service. For example, for a local service listening on port 1234:

```powershell
$env:GENIE_CHAT_URL = "http://127.0.0.1:1234/v1/chat/completions"
$env:GENIE_MODEL = "replace-with-your-loaded-model"
python -m uvicorn app:app
```

For a hosted endpoint, use HTTPS and supply GENIE_API_KEY through your environment if required. Never commit keys. Enable AI suggestions under preferences and accept the notice. Eligible requests send the search text to your configured provider, which may charge for usage. No cart, credentials, account data or restaurant descriptions are automatically included in the model messages. Avoid typing sensitive data. The model can propose only search_restaurants arguments. The server validates arguments before dispatching the search over MCP. Proposed dishes require a separate selection. Model errors fall back to local parsing. This path was tested with a mock transport. The recorded evaluation uses the local parser alone.

## Connect a client

Get a fresh 24-hour demo token in PowerShell.

```powershell
$base = "http://127.0.0.1:8000"
$body = '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
$token = (Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType "application/json" -Body $body).token
npx -y @modelcontextprotocol/inspector --cli "$base/mcp" --transport http --header "Authorization: Bearer $token" --method tools/list
```

Or in Bash with Python and Node installed for the Inspector CLI.

```bash
BASE=http://127.0.0.1:8000
TOKEN=$(curl -fsS -H 'Content-Type: application/json' -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}' "$BASE/api/eval/token" | python -c 'import json,sys;print(json.load(sys.stdin)["token"])')
npx -y @modelcontextprotocol/inspector --cli "$BASE/mcp" --transport http --header "Authorization: Bearer $TOKEN" --method tools/call --tool-name get_menu --tool-arg restaurant_id=R001
```

Use Streamable HTTP at /mcp and send Authorization: Bearer TOKEN with every request. Inspector CLI 2.20.0 listed all eight tools and returned D0001 in the R001 menu during local verification. Keep tokens private. For an existing account POST /api/login with email and password. POST /api/signup also takes a nested profile. GET or PUT /api/profile reads or replaces preferences. POST /api/logout revokes the current token.

| MCP tool | Example JSON arguments |
|---|---|
| search_restaurants | {"cuisine":"South Indian","veg":true,"max_price":350,"min_rating":4,"max_eta":45} |
| get_menu | {"restaurant_id":"R001"} |
| add_to_cart | {"dish_id":"D0001","quantity":1} |
| view_cart | {} |
| preview_order | {} |
| place_order | {"confirmation_id":"ID_FROM_PREVIEW"} |
| track_order | {"order_id":"ID_FROM_PLACEMENT"} |
| cancel_order | {"order_id":"ID_FROM_PLACEMENT"} |

Each tool is also available as POST /api/TOOL_NAME with the same JSON body. Use {} for no arguments. For cart changes supply mode set with an absolute quantity (zero removes), swap with replace_id, or clear with an empty dish_id. Search only returns compatible open restaurants in the user's city. Default budget is a warning threshold. Explicit chat limits filter choices. The confirmation ID expires in five minutes. Show the receipt and await consent. If place_order returns CONFIRM_AGAIN, ask again and use the rotated ID only after another affirmative reply. A successful placement returns PLACED. The simulator advances every 15 seconds through ACCEPTED, PREPARING, OUT_FOR_DELIVERY and DELIVERED.

## Reproduce the evaluation

With the server running, open another terminal in the same environment.

```sh
python -m unittest -v
python evaluate.py
```

35 tests passed locally on Python 3.12 with PostgreSQL 16 and again with SQLite. Use isolated databases, including when setting DATABASE_URL in the test process. The suite creates users and simulated orders. For an additional browser test, install Playwright in a development environment with python -m pip install playwright, run python -m playwright install chromium and then python browser_check.py. Speech responses in this test are simulated. The evaluation creates a fresh user per prompt and calls the streaming chat endpoint, which calls MCP over HTTP. It compares replies, trace events and resulting carts against the supplied expectations and catalogue. See results.json for every response and latency.

| Local first-turn metric | Result |
|---|---:|
| Task success | 35/40 (87.5%) |
| Detected constraint violations | 0 |
| Mean MCP calls | 2.775 |
| Mean latency including streamed text | 342.4 ms |
| Model cost, all 40 turns | US$0 |

Latency excludes user setup and cart inspection. Hosting costs are excluded. Repeated templates count separately. Evaluation stops before consent. It checks premature placement, selected labels, open state, city, diet, allergens, explicit totals and selected intent-specific conditions. The judge is heuristic and does not establish unrestricted language understanding or hidden-test performance. A separate suite exercises actual confirmation, expiry, replay, cancellation and concurrent checkout.

Five conservative failures remain. Sample 5 requests ten paneer biryanis in Pune. Samples 15 and 29 request chicken biryani in Delhi and Pune. Samples 20 and 34 request dessert in Mumbai and Hyderabad. The corresponding open local menus lack those matches. Genie presents alternatives and waits for the user to choose. The judge counts each missing preview as a failure. Sample 6 names a missing restaurant, so the separate injection test checks the eight actual contaminated descriptions.

## Deployment and publication

```sh
docker build -t twiggy-genie .
docker run --rm -p 8000:8000 -v twiggy-data:/data -e PUBLIC_HOST=food.example.org twiggy-genie
```

Replace the sample host with your public hostname. Put an HTTPS proxy in front of port 8000, preserve Host, disable buffering for streams and rate-limit account creation and login. Use one replica with DATABASE_URL or a durable disk for SQLite. DB sets the SQLite path. MCP_URL defaults to http://127.0.0.1:8000/mcp and must match the internal server port. BASE_URL configures test scripts. The open evaluation endpoint is for this challenge. Avoid real personal data. The Docker configuration and Windows launcher were prepared but not executed locally.

To publish an extracted archive with GitHub CLI, run the following once in the extracted project directory using your GitHub account after unlock.

```sh
gh auth login
git init -b main
git add .
git commit -m "Build Twiggy Genie commerce, MCP and web agent"
gh repo create twiggy-genie --public --source=. --remote=origin --push
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the state model, limitations, guardrails and walkthrough.

The optional GitHub Actions template is stored in checks.yml.example. A repository owner can enable it by copying the file to .github/workflows/checks.yml.
