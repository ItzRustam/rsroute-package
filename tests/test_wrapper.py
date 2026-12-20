import unittest
from unittest.mock import patch, MagicMock
from langchain_core.tools import tool

from rsroute.wrapper import init_chat_model, init_agent_model, PROVIDERS, PROVIDERS_AGENT
from rsroute.error import AuthenticationError, SchemaError
from rsroute.chat_models import (
    ChatGemini,
    ChatGPT,
    ChatMistral,
    ChatOpenRouter,
    ChatGroq,
)
from rsroute.agents import (
    GeminiAgent,
    GroqAgent,
    ChatGPTAgent,
    ChatOpenRouterAgent,
    MistralAgent,
)


@tool
def sample_tool(query: str) -> str:
    """Sample tool for agent tests."""
    return query


class TestInitChatModel(unittest.TestCase):
    def test_chat_providers_common_params(self):
        client = init_chat_model(
            provider="gemini",
            model="gemini-3.5-flash-lite",
            timeout=45,
            master_key="RSRoute_test_key",
            max_tokens=1024,
            system_prompt="You are helpful.",
            end_point="http://custom-endpoint/v1",
            rsroute_url="http://custom-server:9000",
        )
        self.assertIsInstance(client, ChatGemini)
        self.assertEqual(client.rsroute_url, "http://custom-server:9000/v1/gemini/chat")
        self.assertEqual(client.timeout, 45)
        self.assertEqual(client.request_data["model"], "gemini-3.5-flash-lite")
        self.assertEqual(client.request_data["master_key"], "RSRoute_test_key")
        self.assertEqual(client.request_data["max_tokens"], 1024)
        self.assertEqual(client.request_data["end_point"], "http://custom-endpoint/v1")
        self.assertEqual(
            client.system_prompt, {"role": "system", "content": "You are helpful."}
        )

    def test_max_token_alias(self):
        client = init_chat_model(
            provider="groq",
            master_key="RSRoute_test_key",
            max_token=512,
        )
        self.assertIsInstance(client, ChatGroq)
        self.assertEqual(client.request_data["max_tokens"], 512)
        self.assertNotIn("max_token", client.request_data)

    def test_provider_specific_parameters_filtered(self):
        gemini_client = init_chat_model(
            provider="gemini",
            master_key="RSRoute_test_key",
            thinking_level="high",
            thinking_budget=2048,
            temperature=0.4,
            use_response_api=True,
            app_title="IgnoredApp",
        )
        self.assertIsInstance(gemini_client, ChatGemini)
        self.assertEqual(gemini_client.request_data["thinking_level"], "high")
        self.assertEqual(gemini_client.request_data["thinking_budget"], 2048)
        self.assertEqual(gemini_client.request_data["temperature"], 0.4)
        self.assertNotIn("use_response_api", gemini_client.request_data)
        self.assertNotIn("app_title", gemini_client.request_data)

        groq_client = init_chat_model(
            provider="groq",
            master_key="RSRoute_test_key",
            thinking_level="high",
            thinking_budget=2048,
            temperature=0.6,
        )
        self.assertIsInstance(groq_client, ChatGroq)
        self.assertEqual(groq_client.request_data["temperature"], 0.6)
        self.assertNotIn("thinking_level", groq_client.request_data)
        self.assertNotIn("thinking_budget", groq_client.request_data)

    @patch("rsroute.chat_models.openai_client.get_org_id", return_value=None)
    def test_openai_specific_parameters(self, mock_org):
        openai_client = init_chat_model(
            provider="openai",
            master_key="RSRoute_test_key",
            use_response_api=True,
            organization_id="org-123",
            max_retries=3,
            thinking_level="high",
        )
        self.assertIsInstance(openai_client, ChatGPT)
        self.assertEqual(openai_client.timeout, 60)
        self.assertTrue(openai_client.request_data["use_response_api"])
        self.assertEqual(openai_client.request_data["organization_id"], "org-123")
        self.assertEqual(openai_client.request_data["max_retries"], 3)
        self.assertNotIn("thinking_level", openai_client.request_data)

    def test_openrouter_specific_parameters(self):
        client = init_chat_model(
            provider="openrouter",
            master_key="RSRoute_test_key",
            app_title="MyApp",
            app_url="https://example.com",
            app_categories=["chat"],
            providers={"order": ["OpenAI"]},
            thinking_level="low",
        )
        self.assertIsInstance(client, ChatOpenRouter)
        self.assertEqual(client.request_data["app_title"], "MyApp")
        self.assertEqual(client.request_data["app_url"], "https://example.com")
        self.assertEqual(client.request_data["app_categories"], ["chat"])
        self.assertEqual(client.request_data["providers"], {"order": ["OpenAI"]})
        self.assertNotIn("thinking_level", client.request_data)

    def test_chat_rejects_agent_provider_key(self):
        with self.assertRaises(ValueError):
            init_chat_model(
                provider="gemini_agent",
                master_key="RSRoute_test_key",
            )

    def test_invalid_provider_raises(self):
        with self.assertRaises(ValueError):
            init_chat_model(provider="unknown", master_key="RSRoute_test_key")

        with self.assertRaises(ValueError):
            init_chat_model(provider="", master_key="RSRoute_test_key")

    @patch("requests.post")
    def test_invoke_via_wrapper(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "status_code": 200,
            "content": "hello",
            "error": "No Error Found",
        }
        mock_post.return_value = mock_response

        client = init_chat_model(provider="mistral", master_key="RSRoute_test_key")
        self.assertIsInstance(client, ChatMistral)
        res = client.invoke("hi")
        self.assertEqual(res["status_code"], 200)
        self.assertEqual(res["content"], "hello")
        mock_post.assert_called_once()

    @patch("requests.post")
    def test_invoke_via_wrapper_raises_on_error_status_and_missing_schema(self, mock_post):
        auth_resp = MagicMock()
        auth_resp.json.return_value = {
            "status_code": 401,
            "content": "Authentication Failed",
            "error": "Invalid master_key",
        }
        mock_post.return_value = auth_resp

        client = init_chat_model(provider="mistral", master_key="RSRoute_bad")
        with self.assertRaises(AuthenticationError):
            client.invoke("hi")

        missing_status_resp = MagicMock()
        missing_status_resp.json.return_value = {"content": "hello"}
        mock_post.return_value = missing_status_resp

        with self.assertRaises(SchemaError):
            client.invoke("hi")


