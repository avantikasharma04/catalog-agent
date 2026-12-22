import os
import threading
import time
from dataclasses import dataclass

from anthropic import Anthropic

MODEL = "claude-haiku-5-5"
SHORT_PROMPT_LIMIT = 100_000
SHORT_PRICES = (0.10, 0.50)
LONG_PRICES = (0.50, 2.50)


class ModelError(Exception):
    pass


@dataclass
class Usage:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


def cost(input_tokens, output_tokens):
    price_in, price_out = SHORT_PRICES if input_tokens <= SHORT_PROMPT_LIMIT else LONG_PRICES
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


class Model:
    def __init__(self, client=None):
        if client is None:
            key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
            if not key:
                raise ModelError("Missing in .env: ANTHROPIC_API_KEY")
            client = Anthropic(api_key=key, max_retries=5)
        self.client = client
        self.total = Usage()
        self.lock = threading.Lock()

    def ask(self, system, prompt, output, max_tokens=4000):
        started = time.time()
        response = self.client.messages.parse(
            model=MODEL,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_format=output,
        )
        tokens_in, tokens_out = response.usage.input_tokens, response.usage.output_tokens
        spent = cost(tokens_in, tokens_out)
        with self.lock:
            self.total.calls += 1
            self.total.input_tokens += tokens_in
            self.total.output_tokens += tokens_out
            self.total.cost_usd += spent
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            raise ModelError(f"No usable answer (stop reason: {response.stop_reason})")
        return response.parsed_output, {"seconds": time.time() - started, "cost_usd": spent}
