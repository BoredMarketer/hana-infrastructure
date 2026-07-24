#!/usr/bin/env python3

import hashlib
import hmac
import json
import os
import re
import secrets
import string
import time
import urllib.error
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from energy_service import get_current_snapshot, get_public_snapshot


HOST = "0.0.0.0"
PORT = 8080

ENERGY_PASSPHRASE_SHA256 = os.environ.get(
    "ENERGY_PASSPHRASE_SHA256",
    "",
).strip().lower()
PUBLIC_STATUS_URL = os.environ.get(
    "PUBLIC_STATUS_URL",
    "http://dashboard-api:8080/api/v1/status.json",
)
SESSION_TTL_SECONDS = int(os.environ.get("SESSION_TTL_SECONDS", "3600"))

OLLAMA_URL = os.environ.get(
    "OLLAMA_URL",
    "http://host.docker.internal:11434",
).rstrip("/")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "gemma3:4b")
SYSTEM_PROMPT_PATH = os.environ.get(
    "SYSTEM_PROMPT_PATH",
    "/config/system_prompt.txt",
)
DOMAIN_KNOWLEDGE_PATH = os.environ.get(
    "DOMAIN_KNOWLEDGE_PATH",
    "/config/domain_knowledge.txt",
)
OLLAMA_TIMEOUT_SECONDS = int(
    os.environ.get("OLLAMA_TIMEOUT_SECONDS", "120")
)

SESSIONS: dict[str, float] = {}

OUT_OF_SCOPE_TERMS = {
    "eve",
    "marauder",
    "marauders",
    "barg",
    "barghest",
    "capital ship",
    "capital ships",
    "isk",
    "skill queue",
    "skill queues",
    "corporation",
    "corp hangar",
    "japanese",
    "nihongo",
    "romaji",
    "hokkaido",
    "aomori",
    "furano",
    "obihiro",
    "abashiri",
    "travel",
    "hotel",
    "restaurant",
    "recipe",
    "wordpress",
    "seo",
}

ENERGY_TERMS = {
    "power",
    "energy",
    "solar",
    "pv",
    "battery",
    "soc",
    "state of charge",
    "grid",
    "electricity",
    "inverter",
    "load",
    "consumption",
    "generation",
    "production",
    "charging",
    "discharging",
    "reserve",
    "forecast",
    "kilowatt",
    "kilowatts",
    "kw",
    "kwh",
    "watt",
    "watts",
    "weather",
    "rain",
    "temperature",
    "heat index",
    "telemetry",
    "dashboard",
}

PRIVATE_TERMS = {
    "yesterday",
    "last week",
    "last month",
    "history",
    "historical",
    "trend",
    "compare",
    "comparison",
    "daily",
    "weekly",
    "monthly",
    "cost",
    "bill",
    "imported",
    "exported",
    "grid supply",
    "energy independence",
    "household usage",
    "raw telemetry",
    "influx",
    "query",
    "custom analysis",
    "forecast tomorrow",
    "tomorrow forecast",
}


HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ikabbod Energy Assistant</title>
  <style>
    :root {
      color-scheme: dark;
      --background: #0d1216;
      --surface: #182128;
      --surface-soft: #202b33;
      --text: #f5f7f8;
      --muted: #aebac2;
      --border: #2b3942;
      --accent: #f3a712;
      --danger: #ef6461;
      --healthy: #69c779;
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      min-height: 100vh;
      background:
        radial-gradient(circle at top right, #23323d 0, transparent 35%),
        var(--background);
      color: var(--text);
      font-family:
        Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont,
        "Segoe UI", sans-serif;
    }

    main {
      width: min(850px, calc(100% - 28px));
      margin: 0 auto;
      padding: 56px 0;
    }

    .eyebrow {
      color: var(--accent);
      font-size: .8rem;
      font-weight: 800;
      letter-spacing: .14em;
      text-transform: uppercase;
    }

    h1 {
      margin: 12px 0;
      font-size: clamp(2.2rem, 6vw, 4.8rem);
      letter-spacing: -.055em;
      line-height: 1;
    }

    .intro {
      max-width: 680px;
      color: var(--muted);
      line-height: 1.6;
    }

    .panel {
      margin-top: 34px;
      padding: 22px;
      border: 1px solid var(--border);
      border-radius: 20px;
      background: rgba(24, 33, 40, .92);
    }

    #messages {
      min-height: 280px;
      max-height: 520px;
      overflow-y: auto;
      padding: 4px;
    }

    .message {
      margin: 14px 0;
      padding: 14px 16px;
      border-radius: 14px;
      line-height: 1.55;
      white-space: pre-wrap;
    }

    .assistant {
      background: var(--surface-soft);
      border: 1px solid var(--border);
    }

    .user {
      margin-left: 12%;
      background: rgba(243, 167, 18, .13);
      border: 1px solid rgba(243, 167, 18, .35);
    }

    .error {
      border-color: rgba(239, 100, 97, .5);
    }

    form {
      display: grid;
      gap: 12px;
      margin-top: 18px;
    }

    textarea,
    input {
      width: 100%;
      border: 1px solid var(--border);
      border-radius: 13px;
      background: #11181d;
      color: var(--text);
      padding: 14px;
      font: inherit;
    }

    textarea {
      min-height: 92px;
      resize: vertical;
    }

    button {
      justify-self: end;
      border: 0;
      border-radius: 12px;
      background: var(--accent);
      color: #18130a;
      padding: 12px 18px;
      font-weight: 800;
      cursor: pointer;
    }

    button:disabled {
      opacity: .5;
      cursor: wait;
    }

    #passphraseRow {
      display: none;
    }

    .scope {
      margin-top: 18px;
      color: var(--muted);
      font-size: .9rem;
    }

    .status {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      margin-top: 18px;
      color: var(--muted);
      font-size: .9rem;
    }

    .dot {
      width: 9px;
      height: 9px;
      border-radius: 999px;
      background: var(--healthy);
    }
  </style>
</head>
<body>
  <main>
    <p class="eyebrow">Home energy</p>
    <h1>Ask about the power system.</h1>
    <p class="intro">
      This assistant is restricted to this home's solar production, battery,
      household demand, grid use, energy forecasts, relevant weather, and
      telemetry health.
    </p>

    <div class="status">
      <span class="dot"></span>
      Energy-only scope enabled
    </div>

    <section class="panel">
      <div id="messages">
        <div class="message assistant">
Try asking:
• What is the battery state of charge?
• How much solar are we producing?
• Is the telemetry healthy?
• What is the current weather?
        </div>
      </div>

      <form id="chatForm">
        <textarea
          id="question"
          placeholder="Ask a home-energy question..."
          required
        ></textarea>

        <div id="passphraseRow">
          <input
            id="passphrase"
            type="password"
            autocomplete="current-password"
            placeholder="Energy passphrase"
          >
        </div>

        <button id="sendButton" type="submit">Ask</button>
      </form>
    </section>

    <p class="scope">
      Questions about EVE, travel, Japanese, general knowledge, or unrelated
      homelab systems are not available here.
    </p>
  </main>

<script>
  const form = document.getElementById("chatForm");
  const messages = document.getElementById("messages");
  const question = document.getElementById("question");
  const passphrase = document.getElementById("passphrase");
  const passphraseRow = document.getElementById("passphraseRow");
  const sendButton = document.getElementById("sendButton");

  let sessionToken = localStorage.getItem("energySessionToken") || "";

  function addMessage(text, type, isError = false) {
    const element = document.createElement("div");
    element.className = `message ${type}${isError ? " error" : ""}`;
    element.textContent = text;
    messages.appendChild(element);
    messages.scrollTop = messages.scrollHeight;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const text = question.value.trim();
    if (!text) return;

    sendButton.disabled = true;

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          question: text,
          passphrase: passphrase.value,
          session_token: sessionToken
        })
      });

      const result = await response.json();

      if (result.session_token) {
        sessionToken = result.session_token;
        localStorage.setItem("energySessionToken", sessionToken);
        passphrase.value = "";
        passphraseRow.style.display = "none";
      }

      if (result.requires_passphrase) {
        passphraseRow.style.display = "block";
        passphrase.focus();
      }

      addMessage(
        result.display_question || "[Request submitted]",
        "user"
      );

      addMessage(
        result.answer || "No response was returned.",
        "assistant",
        !response.ok
      );
    } catch (error) {
      addMessage(
        "The Energy Assistant is currently unavailable.",
        "assistant",
        true
      );
    } finally {
      sendButton.disabled = false;
      question.value = "";
      question.focus();
    }
  });