class TestInitAgentModel(unittest.TestCase):
    @patch("rsroute.agents.openai_agent.get_org_id", return_value=None)
    def test_all_agent_providers_instantiation(self, mock_org):
        expected = {
            "gemini": GeminiAgent,
            "groq": GroqAgent,
            "openai": ChatGPTAgent,
            "openrouter": ChatOpenRouterAgent,
            "mistral": MistralAgent,
        }
        for provider, expected_cls in expected.items():
            agent = init_agent_model(
                provider=provider,
                master_key="RSRoute_test_key",
                tools=[sample_tool],
            )
            self.assertIsInstance(agent, expected_cls)

    def test_common_params(self):
        agent = init_agent_model(
            provider="gemini",
            model="gemini-3.5-flash-lite",
            timeout=90,
            master_key="RSRoute_test_key",
            max_tokens=2048,
            system_prompt="You are an agent.",
            temperature=0.3,
            end_point="http://custom-endpoint/v1",
            rsroute_url="http://custom-server:9000",
            tools=[sample_tool],
        )
        self.assertIsInstance(agent, GeminiAgent)
        self.assertEqual(agent.rsroute_url, "http://custom-server:9000/v1/gemini/agent")
        self.assertEqual(agent.timeout, 90)
        self.assertEqual(agent.tools, [sample_tool])
        self.assertEqual(agent.request_data["model"], "gemini-3.5-flash-lite")
        self.assertEqual(agent.request_data["master_key"], "RSRoute_test_key")
        self.assertEqual(agent.request_data["max_tokens"], 2048)
        self.assertEqual(agent.request_data["temperature"], 0.3)
        self.assertEqual(agent.request_data["end_point"], "http://custom-endpoint/v1")
        self.assertEqual(
            agent.system_prompt, {"role": "system", "content": "You are an agent."}
        )

    def test_max_token_alias(self):
        agent = init_agent_model(
            provider="groq",
            master_key="RSRoute_test_key",
            tools=[sample_tool],
            max_token=512,
        )
        self.assertIsInstance(agent, GroqAgent)
        self.assertEqual(agent.request_data["max_tokens"], 512)
        self.assertNotIn("max_token", agent.request_data)

    def test_provider_specific_parameters_filtered(self):
        gemini_agent = init_agent_model(
            provider="gemini",
            master_key="RSRoute_test_key",
            tools=[sample_tool],
            max_tool_calls=5,
            thinking_level="medium",
            thinking_budget=1024,
            use_response_api=True,
            app_title="IgnoredApp",
        )
        self.assertIsInstance(gemini_agent, GeminiAgent)
        self.assertEqual(gemini_agent.timeout, 120)
        self.assertEqual(gemini_agent.max_tool_calls, 5)
        self.assertEqual(gemini_agent.request_data["thinking_level"], "medium")
        self.assertEqual(gemini_agent.request_data["thinking_budget"], 1024)
        self.assertNotIn("use_response_api", gemini_agent.request_data)
        self.assertNotIn("app_title", gemini_agent.request_data)

        groq_agent = init_agent_model(
            provider="groq",
            master_key="RSRoute_test_key",
            tools=[sample_tool],
            thinking_level="high",
            thinking_budget=2048,
            temperature=0.5,
        )
        self.assertIsInstance(groq_agent, GroqAgent)
        self.assertEqual(groq_agent.request_data["temperature"], 0.5)
        self.assertNotIn("thinking_level", groq_agent.request_data)
        self.assertNotIn("thinking_budget", groq_agent.request_data)

    @patch("rsroute.agents.openai_agent.get_org_id", return_value=None)
    def test_openai_agent_specific_parameters(self, mock_org):
        agent = init_agent_model(
            provider="openai",
            master_key="RSRoute_test_key",
            tools=[sample_tool],
            use_response_api=True,
            organization_id="org-123",
            max_retries=3,
            thinking_level="high",
        )
        self.assertIsInstance(agent, ChatGPTAgent)
        self.assertEqual(agent.timeout, 120)
        self.assertTrue(agent.request_data["use_response_api"])
        self.assertEqual(agent.request_data["organization_id"], "org-123")
        self.assertEqual(agent.request_data["max_retries"], 3)
        self.assertNotIn("thinking_level", agent.request_data)

    def test_openrouter_agent_specific_parameters(self):
        agent = init_agent_model(
            provider="openrouter",
            master_key="RSRoute_test_key",
            tools=[sample_tool],
            app_title="MyAgentApp",
            app_url="https://example.com",
            app_categories=["agent"],
            providers={"order": ["OpenAI"]},
            thinking_level="low",
        )
        self.assertIsInstance(agent, ChatOpenRouterAgent)
        self.assertEqual(agent.request_data["app_title"], "MyAgentApp")
        self.assertEqual(agent.request_data["app_url"], "https://example.com")
        self.assertEqual(agent.request_data["app_categories"], ["agent"])
        self.assertEqual(agent.request_data["providers"], {"order": ["OpenAI"]})
        self.assertNotIn("thinking_level", agent.request_data)

    def test_empty_tools_raises(self):
        with self.assertRaises(ValueError):
            init_agent_model(provider="gemini", master_key="RSRoute_test_key")

        with self.assertRaises(ValueError):
            init_agent_model(provider="mistral", master_key="RSRoute_test_key", tools=[])

    def test_invalid_provider_raises(self):
        with self.assertRaises(ValueError):
            init_agent_model(
                provider="unknown", master_key="RSRoute_test_key", tools=[sample_tool]
            )

        with self.assertRaises(ValueError):
            init_agent_model(
                provider="", master_key="RSRoute_test_key", tools=[sample_tool]
            )

        with self.assertRaises(ValueError):
            init_agent_model(
                provider="gemini_agent",
                master_key="RSRoute_test_key",
                tools=[sample_tool],
            )

    @patch("requests.post")
    def test_invoke_via_agent_wrapper_with_tool_call(self, mock_post):
        first_resp = MagicMock()
        first_resp.json.return_value = {
            "status_code": 200,
            "content": "",
            "tool_calls": [
                {"name": "sample_tool", "args": {"query": "ping"}, "id": "call_1"}
            ],
            "error": "No Error Found",
        }
        second_resp = MagicMock()
        second_resp.json.return_value = {
            "status_code": 200,
            "content": "pong",
            "tool_calls": [],
            "error": "No Error Found",
        }
        mock_post.side_effect = [first_resp, second_resp]

        agent = init_agent_model(
            provider="mistral",
            master_key="RSRoute_test_key",
            tools=[sample_tool],
        )
        self.assertIsInstance(agent, MistralAgent)
        res = agent.invoke("say ping")
        self.assertEqual(res["status_code"], 200)
        self.assertEqual(res["content"], "pong")
        self.assertEqual(res["tools_used"], ["sample_tool"])
        self.assertEqual(mock_post.call_count, 2)

    @patch("requests.post")
    def test_invoke_via_agent_wrapper_raises_on_error_status(self, mock_post):
        err_resp = MagicMock()
        err_resp.json.return_value = {
            "status_code": 401,
            "content": "Authentication Failed",
            "tool_calls": [],
            "error": "Invalid master_key",
        }
        mock_post.return_value = err_resp

        agent = init_agent_model(
            provider="mistral",
            master_key="RSRoute_bad",
            tools=[sample_tool],
        )
        with self.assertRaises(AuthenticationError):
            agent.invoke("say ping")


if __name__ == "__main__":
    unittest.main()
