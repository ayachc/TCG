import os
from time import sleep
import requests
import json

try:
    import openai
    from openai import OpenAI
except ImportError as e:
    pass

from lcb_runner.runner.base_runner import BaseRunner


class LocalAPIRunner(BaseRunner):
    client = OpenAI(
        api_key=os.environ['API_KEY'],
        base_url=os.environ['BASE_URL'],
    )

    def __init__(self, args, model):
        super().__init__(args, model)
        self.client.base_url = model.link
        self.client_kwargs: dict[str | str] = {
            "model": "google/gemini-2.0-flash-001",
            "temperature": 0,
            "max_tokens": 2048,
            "top_p": 0.95,
        }

    def _run_single(self, prompt: list[dict[str, str]]) -> list[str]:
        if not isinstance(prompt, list):
            prompt = [
                {'role': 'user', 'content': prompt},
            ]

        def __run_single(counter):
            try:
                print(prompt)
                client2 = OpenAI(
                    base_url=os.environ['BASE_URL'],
                    api_key=os.environ['API_KEY'],
                )

                completion = client2.chat.completions.create(
                    model="google/gemini-2.0-flash-001",
                    messages=prompt,
                    temperature=0,
                    max_tokens=2048,
                    top_p=0.95,
                )
                content = completion.choices[0].message.content
                print(content)
                return content
            except (
                openai.APIError,
                openai.RateLimitError,
                openai.InternalServerError,
                openai.OpenAIError,
                openai.APIStatusError,
                openai.APITimeoutError,
                openai.InternalServerError,
                openai.APIConnectionError,
            ) as e:
                print("Exception: ", repr(e))
                print("Sleeping for 30 seconds...")
                print("Consider reducing the number of parallel processes.")
                sleep(30)
                return LocalAPIRunner._run_single(prompt)
            except Exception as e:
                print(f"Failed to run the model for {prompt}!")
                print("Exception: ", repr(e))
                raise e

        outputs = []
        try:
            for _ in range(self.args.n):
                outputs.append(__run_single(10))
        except Exception as e:
            raise e
        return outputs
