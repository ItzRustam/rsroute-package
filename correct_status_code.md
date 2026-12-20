# RSRoute HTTP Status Code Guide

> **Purpose**: Complete audit of every endpoint, error check, and exception handler across the RSRoute codebase, showing **which HTTP status code** to return in each place, along with **current vs. updated snippets** so both the HTTP status code and the JSON `status_code` field match.

---

## 1. Quick Summary (Status Code Cheat Sheet)

| Category / Condition                                                                                                                                               | Status Code                                        | Meaning                                                       | Where It Happens                                                                                     |
| :----------------------------------------------------------------------------------------------------------------------------------------------------------------- | :------------------------------------------------- | :------------------------------------------------------------ | :--------------------------------------------------------------------------------------------------- |
| **Success** (`GET /`, `GET /parameters`, valid `/chat`, valid `/agent`)                                                                                            | **`200`** (`OK`)                                   | Request succeeded                                             | All routes on normal completion                                                                      |
| **Client Validation / Bad Input** (`InvalidRequest`, bad `tools_info`, `query=None`, missing `organization_id` from both body & `.env`, invalid model init params) | **`400`** (`Bad Request`)                          | Client sent invalid or incomplete request parameters          | Model/Agent init (`try...except`), `model(query)` `InvalidRequest`, OpenAI missing `organization_id` |
| **Auth Error (Client)** (`master_key` is `None`, empty `""`, doesn't start with `RSRoute_`, or doesn't match `RSRoute_MASTER_KEY`)                                 | **`401`** (`Unauthorized`)                         | Missing, malformed, or wrong `master_key` from client         | `if AUTH_ENABLE:` block via `auth(master_key)` in all `/chat` & `/agent` routes                      |
| **Schema / Type Validation** (wrong JSON types like string for `temperature`)                                                                                      | **`422`** (`Unprocessable Entity`)                 | FastAPI automatic Pydantic/Body validation failure            | Handled automatically by FastAPI                                                                     |
| **Upstream Rate Limit / Quota** (429 from Gemini / OpenAI / Groq / Mistral / OpenRouter)                                                                           | **`429`** (`Too Many Requests`)                    | Upstream LLM provider throttled the request                   | `result = model(query)` `except` block                                                               |
| **Server Misconfiguration / Unhandled Bug** (`RSRoute_MASTER_KEY` missing/invalid in `.env`, or unexpected internal crash)                                         | **`500`** (`Internal Server Error`)                | Server configuration or internal failure (not client's fault) | `auth()` server-env checks, unhandled exceptions                                                     |
| **Upstream Provider Failure** (invalid upstream provider API key in `.env`, provider 5xx, `ConnectError`, generation failure)                                      | **`502`** (`Bad Gateway`)                          | RSRoute acted as proxy/gateway and upstream provider failed   | `result = model(query)` `except` block                                                               |
| **Provider Not Configured on Server** (`GOOGLE_API_KEY`, `MISTRAL_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `OPENAI_API_KEY` missing in `.env`)              | **`503`** (`Service Unavailable`) *(or **`500`**)* | Server doesn't have that provider's API key configured yet    | `if os.getenv("<PROVIDER>_API_KEY"):` `else:` block in all routes                                    |
| **Upstream Request Timeout** (`Timeout`, `ReadTimeout`, `APITimeoutError`)                                                                                         | **`504`** (`Gateway Timeout`)                      | Upstream LLM provider took too long to respond                | `result = model(query)` `except` block                                                               |

---

## 2. How to Return Both `status_code` in JSON and HTTP Status Code

Right now, FastAPI routes return `response.model_dump()` (a `dict`), so FastAPI always responds with **HTTP 200**.

To return **both** `status_code` inside the JSON body **and** the matching HTTP status code on the HTTP response:
1. Add `status_code: int = 200` to `ResponseTemplate` (`ChatTemplate`) and `AgentTemplate` in `app/server/tools.py`.
2. Return `JSONResponse(status_code=status_code, content=response.model_dump())` (from `fastapi.responses import JSONResponse`), or pass `res: Response` in the route signature and set `res.status_code = status_code`.

---

## 3. File-by-File Audit & Code Snippets

---

### File 1: `app/server/tools.py`

**Folder**: `app/server/`  
**What needs to change**:
- `ResponseTemplate` (lines 28–42) and `AgentTemplate` (lines 44–57) need `status_code: int = 200`.
- `convertAgentResponse` (lines 60–87) and `convertResponse` (lines 90–114) should accept `status_code: int = 200` and return a `JSONResponse` (or set `status_code` on the template).
- Optionally add helper functions `make_error_response(...)` and `classify_runtime_error(exc)` so every route stays DRY and consistent.

**Current snippet** (`app/server/tools.py`, lines 28–57 & 88–112):
```python
class ResponseTemplate(BaseModel):
    """FastAPI server response Template."""
    content : Any
    query : Any
    error : str
    login : bool
    auth: bool
    usage_metadata : Optional[dict] = None
    response_metadata : Optional[dict] = None
    initlized_parameters : Optional[dict] = None

ChatTemplate = ResponseTemplate

class AgentTemplate(BaseModel):
    """FastAPI server response Template For Agent."""
    content : Any
    tool_calls : Optional[List[Dict[Any, Any]]] = []
    query : Any
    error : str
    login : bool
    auth: bool
    usage_metadata : Optional[dict] = None
    response_metadata : Optional[dict] = None
    initlized_parameters : Optional[dict] = None
```

**Change it to**:
```python
from fastapi import status
from fastapi.responses import JSONResponse

class ResponseTemplate(BaseModel):
    """FastAPI server response Template."""
    status_code: int = status.HTTP_200_OK
    content: Any
    query: Any
    error: str
    login: bool
    auth: bool
    usage_metadata: Optional[dict] = None
    response_metadata: Optional[dict] = None
    initlized_parameters: Optional[dict] = None

ChatTemplate = ResponseTemplate

class AgentTemplate(BaseModel):
    """FastAPI server response Template For Agent."""
    status_code: int = status.HTTP_200_OK
    content: Any
    tool_calls: Optional[List[Dict[Any, Any]]] = []
    query: Any
    error: str
    login: bool
    auth: bool
    usage_metadata: Optional[dict] = None
    response_metadata: Optional[dict] = None
    initlized_parameters: Optional[dict] = None


def send_template(template: BaseModel) -> JSONResponse:
    """Return JSONResponse with HTTP status_code matching template.status_code."""
    return JSONResponse(
        status_code=template.status_code,
        content=template.model_dump(),
    )


def classify_runtime_error(exc: Exception) -> int:
    """Map runtime exceptions from model(query) to appropriate HTTP status codes."""
    msg = str(exc).lower()
    if exc.__class__.__name__ == "InvalidRequest":
        return status.HTTP_400_BAD_REQUEST          # 400
    if "timeout" in msg or "timed out" in msg:
        return status.HTTP_504_GATEWAY_TIMEOUT      # 504
    if "rate limit" in msg or "429" in msg or "quota" in msg:
        return status.HTTP_429_TOO_MANY_REQUESTS    # 429
    return status.HTTP_502_BAD_GATEWAY              # 502 (upstream provider/connection error)
```

And update `convertResponse` / `convertAgentResponse` to pass `status_code=200` and return `JSONResponse`:
```python
def convertResponse(
    response: AIMessage,
    query: Any,
    error: str,
    auth: bool,
    login: bool,
    initlized_params: dict,
    status_code: int = status.HTTP_200_OK,
) -> JSONResponse:
    result = ResponseTemplate(
        status_code=status_code,
        content=response.content,
        query=query,
        error=error,
        login=login,
        auth=auth,
        usage_metadata=response.usage_metadata,
        response_metadata=response.response_metadata,
        initlized_parameters=initlized_params,
    )
    return JSONResponse(status_code=status_code, content=result.model_dump())
```
*(Same pattern for `convertAgentResponse` using `AgentTemplate`.)*

---

### File 2: `app/auth.py`

**Folder**: `app/`  
**What happens here**:
`auth(master_key)` validates both the **client's `master_key`** AND the **server's `.env` `RSRoute_MASTER_KEY`**.
Right now, both client errors and server `.env` errors raise `InvalidMasterKey` / `AuthenticationError` (or `AttributeError` if `RSRoute_MASTER_KEY` is missing from `.env`), and all routes catch `Exception` and return `200`.

- Client `master_key` is `None`, empty, doesn't start with `RSRoute_`, or doesn't match -> **`401 Unauthorized`** (`AuthenticationError` / `InvalidMasterKey`).
- Server `.env` `RSRoute_MASTER_KEY` is missing (`None`), doesn't start with `RSRoute_`, or length < 14 -> **`500 Internal Server Error`** (raise `ProviderNotConfigured` or a server config error instead of client `InvalidMasterKey`, so routes can distinguish `401` vs `500`!).

**Current snippet** (`app/auth.py`, lines 43–60):
```python
    if master_key is None:
        raise AuthenticationError("Invalid `master_key`, `None`")
    
    if not(master_key.startswith("RSRoute_")):
        raise InvalidMasterKey("given master_key should start with `RSRoute_`.")
    
    # Will handle not start RSRoute_ & Empty Password both at once.
    if not(os.getenv("RSRoute_MASTER_KEY").startswith("RSRoute_")):
        raise InvalidMasterKey("Master Key is not started with `RSRoute_`, try to edit `.env`")
    
    if len(os.getenv("RSRoute_MASTER_KEY")) < 14:
        raise InvalidMasterKey("Master Key can't be smaller than 6. (14)")
    
    if master_key == os.getenv("RSRoute_MASTER_KEY"):
        return True # Able to Login.
    else:
        raise AuthenticationError("Invalid `master_key`. Input correct `master_key`")
```

**Change it to** (split client `401` vs server `.env` `500`):
```python
    if master_key is None:
        raise AuthenticationError("Invalid `master_key`, `None`")  # -> 401

    if not master_key.startswith("RSRoute_"):
        raise InvalidMasterKey("given master_key should start with `RSRoute_`.")  # -> 401

    server_master_key = os.getenv("RSRoute_MASTER_KEY")
    if not server_master_key or not server_master_key.startswith("RSRoute_"):
        raise ProviderNotConfigured("Master Key is not started with `RSRoute_`, try to edit `.env`")  # -> 500

    if len(server_master_key) < 14:
        raise ProviderNotConfigured("Master Key can't be smaller than 6. (14)")  # -> 500

    if master_key == server_master_key:
        return True
    else:
        raise AuthenticationError("Invalid `master_key`. Input correct `master_key`")  # -> 401
```

And in every route's auth block:
```python
    if AUTH_ENABLE:
        try:
            LOGIN = auth(master_key=master_key)
        except (AuthenticationError, InvalidMasterKey) as E:
            LOGIN = False
            ERROR = str(E)
            response = ResponseTemplate(  # or AgentTemplate in /agent
                status_code=401,
                content="Authentication Failed",
                error=ERROR,
                login=LOGIN,
                query=query,
                auth=AUTH_ENABLE,
            )
            return JSONResponse(status_code=401, content=response.model_dump())
        except Exception as E:
            LOGIN = False
            ERROR = str(E)
            response = ResponseTemplate(  # or AgentTemplate in /agent
                status_code=500,
                content="Server Authentication Configuration Error",
                error=ERROR,
                login=LOGIN,
                query=query,
                auth=AUTH_ENABLE,
            )
            return JSONResponse(status_code=500, content=response.model_dump())
```

---

### File 3: `app/Errors/exceptions.py`

**Folder**: `app/Errors/`  
Recommended HTTP status code mapping for every exception class defined in `app/Errors/exceptions.py`:

| Exception Class | Line | Recommended Status Code | Reason |
| :--- | :--- | :--- | :--- |
| `RSRouteError` | 7 | `500` | Base fallback error |
| `AuthenticationError` | 13 | `401` | Client failed `master_key` authentication |
| `InvalidMasterKey` | 19 | `401` | Client sent malformed `master_key` (not starting with `RSRoute_`) |
| `InvalidAPIkey` | 24 | `503` (or `500`) | Missing server `.env` API key; `502` if rejected by upstream provider |
| `UnsupportedProvider` | 29 | `400` (or `404`) | Unsupported provider requested |
| `ProviderNotConfigured` | 35 | `500` / `503` | Server `.env` missing required configuration (`RSRoute_MASTER_KEY` / API key) |
| `InvalidRequest` | 41 | `400` | Client sent invalid `query=None`, invalid `tools_info`, or missing `api_key=None` |
| `ProviderConnectionError` | 47 | `502` | Cannot connect to upstream provider |
| `GenerationError` | 53 | `502` | Upstream model generation failed |

*(Optional: you can attach a default `status_code` attribute to each exception class in `exceptions.py`.)*

---

### File 4: `app/server/root.py`

**Folder**: `app/server/`  
**Lines 16–62** (`GET /`):
- Always returns service metadata dictionary -> **`200 OK`**. No error branches exist here.

---

### File 5: `app/server/gemini_route.py`

**Folder**: `app/server/`

#### 1) `GET /v1/gemini/parameters` & `/v1/gemini/parameter` (lines 35–41)
- Returns supported parameter dict -> **`200 OK`**.

#### 2) `POST /v1/gemini/chat` (lines 43–108)
- **Lines 66–74** (Auth error):
  - Current: returns `ResponseTemplate(...)` with HTTP **200**.
  - Change to: **`401 Unauthorized`** for `(AuthenticationError, InvalidMasterKey)`, **`500 Internal Server Error`** for server `.env` config error.
- **Lines 80–84** (Missing `GOOGLE_API_KEY` in `.env`):
  - Current:
    ```python
    if os.getenv("GOOGLE_API_KEY"):
        pass # Key Passed
    else:
        response = ResponseTemplate(content="Invalid Request", error="No Google API Key Found, try to edit `.env`", login=LOGIN, query=query, auth=AUTH_ENABLE)
        return response.model_dump()
    ```
  - Change to **`503 Service Unavailable`** (or **`500 Internal Server Error`**):
    ```python
    if not os.getenv("GOOGLE_API_KEY"):
        response = ResponseTemplate(
            status_code=503,
            content="Invalid Request",
            error="No Google API Key Found, try to edit `.env`",
            login=LOGIN,
            query=query,
            auth=AUTH_ENABLE,
        )
        return JSONResponse(status_code=503, content=response.model_dump())
    ```
- **Lines 87–95** (`ChatGemini(...)` initialization):
  - **Bug note**: Currently **not wrapped in `try...except`**! If `ChatGemini(...)` raises an error (e.g. invalid parameters), FastAPI crashes with an unhandled `500` plain text/HTML error instead of `ResponseTemplate`.
  - Change to: Wrap in `try...except` and return **`400 Bad Request`**:
    ```python
    try:
        model: ChatGemini = ChatGemini(...)
    except Exception as E:
        response = ResponseTemplate(
            status_code=400,
            content="Invalid Request",
            error=str(E),
            login=LOGIN,
            query=query,
            auth=AUTH_ENABLE,
        )
        return JSONResponse(status_code=400, content=response.model_dump())
    ```
- **Lines 97–103** (`result = model(query)` runtime error):
  - Current: returns `ResponseTemplate(content="Request Error", ...)` with HTTP **200**.
  - Change to: Use `classify_runtime_error(E)` -> **`400`** (if `InvalidRequest` on `query`), **`429`** (rate limit), **`504`** (timeout), or **`502`** (upstream provider error):
    ```python
    except Exception as E:
        code = classify_runtime_error(E)
        response = ResponseTemplate(
            status_code=code,
            content="Request Error",
            error=str(E),
            login=LOGIN,
            query=query,
            auth=AUTH_ENABLE,
        )
        return JSONResponse(status_code=code, content=response.model_dump())
    ```
- **Lines 104–107** (Success): **`200 OK`** via `convertResponse(..., status_code=200)`.

#### 3) `POST /v1/gemini/agent` (lines 111–177)
*(Note: `gemini_route.py` `/agent` is also missing `if not isinstance(query, list): query = [query]` before auth/errors, unlike `/chat` and the other route files.)*
- **Lines 129–137** (Auth error): **`401 Unauthorized`** (client) / **`500`** (server `.env`) with `AgentTemplate`.
- **Lines 143–147** (Missing `GOOGLE_API_KEY`): **`503 Service Unavailable`** (or **`500`**) with `AgentTemplate`.
- **Lines 150–164** (`GeminiAgent(...)` init error, e.g. missing/invalid `tools_info`):
  - Current: returns `AgentTemplate(content="Invalid Request", ...)` with HTTP **200**.
  - Change to: **`400 Bad Request`** with `AgentTemplate`:
    ```python
    except Exception as E:
        response = AgentTemplate(
            status_code=400,
            content="Invalid Request",
            error=str(E),
            login=LOGIN,
            query=query,
            auth=AUTH_ENABLE,
        )
        return JSONResponse(status_code=400, content=response.model_dump())
    ```
- **Lines 166–172** (`result = model(query)` error): **`400` / `429` / `504` / `502`** via `classify_runtime_error(E)` with `AgentTemplate`.
- **Lines 173–176** (Success): **`200 OK`** via `convertAgentResponse(..., status_code=200)`.

---

### File 6: `app/server/mistral_route.py`

**Folder**: `app/server/`

#### 1) `GET /v1/mistral/parameters` & `/v1/mistral/parameter` (lines 36–40)
- **`200 OK`**.

#### 2) `POST /v1/mistral/chat` (lines 43–101)
- **Lines 60–69** (Auth error): **`401 Unauthorized`** (client) / **`500`** (server `.env`).
- **Lines 75–80** (Missing `MISTRAL_API_KEY` in `.env`): **`503 Service Unavailable`** (or **`500`**).
- **Lines 82–89** (`MistralAI(...)` init):
  - **Bug note**: Currently **not wrapped in `try...except`**! Wrap in `try...except` and return **`400 Bad Request`**.
- **Lines 91–97** (`model_instance(query)` error): **`400` / `429` / `504` / `502`** via `classify_runtime_error(E)`.
- **Lines 98–101** (Success): **`200 OK`**.

#### 3) `POST /v1/mistral/agent` (lines 104–194)
- **Lines 123–137** (Auth error): **`401 Unauthorized`** (client) / **`500`** (server `.env`) with `AgentTemplate`.
- **Lines 141–151** (Missing `MISTRAL_API_KEY` in `.env`): **`503 Service Unavailable`** (or **`500`**) with `AgentTemplate`.
- **Lines 153–172** (`MistralAgent(...)` init error / bad `tools_info`): **`400 Bad Request`** with `AgentTemplate`.
- **Lines 174–184** (`model_instance(query)` error): **`400` / `429` / `504` / `502`** via `classify_runtime_error(E)` with `AgentTemplate`.
- **Lines 185–194** (Success): **`200 OK`**.

---

### File 7: `app/server/groq_route.py`

**Folder**: `app/server/`

#### 1) `GET /v1/groq/parameters` & `/v1/groq/parameter` (lines 34–50)
- **`200 OK`**.

#### 2) `POST /v1/groq/chat` (lines 53–129)
- **Lines 70–84** (Auth error): **`401 Unauthorized`** (client) / **`500`** (server `.env`).
- **Lines 88–98** (Missing `GROQ_API_KEY` in `.env`): **`503 Service Unavailable`** (or **`500`**).
- **Lines 100–107** (`ChatGroq(...)` init):
  - **Bug note**: Currently **not wrapped in `try...except`**! Wrap in `try...except` and return **`400 Bad Request`**.
- **Lines 109–119** (`model_instance(query)` error): **`400` / `429` / `504` / `502`** via `classify_runtime_error(E)`.
- **Lines 120–129** (Success): **`200 OK`**.

#### 3) `POST /v1/groq/agent` (lines 132–220)
- **Lines 150–164** (Auth error): **`401 Unauthorized`** (client) / **`500`** (server `.env`) with `AgentTemplate`.
- **Lines 168–178** (Missing `GROQ_API_KEY` in `.env`): **`503 Service Unavailable`** (or **`500`**) with `AgentTemplate`.
- **Lines 180–198** (`GroqAgent(...)` init error / bad `tools_info`): **`400 Bad Request`** with `AgentTemplate`.
- **Lines 200–210** (`model_instance(query)` error): **`400` / `429` / `504` / `502`** via `classify_runtime_error(E)` with `AgentTemplate`.
- **Lines 211–220** (Success): **`200 OK`**.

---

### File 8: `app/server/openrouter_route.py`

**Folder**: `app/server/`

#### 1) `GET /v1/openrouter/parameters` & `/v1/openrouter/parameter` (lines 34–47)
- **`200 OK`**.

#### 2) `POST /v1/openrouter/chat` (lines 50–144)
- **Lines 71–85** (Auth error): **`401 Unauthorized`** (client) / **`500`** (server `.env`).
- **Lines 89–99** (Missing `OPENROUTER_API_KEY` in `.env`): **`503 Service Unavailable`** (or **`500`**).
- **Lines 101–122** (`ChatOpenRouter(...)` init error): **`400 Bad Request`**.
- **Lines 124–134** (`model_instance(query)` error): **`400` / `429` / `504` / `502`** via `classify_runtime_error(E)`.
- **Lines 135–144** (Success): **`200 OK`**.

#### 3) `POST /v1/openrouter/agent` (lines 147–243)
- **Lines 169–183** (Auth error): **`401 Unauthorized`** (client) / **`500`** (server `.env`) with `AgentTemplate`.
- **Lines 187–197** (Missing `OPENROUTER_API_KEY` in `.env`): **`503 Service Unavailable`** (or **`500`**) with `AgentTemplate`.
- **Lines 199–221** (`OpenRouterAgent(...)` init error / bad `tools_info`): **`400 Bad Request`** with `AgentTemplate`.
- **Lines 223–233** (`model_instance(query)` error): **`400` / `429` / `504` / `502`** via `classify_runtime_error(E)` with `AgentTemplate`.
- **Lines 234–243** (Success): **`200 OK`**.

---

### File 9: `app/server/openai_route.py`

**Folder**: `app/server/`

#### 1) `GET /v1/openai/parameters` & `/v1/openai/parameter` (lines 35–48)
- **`200 OK`**.

#### 2) `POST /v1/openai/chat` (lines 51–157)
- **Lines 71–85** (Auth error): **`401 Unauthorized`** (client) / **`500`** (server `.env`).
- **Lines 89–99** (Missing `OPENAI_API_KEY` in `.env`): **`503 Service Unavailable`** (or **`500`**).
- **Lines 102–113** (Missing `organization_id` from both body and `.env` via `get_org_id()`):
  - Current snippet:
    ```python
    if organization_id is None:
        organization_id = get_org_id()

    if not organization_id:
        response = ResponseTemplate(
            content="Invalid Request",
            error="No OpenAI Organization ID Found, try to edit `.env`",
            login=LOGIN,
            query=query,
            auth=AUTH_ENABLE
        )
        return response.model_dump()
    ```
  - Change to **`400 Bad Request`** (since client can supply `organization_id` in the request body; or **`503`** if you strictly treat Org ID as a server `.env` requirement):
    ```python
    if organization_id is None:
        organization_id = get_org_id()

    if not organization_id:
        response = ResponseTemplate(
            status_code=400,
            content="Invalid Request",
            error="No OpenAI Organization ID Found, try to edit `.env`",
            login=LOGIN,
            query=query,
            auth=AUTH_ENABLE,
        )
        return JSONResponse(status_code=400, content=response.model_dump())
    ```
- **Lines 115–135** (`ChatOpenAI(...)` init error): **`400 Bad Request`**.
- **Lines 137–147** (`model_instance(query)` error): **`400` / `429` / `504` / `502`** via `classify_runtime_error(E)`.
- **Lines 148–157** (Success): **`200 OK`**.

#### 3) `POST /v1/openai/agent` (lines 160–268)
- **Lines 181–195** (Auth error): **`401 Unauthorized`** (client) / **`500`** (server `.env`) with `AgentTemplate`.
- **Lines 199–209** (Missing `OPENAI_API_KEY` in `.env`): **`503 Service Unavailable`** (or **`500`**) with `AgentTemplate`.
- **Lines 212–223** (Missing `organization_id` from body & `.env`): **`400 Bad Request`** (or **`503`**) with `AgentTemplate`.
- **Lines 225–246** (`OpenAIAgent(...)` init error / bad `tools_info`): **`400 Bad Request`** with `AgentTemplate`.
- **Lines 248–258** (`model_instance(query)` error): **`400` / `429` / `504` / `502`** via `classify_runtime_error(E)` with `AgentTemplate`.
- **Lines 259–268** (Success): **`200 OK`**.

---

## 4. Provider Layer Reference (`app/providers/base.py` & Clients)

The provider classes (`ChatGemini`, `GeminiAgent`, `ChatMistralAI`, `MistralAgent`, `ChatGroq`, `GroqAgent`, `ChatOpenRouter`, `OpenRouterAgent`, `ChatOpenAI`, `OpenAIAgent`) are Python classes, so they **do not** return HTTP status codes directly — they raise Python exceptions that the route files above must catch:

- `_validate_api_key(api_key)` (`app/providers/base.py`, line 36): raises `InvalidRequest("API key is not given.")` -> Route maps to **`400`** (or **`503`** if server `.env` key was missing).
- `_validate_query(query)` (`app/providers/base.py`, line 45): raises `InvalidRequest("`query` is given `None`")` -> Route maps to **`400`**.
- `generate(query)` (`app/providers/base.py`, line 67): raises `InvalidRequest("Model is not initialized.")` -> Route maps to **`500`** (internal bug) or **`400`**.
- `_validate_tools_info(tools_info)` (`app/providers/base.py`, lines 126–140): raises `InvalidRequest(...)` for `None`, non-list, empty list `[]`, or missing `name`/`description` -> Route maps to **`400`**.
- `model.invoke(input=query)` (`app/providers/base.py`, line 69): raises LangChain / SDK exceptions (network, auth with upstream provider, rate limit, timeout, bad model) -> Route maps via `classify_runtime_error()` to **`429` / `504` / `502` / `400`**.

---

## 5. Tests That Currently Assert `status_code == 200` on Errors

When you apply these status code changes, remember to update the existing test assertions that currently expect `200` for error responses:

1. **`tests/base_estimator_test.py`**:
   - Line 148 (`res_chat_bad_auth.status_code == 200`): change to **`401`**.
   - Line 153 (`res_chat_valid_auth.status_code == 200` without `GROQ_API_KEY`): change to **`503`** (or **`500`** / **`502`** depending on env).
   - Line 185 (`res_chat_bad_auth.status_code == 200` on OpenRouter): change to **`401`**.
   - Line 190 (`res_chat_valid_auth.status_code == 200` on OpenRouter): change to **`503`** (or **`500`** / **`502`**).
   - Line 223 (`res_chat_bad_auth.status_code == 200` on OpenAI): change to **`401`**.
   - Line 234 (`res_chat_no_key.status_code == 200` on OpenAI): change to **`503`** (or **`500`**).
   - Line 241 (`res_chat_no_org.status_code == 200` on OpenAI): change to **`400`** (or **`503`**).
   - Line 251 (`res_agent_bad_auth.status_code == 200` on OpenAI): change to **`401`**.
   - Line 261 (`res_agent_no_org.status_code == 200` on OpenAI): change to **`400`** (or **`503`**).
   - Line 299 (`res_bad.status_code == 200` in `test_agent_endpoints`): change to **`401`**.
   - Line 310 (`res_valid.status_code == 200` in `test_agent_endpoints`): change to expect **`503`** / **`502`** / **`400`** when API keys are missing in `.env`.
2. **`test_server.py`**:
   - Lines 130–134 (`check_status`): currently only returns `True` when `status_code == 200`. The `*_without_key` checks (`check_gemini_without_key`, `check_mistral_without_key`, `check_groq_without_key`, `check_openrouter_without_key`, `check_openai_without_key`, and their `*_agent_without_key` counterparts) will start returning **`401`** instead of `200`, so update them to expect `401`!
