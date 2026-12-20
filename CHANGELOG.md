# Changelog

All notable changes to the `rsroute` Python package are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions reflect the package metadata in `pyproject.toml`.

---

## [0.1.3] - 2026-12-20

### Added
- **Status-Code-Aware Error Handling**:
  - Added `rsroute/error.py` with a dedicated exception hierarchy inheriting from `RSRouteError` (`status_code = 500`):
    - `InvalidRequest` (`400`) — invalid request or query parameters
    - `AuthenticationError` (`401`) — missing, malformed, or invalid `master_key`
    - `SchemaError` (`422`) — missing or invalid response/request schema
    - `RateLimitError` (`429`) — upstream provider rate limit or quota exceeded
    - `InvalidAPIkey` (`503`) — provider API key missing or unconfigured on the server
    - `TimeOutError` (`504`) — upstream provider timeout
    - `UnknownError` (`500`) — fallback for any unexpected status code
  - Added `rsroute/error_classifier.py` with `verify_status(status_code, error_message)`, which validates `200` responses and raises the matching typed exception for non-`200` responses.
  - Added `correct_status_code.md` as a reference guide detailing HTTP and JSON `status_code` mappings across all RSRoute server routes and response templates.
  - Added `tests/test_error_handling.py` covering exception metadata, `verify_status()` mappings, missing `status_code` schema errors, agent tool-loop error propagation, and request/network exception wrapping.

### Changed
- **Response Validation in `BaseEstimator.invoke()`**:
  - `rsroute/base.py` now enforces the presence of `"status_code"` in JSON responses from the RSRoute server (raising `SchemaError` if absent) and passes `"status_code"` and `"error"` through `verify_status()` before returning the payload.
- **Test Suite Updates**:
  - Updated mocked server responses in `tests/test_rsroute.py` and `tests/test_wrapper.py` to include `"status_code": 200` and `"error": "No Error Found"` to match the status-code response format.
  - Updated `TestUrls.test_urls_and_endpoints` in `tests/test_rsroute.py` to verify `PARAMS_URL` for provider `/parameters` routes instead of deprecated `URLS` / `END_POINTS` parameter keys, and updated `TestChatGPT.test_org_id_alias` and `TestGPTAgent.test_org_id_alias` to pass `organization_id`.
  - Added wrapper status-code error tests to `tests/test_wrapper.py`.
- Bumped package version from `0.1.2` to `0.1.3` in `pyproject.toml`.

---

## [0.1.2] - 2026-12-08

### Added
- **Unified Model & Agent Wrappers (`rsroute/wrapper.py`)**:
  - Added `init_chat_model(provider, ...)` and `init_agent_model(provider, ...)` (exported directly from `rsroute`) so callers can initialize any supported provider (`gemini`, `openai`, `mistral`, `openrouter`, `groq`) through one consistent interface.
  - Added `PROVIDERS` and `PROVIDERS_AGENT` registries, automatic filtering of provider-specific keyword arguments via constructor inspection, and `max_token` → `max_tokens` alias support.
  - Added `tests/test_wrapper.py` covering common parameters, provider-specific parameter filtering, aliases, error cases, and end-to-end mocked invocations.

### Changed
- Updated `README.md` with the list of supported providers (`OpenAI`, `OpenRouter`, `Google AI Studio (Gemini)`, `Groq`, `MistralAI`).
- Bumped package version from `0.1.1` to `0.1.2` in `pyproject.toml`.

---

## [0.1.1] - 2026-11-12

### Added
- **OpenRouter Support**:
  - Added `ChatOpenRouter` (alias `OpenRouter`) and `OpenRouterAgent` (alias `ChatOpenRouterAgent`) with support for `app_title`, `app_url`, `app_categories`, `max_retries`, `providers`, and single-item list content unwrapping.
- **OpenAI Support**:
  - Added `ChatGPT` (alias `ChatOpenAI`) and `GPTAgent` (aliases `OpenAIAgent`, `ChatGPTAgent`) with support for `use_response_api`, `max_retries`, and `organization_id`.
  - Added `get_org_id()` in `rsroute/base.py` to automatically look up OpenAI organization IDs from environment variables or `.env` files (`org_id`, `ORG_ID`, `organization_id`, `ORGANIZATION_ID`, `openai_org_id`, `OPENAI_ORG_ID`).
- **Prebuilt Agent Tools (`rsroute.tools`)**:
  - Added `web_search` (DuckDuckGo via `ddgs`), `search_wikipedia` (`wikipediaapi`), sandboxed `run_command`, `run_python_code`, `run_python_file`, `check_server_online`, and `get_providers_params`.
- **Agent Execution Tracking**:
  - Updated `BaseEstimatorAgent.invoke()` to record executed tool names in `result["tools_used"]` and accumulate token counts in `usage_metadata` across tool-calling turns.
- **URL Registry Refactor (`rsroute/urls.py`)**:
  - Centralized provider base URLs and added `PARAMS_URL` mapping for each provider's `/parameters` endpoint.

### Changed
- Updated packaging metadata in `pyproject.toml` (`requires-python = ">=3.10"`, added `requests`, `langchain-core`, `rich`, `python-dotenv`, configured `uv_build` and `pytest` paths) and pinned runtime dependencies in `requirements.txt`.
- Bumped package version from `0.1.0` to `0.1.1` in `pyproject.toml`.

### Documentation & Tests
- Updated `README.md` with OpenRouter and OpenAI chat/agent examples.
- Added `server_request_guide.md` documenting all RSRoute HTTP endpoints, parameters, authentication rules, and JSON schemas.
- Expanded `tests/test_rsroute.py` with OpenRouter and OpenAI unit tests.

---

## [0.1.0] - 2026-10-30

### Added
- **Core Package & Base Classes (`rsroute/base.py`)**:
  - Initialized the `rsroute` project structure, URL/endpoint definitions (`rsroute/urls.py`), and top-level exports (`rsroute/__init__.py`).
  - Implemented `BaseEstimator` with `.invoke()`, `.__call__()`, `.generate()`, `.get_params()`, `system_prompt` formatting, and automatic `master_key` resolution from arguments, environment variables, or `.env` (`rsroute_token`, `master_key`, `rsroute_key`, `rsroute_master_key`).
  - Implemented `BaseEstimatorAgent` with LangChain `StructuredTool` validation, automatic ReAct-style tool-calling loop, `max_tool_calls` guard, and direct single-turn `.ainvoke()`.
- **Provider Clients & Agents**:
  - **Google Gemini**: `ChatGemini` and `GeminiAgent` (including `thinking_level`, `thinking_budget`, and response content unwrapping).
  - **MistralAI**: `ChatMistral` (aliases `ChatMistralAI`, `MistralAI`) and `MistralAgent`.
  - **Groq**: `ChatGroq` and `GroqAgent`.
- **Tests & Documentation**:
  - Created initial unit test suite in `tests/test_rsroute.py` and initial usage guide in `README.md`.
  - Tagged `v0.1` on 2026-10-27 with initial Gemini & Mistral chat/agent support, followed by Groq, `MistralAgent`, and base class refinements on 2026-10-30.
