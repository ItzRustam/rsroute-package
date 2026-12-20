import unittest
from unittest.mock import patch, MagicMock
import requests
from langchain_core.tools import tool

from rsroute import init_chat_model, init_agent_model
from rsroute.chat_models import (
    ChatGemini,
    ChatMistral,
    ChatGroq,
    ChatOpenRouter,
    ChatGPT,
)
from rsroute.agents import (
    GeminiAgent,
    MistralAgent,
    GroqAgent,
    OpenRouterAgent,
    GPTAgent,
)
from rsroute.error import (
    RSRouteError,
    AuthenticationError,
    InvalidAPIkey,
    InvalidRequest,
    SchemaError,
    TimeOutError,
    RateLimitError,
    UnknownError,
)
from rsroute.error_classifier import verify_status


@tool
def dummy_tool(text: str) -> str:
    """Echoes text back."""
    return f"tool:{text}"


class TestErrorClasses(unittest.TestCase):
    def test_exception_hierarchy_and_status_codes(self):
        expected = [
            (RSRouteError, 500),
            (AuthenticationError, 401),
            (InvalidAPIkey, 503),
            (InvalidRequest, 400),
            (SchemaError, 422),
            (TimeOutError, 504),
            (RateLimitError, 429),
            (UnknownError, 500),
        ]
        for exc_cls, expected_code in expected:
            self.assertTrue(issubclass(exc_cls, RSRouteError))
            self.assertTrue(issubclass(exc_cls, Exception))
            self.assertEqual(exc_cls.status_code, expected_code)


class TestVerifyStatus(unittest.TestCase):
    def test_status_200_returns_none(self):
        self.assertIsNone(verify_status(200, "No Error Found"))

    def test_mapped_status_codes_raise_expected_exceptions(self):
        cases = [
            (400, "Invalid query", InvalidRequest),
            (401, "Invalid master_key", AuthenticationError),
            (429, "Quota exceeded", RateLimitError),
            (500, "Internal failure", RSRouteError),
            (503, "No provider API key found", InvalidAPIkey),
            (504, "Upstream timed out", TimeOutError),
        ]
        for code, msg, exc_cls in cases:
            with self.subTest(status_code=code):
                with self.assertRaises(exc_cls) as ctx:
                    verify_status(status_code=code, error_message=msg)
                self.assertIn(str(code), str(ctx.exception))
                self.assertIn(msg, str(ctx.exception))

    def test_unmapped_status_codes_raise_unknown_error(self):
        for code in (404, 418, 422, 502):
            with self.subTest(status_code=code):
                with self.assertRaises(UnknownError) as ctx:
                    verify_status(status_code=code, error_message="Unexpected status")
                self.assertIn(str(code), str(ctx.exception))
                self.assertIn("Unexpected status", str(ctx.exception))


class TestBaseEstimatorStatusHandling(unittest.TestCase):
    @patch("requests.post")
    def test_missing_status_code_raises_schema_error(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "detail": [{"loc": ["body", "temperature"], "msg": "Input should be a valid number"}]
        }
        mock_post.return_value = mock_response

        client = ChatGroq(master_key="RSRoute_test_key")
        with self.assertRaises(SchemaError) as ctx:
            client.invoke("Hi")
        self.assertIn("server returned:", str(ctx.exception))

    @patch("requests.post")
    def test_status_code_errors_across_invoke_call_and_generate(self, mock_post):
        cases = [
            (400, "Bad request", InvalidRequest),
            (401, "Authentication failed", AuthenticationError),
            (429, "Rate limit reached", RateLimitError),
            (500, "Server error", RSRouteError),
            (503, "Missing API key", InvalidAPIkey),
            (504, "Gateway timeout", TimeOutError),
            (502, "Bad gateway", UnknownError),
        ]
        client = ChatGemini(master_key="RSRoute_test_key")

        for code, err_msg, exc_cls in cases:
            with self.subTest(status_code=code):
                mock_resp = MagicMock()
                mock_resp.json.return_value = {
                    "status_code": code,
                    "content": "Error",
                    "error": err_msg,
                }
                mock_post.return_value = mock_resp

                with self.assertRaises(exc_cls) as ctx:
                    client.invoke("test")
                self.assertIn(err_msg, str(ctx.exception))

                with self.assertRaises(exc_cls):
                    client("test")

                with self.assertRaises(exc_cls):
                    client.generate("test")

    @patch("requests.post")
    def test_success_200_returns_full_payload_for_all_chat_clients(self, mock_post):
        clients = [
            ChatGemini(master_key="RSRoute_test_key"),
            ChatMistral(master_key="RSRoute_test_key"),
            ChatGroq(master_key="RSRoute_test_key"),
            ChatOpenRouter(master_key="RSRoute_test_key"),
            ChatGPT(master_key="RSRoute_test_key", organization_id="org-123"),
        ]
        for client in clients:
            with self.subTest(client=type(client).__name__):
                mock_resp = MagicMock()
                mock_resp.json.return_value = {
                    "status_code": 200,
                    "content": "ok",
                    "error": "No Error Found",
                    "login": True,
                    "auth": True,
                }
                mock_post.return_value = mock_resp

                res = client.invoke("hello")
                self.assertEqual(res["status_code"], 200)
                self.assertEqual(res["content"], "ok")

    @patch("requests.post", side_effect=requests.exceptions.Timeout("Read timed out"))
    def test_request_exception_raises_runtime_error(self, mock_post):
        client = ChatMistral(master_key="RSRoute_test_key")
        with self.assertRaises(RuntimeError) as ctx:
            client.invoke("hello")
        self.assertIn("RSRoute request failed (Timeout)", str(ctx.exception))
        self.assertIsInstance(ctx.exception.__cause__, requests.exceptions.Timeout)


