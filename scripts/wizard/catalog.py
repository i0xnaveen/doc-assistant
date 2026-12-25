"""What the wizard offers. These are suggestions only: every model name can be typed freely."""

# Chat model providers. `online` ones need an API key; Ollama runs on your machine.
LLM_PROVIDERS = [
    {"id": "groq", "name": "Groq", "online": True, "default": "openai/gpt-oss-120b",
     "examples": ["openai/gpt-oss-120b", "llama-3.3-70b-versatile"], "key_hint": "console.groq.com/keys"},
    {"id": "openai", "name": "OpenAI", "online": True, "default": "gpt-4o-mini",
     "examples": ["gpt-4o-mini", "gpt-4.1"], "key_hint": "platform.openai.com/api-keys", "custom_url": True},
    {"id": "anthropic", "name": "Anthropic Claude", "online": True, "default": "claude-sonnet-5-5",
     "examples": ["claude-sonnet-5-5", "claude-haiku-5-5"], "key_hint": "console.anthropic.com/settings/keys"},
    {"id": "ollama", "name": "Ollama", "online": False, "default": "qwen3",
     "examples": ["qwen3"], "note": "the model must support tool calling"},
    {"id": "other", "name": "Another LangChain provider", "online": True, "default": "",
     "examples": []},
]