</script>
</body>
</html>
"""


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def contains_term(text: str, terms: set[str]) -> bool:
    return any(term in text for term in terms)



def llm_route(question: str) -> dict[str, Any]:
    prompt = f"""
You are an intent classifier.

Return ONLY valid JSON.

Possible scopes:
- public
- private
- none

Possible intents:
- current_status
- history
- forecast
- comparison
- diagnostics
- explanation
- other

Return exactly:

{{
  "topic": "<battery|solar|grid|house|weather|system|other>",
  "intent": "<intent>",
  "scope": "<public|private|none>",
  "out_of_scope": true,
  "confidence": 0.0
}}

Question:
{question}
"""

    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "format": "json",
        "messages": [
            {
                "role": "system",
                "content": "You are an intent classifier. Respond with JSON only."
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        "options": {
            "temperature": 0
        },
    }

    request = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read().decode("utf-8"))

    return json.loads(result["message"]["content"])



def classify(question: str) -> str:
    normalized = normalize(question)

    if not normalized:
        return "empty"

    has_energy_term = contains_term(normalized, ENERGY_TERMS)
    has_out_of_scope_term = contains_term(
        normalized,
        OUT_OF_SCOPE_TERMS,
    )

    # An explicit non-energy topic remains outside this assistant's scope.
    if has_out_of_scope_term and not has_energy_term:
        return "out_of_scope"

    # Questions without an identifiable home-energy topic are rejected.
    if not has_energy_term:
        return "out_of_scope"

    # Historical, account-sensitive, or detailed analytical requests require
    # private access. Current snapshot questions remain public by default.
    if (
        contains_term(normalized, PRIVATE_TERMS)
        or requires_private_energy_data(question)
        or "model number" in normalized
        or "serial number" in normalized
        or "equipment model" in normalized
    ):
        return "private"

    return "public"


def clean_sessions() -> None:
    now = time.time()
    expired = [
        token
        for token, expiry in SESSIONS.items()
        if expiry <= now
    ]

    for token in expired:
        SESSIONS.pop(token, None)


def valid_session(token: str) -> bool:
    clean_sessions()
    expiry = SESSIONS.get(token)
    return bool(expiry and expiry > time.time())


def verify_passphrase(candidate: str) -> bool:
    if not ENERGY_PASSPHRASE_SHA256 or not candidate:
        return False

    candidate_hash = hashlib.sha256(
        candidate.encode("utf-8")
    ).hexdigest()

    return hmac.compare_digest(
        candidate_hash,
        ENERGY_PASSPHRASE_SHA256,
    )


def create_session() -> str:
    token = secrets.token_urlsafe(32)
    SESSIONS[token] = time.time() + SESSION_TTL_SECONDS
    return token


def extract_inline_passphrase(
    question: str,
) -> tuple[str, str, bool]:
    """Remove a verified passphrase before routing or LLM processing.

    Only complete tokens whose starting position is within the first
    50 characters are considered. Surrounding punctuation is ignored
    during verification but preserved in the cleaned question.
    """

    for match in re.finditer(r"\S+", question):
        if match.start() >= 50:
            break

        raw_token = match.group(0)
        candidate = raw_token.strip(string.punctuation)

        if not candidate or not verify_passphrase(candidate):
            continue

        leading_length = (
            len(raw_token)
            - len(raw_token.lstrip(string.punctuation))
        )
        trailing_length = (
            len(raw_token)
            - len(raw_token.rstrip(string.punctuation))
        )

        secret_start = match.start() + leading_length
        secret_end = (
            match.end() - trailing_length
            if trailing_length
            else match.end()
        )

        cleaned_question = (
            question[:secret_start]
            + question[secret_end:]
        )
        display_question = (
            question[:secret_start]
            + "[private]"
            + question[secret_end:]
        )

        cleaned_question = re.sub(
            r"[ \t]{2,}",
            " ",
            cleaned_question,
        )
        cleaned_question = re.sub(
            r"\s+([,.;:!?])",
            r"\1",
            cleaned_question,
        ).strip()

        display_question = re.sub(
            r"[ \t]{2,}",
            " ",
            display_question,
        )
        display_question = re.sub(
            r"\s+([,.;:!?])",
            r"\1",
            display_question,
        ).strip()

        return (
            cleaned_question,
            display_question,
            True,
        )

    return question.strip(), question.strip(), False


def fetch_status() -> dict[str, Any]:
    request = urllib.request.Request(
        PUBLIC_STATUS_URL,
        headers={"Accept": "application/json"},
        method="GET",
    )

    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def value_or_unknown(value: Any, suffix: str = "") -> str:
    if value is None:
        return "not currently available"

    return f"{value}{suffix}"


def nested_value(
    data: dict[str, Any],
    *keys: str,
) -> Any:
    current: Any = data

    for key in keys:
        if not isinstance(current, dict):
            return None

        current = current.get(key)

    return current


def format_fact_value(
    value: Any,
    suffix: str = "",
) -> str:
    if value is None:
        return "unavailable"

    if isinstance(value, float):
        rendered = f"{value:.2f}".rstrip("0").rstrip(".")
    else:
        rendered = str(value)

    return f"{rendered}{suffix}"


def build_derived_facts(status: dict[str, Any]) -> list[str]:
    battery_status = nested_value(
        status,
        "battery",
        "status",
    )
    battery_power = nested_value(
        status,
        "battery",
        "power_kw",
    )
    solar_power = nested_value(
        status,
        "solar",
        "power_kw",
    )
    house_load = nested_value(
        status,
        "house",
        "load_kw",
    )
    system_stale = nested_value(
        status,
        "system",
        "stale",
    )

    conclusions: list[str] = []

    if isinstance(solar_power, (int, float)):
        if solar_power > 0:
            conclusions.append(
                "- Confirmed: solar is currently producing power."
            )
        else:
            conclusions.append(
                "- Confirmed: no solar production is currently reported."
            )
    else:
        conclusions.append(
            "- Solar production cannot be determined because "
            "the measurement is unavailable."
        )

    if battery_status:
        conclusions.append(
            f"- Confirmed: the published battery status is "
            f"{battery_status}."
        )
    elif isinstance(battery_power, (int, float)):
        conclusions.append(
            "- The battery has a reported power value, but its "
            "charging or discharging direction cannot be confirmed "
            "without the published status."
        )
    else:
        conclusions.append(
            "- Battery activity cannot be determined from the "
            "available measurements."
        )

    if house_load is None:
        conclusions.extend([
            "- Household demand is unavailable.",
            "- Missing household-demand data is not a cause of battery behavior; "
            "it only prevents confirmation of the cause.",
            "- Never say the battery is discharging because household demand "
            "is unavailable.",
            "- It cannot be determined whether solar production is "
            "greater than, equal to, or less than household demand.",
            "- It cannot be confirmed whether the battery is supplying "
            "household demand.",
            "- Do not claim that solar exceeds household demand.",
            "- Do not claim that household demand exceeds solar "
            "production.",
        ])
    elif (
        isinstance(house_load, (int, float))
        and isinstance(solar_power, (int, float))
    ):
        difference = solar_power - house_load

        if difference > 0.05:
            conclusions.append(
                "- Solar production is greater than the reported "
                "household load."
            )
        elif difference < -0.05:
            conclusions.append(
                "- Reported household load is greater than solar "
                "production."
            )
        else:
            conclusions.append(
                "- Solar production and household load are "
                "approximately balanced."
            )

    if system_stale is True:
        conclusions.extend([
            "- The snapshot is stale.",
            "- Current conditions may have changed since these "
            "measurements were published.",
        ])
    elif system_stale is False:
        conclusions.append(
            "- The snapshot is not marked stale."
        )

    return conclusions


def build_facts(status: dict[str, Any]) -> str:
    battery_soc = nested_value(
        status,
        "battery",
        "soc_pct",
    )
    battery_status = nested_value(
        status,
        "battery",
        "status",
    )
    battery_power = nested_value(
        status,
        "battery",
        "power_kw",
    )
    reserve_time = (
        nested_value(
            status,
            "battery",
            "reserve_time",
        )
        or nested_value(
            status,
            "battery",
            "reserve",
            "expected",
        )
        or nested_value(
            status,
            "forecast",
            "reserve_time",
        )
    )

    solar_power = nested_value(
        status,
        "solar",
        "power_kw",
    )
    solar_today = nested_value(
        status,
        "solar",
        "today_kwh",
    )

    house_load = nested_value(
        status,
        "house",
        "load_kw",
    )

    weather_condition = nested_value(
        status,
        "weather",
        "condition",
    )
    temperature = nested_value(
        status,
        "weather",
        "temperature_c",
    )

    system_health = nested_value(
        status,
        "system",
        "health",
    )
    system_stale = nested_value(
        status,
        "system",
        "stale",
    )
    source_age = nested_value(
        status,
        "system",
        "source_age_s",
    )

    lines = [
        "Current observations",
        "",
        "Battery",
        (
            "- State of charge: "
            f"{format_fact_value(battery_soc, '%')}"
        ),
        (
            "- Published status: "
            f"{format_fact_value(battery_status)}"
        ),
        (
            "- Published power: "
            f"{format_fact_value(battery_power, ' kW')}"
        ),
    ]

    if reserve_time is not None:
        lines.append(
            "- Estimated reserve time: "
            f"{format_fact_value(reserve_time)}"
        )

    lines.extend([
        "",
        "Solar",
        (
            "- Current production: "
            f"{format_fact_value(solar_power, ' kW')}"
        ),
        (
            "- Energy generated today: "
            f"{format_fact_value(solar_today, ' kWh')}"
        ),
        "",
        "Household",
        (
            "- Current load: "
            f"{format_fact_value(house_load, ' kW')}"
        ),
        "",
        "Weather",
        (
            "- Condition: "
            f"{format_fact_value(weather_condition)}"
        ),
        (
            "- Temperature: "
            f"{format_fact_value(temperature, ' °C')}"
        ),
        "",
        "Telemetry",
        (
            "- Health state: "
            f"{format_fact_value(system_health)}"
        ),
        (
            "- Snapshot stale: "
            f"{str(bool(system_stale)).lower()}"
        ),
    ])

    if source_age is not None:
        lines.append(
            "- Published source age: "
            f"{format_fact_value(source_age, ' seconds')}"
        )

    lines.extend([
        "",
        "Derived conclusions and reasoning limits",
        *build_derived_facts(status),
    ])

    return "\n".join(lines)


def load_text_file(
    path: str,
    label: str,
) -> str:
    try:
        with open(
            path,
            "r",
            encoding="utf-8",
        ) as source_file:
            content = source_file.read().strip()
    except OSError as error:
        raise RuntimeError(
            f"Unable to read {label}: {error}"
        ) from error

    if not content:
        raise RuntimeError(f"{label.capitalize()} is empty")

    return content


def load_system_prompt() -> str:
    return load_text_file(
        SYSTEM_PROMPT_PATH,
        "system prompt",
    )


def load_domain_knowledge() -> str:
    return load_text_file(
        DOMAIN_KNOWLEDGE_PATH,
        "domain knowledge",
    )

def requires_private_energy_data(question: str) -> bool:
    normalized = question.casefold()

    private_terms = (
        "grid today",
        "grid usage",
        "grid supply",
        "grid import",
        "grid export",
        "from the grid",
        "imported today",
        "exported today",
        "historical",
        "history",
        "yesterday",
        "last week",
        "last month",
        "this week",
        "this month",
        "compare",
        "trend",
        "daily usage",
        "household usage",
        "energy independence",
    )

    return any(term in normalized for term in private_terms)


def requires_llm(question: str) -> bool:
    text = normalize(question)

    interpretive_terms = {
        "why",
        "explain",
        "analysis",
        "analyze",
        "interpret",
        "what is happening",
        "what's happening",
        "possible cause",
        "possible causes",
        "reason",
        "reasons",
        "recommend",
        "should i",
        "should we",
        "is this normal",
        "unusual",
        "problem",
        "issue",
    }

    return contains_term(text, interpretive_terms)


def ollama_answer(
    question: str,
    status: dict[str, Any],
    mode: str,
) -> str:
    system_prompt = load_system_prompt()
    domain_knowledge = load_domain_knowledge()

    if mode == "private":
        access_context = """Conversation mode: PRIVATE