class TestAgentStatusHandling(unittest.TestCase):
    @patch("requests.post")
    def test_agent_initial_missing_status_code_raises_schema_error(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"content": "Invalid", "tool_calls": []}
        mock_post.return_value = mock_resp

        agent = MistralAgent(tools=[dummy_tool], master_key="RSRoute_test_key")
        with self.assertRaises(SchemaError):
            agent.invoke("hello")

    @patch("requests.post")
    def test_agent_initial_error_stops_before_tool_execution(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "status_code": 401,
            "content": "Authentication Failed",
            "tool_calls": [
                {"name": "dummy_tool", "args": {"text": "should_not_run"}, "id": "c1"}
            ],
            "error": "Invalid master_key",
        }
        mock_post.return_value = mock_resp

        agent = GroqAgent(tools=[dummy_tool], master_key="RSRoute_bad")
        with self.assertRaises(AuthenticationError) as ctx:
            agent.invoke("run")
        self.assertIn("Invalid master_key", str(ctx.exception))
        self.assertEqual(mock_post.call_count, 1)

    @patch("requests.post")
    def test_agent_error_during_tool_loop_propagates(self, mock_post):
        first_resp = MagicMock()
        first_resp.json.return_value = {
            "status_code": 200,
            "content": "",
            "tool_calls": [
                {"name": "dummy_tool", "args": {"text": "step1"}, "id": "call_1"}
            ],
            "error": "No Error Found",
        }
        second_resp = MagicMock()
        second_resp.json.return_value = {
            "status_code": 429,
            "content": "Request Error",
            "tool_calls": [],
            "error": "Provider rate limit exceeded",
        }
        mock_post.side_effect = [first_resp, second_resp]

        agent = GeminiAgent(tools=[dummy_tool], master_key="RSRoute_test_key")
        with self.assertRaises(RateLimitError) as ctx:
            agent.invoke("run loop")
        self.assertIn("Provider rate limit exceeded", str(ctx.exception))
        self.assertEqual(mock_post.call_count, 2)

    @patch("requests.post")
    def test_agent_ainvoke_checks_status_code(self, mock_post):
        bad_schema = MagicMock()
        bad_schema.json.return_value = {"content": "missing status"}
        mock_post.return_value = bad_schema

        agent = OpenRouterAgent(tools=[dummy_tool], master_key="RSRoute_test_key")
        with self.assertRaises(SchemaError):
            agent.ainvoke("hi")

        timeout_resp = MagicMock()
        timeout_resp.json.return_value = {
            "status_code": 504,
            "content": "Request Error",
            "error": "Upstream provider timed out",
        }
        mock_post.return_value = timeout_resp

        with self.assertRaises(TimeOutError):
            agent.ainvoke("hi")

    @patch("rsroute.agents.openai_agent.get_org_id", return_value="org-env")
    @patch("requests.post")
    def test_wrapper_models_propagate_status_errors(self, mock_post, mock_org):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "status_code": 503,
            "content": "Invalid Request",
            "error": "No API Key Found",
        }
        mock_post.return_value = mock_resp

        chat = init_chat_model(provider="openai", master_key="RSRoute_test_key")
        with self.assertRaises(InvalidAPIkey):
            chat.invoke("hi")

        agent = init_agent_model(
            provider="openai", master_key="RSRoute_test_key", tools=[dummy_tool]
        )
        self.assertIsInstance(agent, GPTAgent)
        with self.assertRaises(InvalidAPIkey):
            agent.invoke("hi")


if __name__ == "__main__":
    unittest.main()