The user has already been authenticated by the backend.

Available capabilities:
- Live private energy telemetry
- Detailed household power data
- Grid import and export data
- Battery telemetry
- Solar telemetry
- Forecast and analytical data present in the supplied dataset
- Historical and private analytics when present in the supplied dataset

Rules:
- Do not mention the passphrase.
- Do not mention authentication unless the user explicitly asks.
- Answer directly and provide useful detail.
- Use only data actually supplied by the backend.
- Clearly distinguish measured values, derived values, and uncertainty.
- Never invent unavailable historical data or measurements.
"""

        observations = (
            "Private energy telemetry:\n"
            + json.dumps(
                status,
                indent=2,
                sort_keys=True,
                default=str,
            )
        )
    else:
        access_context = """Conversation mode: PUBLIC

Available capabilities:
- Current public energy snapshot
- Public battery, solar, household, weather, and system-health data

Unavailable capabilities:
- Private telemetry
- Historical telemetry
- Account-sensitive analytics

Rules:
- Answer directly using only the supplied public snapshot.
- Never infer or expose private or historical information.
- Clearly state when the supplied snapshot is insufficient.
- Do not claim that authentication has occurred.
"""

        observations = build_facts(status)

    user_message = f"""Use the domain context and supplied observations to answer the user's home-energy question.

Domain context:
{domain_knowledge}

Supplied observations:
{observations}

User question:
{question}

Answer the question directly. Do not merely repeat the observations.
"""

    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "messages": [
            {
                "role": "system",
                "content": (
                    system_prompt
                    + "\n\n"
                    + access_context
                ),
            },
            {
                "role": "user",
                "content": user_message,
            },
        ],
        "options": {
            "temperature": 0.1,
            "top_p": 0.9,
            "num_ctx": 4096,
            "num_predict": 300,
        },
        "keep_alive": "30m",
    }

    request = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    with urllib.request.urlopen(
        request,
        timeout=OLLAMA_TIMEOUT_SECONDS,
    ) as response:
        result = json.loads(
            response.read().decode("utf-8")
        )

    message = result.get("message") or {}
    answer = str(message.get("content") or "").strip()

    if not answer:
        raise RuntimeError("Ollama returned an empty response")

    return answer


def format_power(power_w: Any) -> str:
    try:
        power = float(power_w)
    except (TypeError, ValueError):
        return "unavailable"

    if abs(power) >= 1000:
        return f"{power / 1000:.2f} kW"

    return f"{power:.0f} W"


def private_energy_answer(
    question: str,
    energy: dict[str, Any],
) -> str:
    grid = energy.get("grid") or {}
    battery = energy.get("battery") or {}
    solar = energy.get("solar") or {}
    house = energy.get("house") or {}

    direction = grid.get("direction", "unknown")
    grid_power = format_power(grid.get("power_w"))
    solar_power = format_power(solar.get("power_w"))
    house_load = format_power(house.get("load_w"))
    battery_power = format_power(battery.get("power_w"))

    if direction == "import":
        grid_sentence = (
            f"The home is currently importing approximately "
            f"{grid_power} from the grid."
        )
    elif direction == "export":
        grid_sentence = (
            f"The home is currently exporting approximately "
            f"{grid_power} to the grid."
        )
    elif direction == "idle":
        grid_sentence = (
            "The home is approximately grid-neutral right now."
        )
    else:
        grid_sentence = (
            "Instantaneous grid direction is currently unavailable."
        )

    answer = (
        f"{grid_sentence}\n\n"
        f"Solar: {solar_power}\n"
        f"Household load: {house_load}\n"
        f"Battery: {battery.get('status', 'unknown')} at "
        f"{battery.get('soc_pct', 'unknown')}% "
        f"({battery_power})\n"
        f"Grid import today: "
        f"{grid.get('import_today_kwh', 'unavailable')} kWh\n"
        f"Grid export today: "
        f"{grid.get('export_today_kwh', 'unavailable')} kWh\n"
        f"Data age: {energy.get('sample_age_s', 'unknown')} seconds"
    )

    if energy.get("stale") is True:
        answer += "\n\nWarning: the private telemetry is stale."

    if grid.get("method") == "derived_power_balance":
        answer += (
            "\n\nInstantaneous grid flow is estimated from the "
            "site power balance."
        )

    return answer


def public_answer(question: str, status: dict[str, Any]) -> str:
    text = normalize(question)

    solar = status.get("solar") or {}
    battery = status.get("battery") or {}
    weather = status.get("weather") or {}
    system = status.get("system") or {}
    house = status.get("house") or {}

    if any(term in text for term in ("solar", "pv", "generation", "production")):
        power = value_or_unknown(solar.get("power_kw"), " kW")
        today = value_or_unknown(solar.get("today_kwh"), " kWh")

        return (
            f"Current solar production is {power}. "
            f"Solar generation today is {today}."
        )

    if any(term in text for term in ("battery", "soc", "state of charge")):
        soc = value_or_unknown(battery.get("soc_pct"), "%")
        state = battery.get("status") or "unknown"
        power = value_or_unknown(battery.get("power_kw"), " kW")
        reserve = battery.get("reserve_time") or "not currently available"

        return (
            f"The battery is at {soc} and is currently {state}. "
            f"Battery power is {power}. "
            f"The estimated 30% reserve time is {reserve}."
        )

    if any(term in text for term in ("weather", "rain", "temperature", "heat index")):
        condition = weather.get("condition") or "unknown"
        temperature = value_or_unknown(weather.get("temperature_c"), "°C")
        heat_index = value_or_unknown(weather.get("heat_index_c"), "°C")
        rain = value_or_unknown(weather.get("rain_probability_pct"), "%")

        return (
            f"Current conditions are {condition}. "
            f"Temperature is {temperature}, heat index is {heat_index}, "
            f"and rain probability is {rain}."
        )

    if any(term in text for term in ("health", "telemetry", "stale", "dashboard")):
        health = system.get("health") or "unknown"
        age = value_or_unknown(system.get("source_age_s"), " seconds")
        stale = bool(system.get("stale"))

        return (
            f"The public energy data status is {health}. "
            f"The newest published source data is {age} old. "
            f"Stale-data status is {'yes' if stale else 'no'}."
        )

    if any(term in text for term in ("house", "load", "consumption", "demand")):
        load = value_or_unknown(house.get("load_kw"), " kW")
        return f"Current household load is {load}."

    return (
        "That is an energy-related question, but the current public snapshot "
        "does not contain enough information to answer it. Historical and "
        "detailed analysis requires private energy access."
    )


class Handler(BaseHTTPRequestHandler):
    server_version = "IkabbodEnergyAssistant/0.1"

    def log_message(self, format_string: str, *args: Any) -> None:
        print(
            f'{self.address_string()} - '
            f'[{self.log_date_time_string()}] '
            f'{format_string % args}',
            flush=True,
        )

    def send_bytes(
        self,
        content: bytes,
        content_type: str,
        status: int = 200,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "connect-src 'self'; "
            "img-src 'self' data:; "
            "frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(content)

    def send_json(
        self,
        payload: dict[str, Any],
        status: int = 200,
    ) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_bytes(body, "application/json; charset=utf-8", status)

    def do_HEAD(self) -> None:
        if self.path == "/healthz":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", "3")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            return

        if self.path == "/":
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            return

        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:
        if self.path == "/healthz":
            self.send_bytes(b"ok\n", "text/plain; charset=utf-8")
            return

        if self.path == "/":
            self.send_bytes(
                HTML.encode("utf-8"),
                "text/html; charset=utf-8",
            )
            return

        self.send_json(
            {"error": "not_found"},
            HTTPStatus.NOT_FOUND,
        )

    def do_POST(self) -> None:
        if self.path != "/api/chat":
            self.send_json(
                {"error": "not_found"},
                HTTPStatus.NOT_FOUND,
            )
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0

        if length <= 0 or length > 16384:
            self.send_json(
                {"answer": "Invalid request."},
                HTTPStatus.BAD_REQUEST,
            )
            return

        try:
            payload = json.loads(
                self.rfile.read(length).decode("utf-8")
            )
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_json(
                {"answer": "Invalid request."},
                HTTPStatus.BAD_REQUEST,
            )
            return

        raw_question = str(
            payload.get("question", "")
        ).strip()
        passphrase = str(payload.get("passphrase", ""))
        session_token = str(payload.get("session_token", ""))

        authenticated = valid_session(session_token)
        new_session_token = None

        (
            question,
            display_question,
            inline_authenticated,
        ) = extract_inline_passphrase(raw_question)

        if inline_authenticated and not authenticated:
            new_session_token = create_session()
            session_token = new_session_token
            authenticated = True

        if (
            not authenticated
            and verify_passphrase(passphrase)
        ):
            new_session_token = create_session()
            session_token = new_session_token
            authenticated = True

        # The raw question is intentionally not used after preprocessing.
        # Classification, telemetry routing, logging, and Ollama receive only
        # the cleaned question.
        raw_question = ""

        if not question:
            classification = "empty"
        else:
            classification = classify(question)

        # A valid authenticated session establishes private mode for every
        # in-scope energy question. Public mode remains the default when no
        # valid session exists.
        if authenticated and classification not in {
            "empty",
            "out_of_scope",
        }:
            classification = "private"

        if classification == "empty":
            self.send_json(
                {
                    "answer": "Enter a home-energy question.",
                    "display_question": display_question,
                },
                HTTPStatus.BAD_REQUEST,
            )
            return

        if classification == "out_of_scope":
            self.send_json({
                "answer": (
                    "This assistant only answers questions about this "
                    "home's energy system."
                ),
                "display_question": display_question,
            })
            return

        if classification == "private":
            if not authenticated:
                self.send_json({
                    "answer": (
                        "That question requires access to private energy "
                        "data. Enter the energy passphrase to continue."
                    ),
                    "requires_passphrase": True,
                    "display_question": display_question,
                })
                return

            try:
                energy = get_current_snapshot()

                try:
                    answer = ollama_answer(
                        question,
                        energy,
                        mode="private",
                    )
                    response_source = "private_ollama"
                except (
                    urllib.error.URLError,
                    urllib.error.HTTPError,
                    TimeoutError,
                    json.JSONDecodeError,
                    RuntimeError,
                    OSError,
                ) as error:
                    print(
                        "Private Ollama request failed; "
                        f"using deterministic fallback: {error}",
                        flush=True,
                    )
                    answer = private_energy_answer(
                        question,
                        energy,
                    )
                    response_source = "private_fallback"
            except (
                urllib.error.URLError,
                urllib.error.HTTPError,
                TimeoutError,
                json.JSONDecodeError,
                RuntimeError,
                OSError,
            ) as error:
                print(
                    f"Private energy query failed: {error}",
                    flush=True,
                )
                self.send_json(
                    {
                        "answer": (
                            "Private energy telemetry is temporarily "
                            "unavailable."
                        ),
                        "session_token": (
                            new_session_token or session_token
                        ),
                        "display_question": display_question,
                    },
                    HTTPStatus.BAD_GATEWAY,
                )
                return

            self.send_json({
                "answer": answer,
                "source": response_source,
                "data_source": "private_influxdb",
                "session_token": (
                    new_session_token or session_token
                ),
                "display_question": display_question,
            })
            return

        try:
            status = get_public_snapshot()
        except (
            urllib.error.URLError,
            urllib.error.HTTPError,
            TimeoutError,
            json.JSONDecodeError,
        ) as error:
            print(f"Status fetch failed: {error}", flush=True)
            self.send_json(
                {
                    "answer": (
                        "The public energy snapshot is temporarily "
                        "unavailable."
                    ),
                    "display_question": display_question,
                },
                HTTPStatus.BAD_GATEWAY,
            )
            return

        try:
            answer = ollama_answer(
                question,
                status,
                mode="public",
            )
            response_source = "public_ollama"
        except (
            urllib.error.URLError,
            urllib.error.HTTPError,
            TimeoutError,
            json.JSONDecodeError,
            RuntimeError,
            OSError,
        ) as error:
            print(
                f"Ollama request failed; using fallback: {error}",
                flush=True,
            )
            answer = public_answer(question, status)
            response_source = "public_fallback"

        self.send_json({
            "answer": answer,
            "source": response_source,
            "display_question": display_question,
            "session_token": (
                new_session_token or session_token
                if authenticated
                else None
            ),
        })


def main() -> None:
    if not ENERGY_PASSPHRASE_SHA256:
        raise RuntimeError(
            "ENERGY_PASSPHRASE_SHA256 is not configured"
        )

    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Energy Assistant listening on {HOST}:{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
