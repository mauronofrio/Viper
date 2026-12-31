"""The SDKs of openai and anthropic against a small server of this same program: answers, streams, tools, models of pydantic, errors, asyncio."""
import asyncio
import http.server
import json
import threading

import anthropic
import openai
import pydantic


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    tries = 0

    def log_message(self, *args):
        pass

    def answer(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("x-request-id", "req-1")
        self.send_header("request-id", "req-2")
        self.end_headers()
        self.wfile.write(data)

    def events(self, items, names):
        text = "".join((f"event: {i['type']}\n" if names else "") + f"data: {json.dumps(i)}\n\n" for i in items)
        self.answer(200, (text + ("" if names else "data: [DONE]\n\n")).encode(), "text/event-stream")

    def do_GET(self):
        self.answer(200, {"object": "list", "data": [{"id": "small", "object": "model", "created": 1, "owned_by": "me"}, {"id": "big", "object": "model", "created": 2, "owned_by": "me"}]})

    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        said = q["messages"][-1]["content"]
        if said == "limit":
            return self.answer(429, {"error": {"message": "slow down", "type": "rate", "code": "limit"}})
        if said == "retry":
            Handler.tries += 1
            if Handler.tries % 2:
                return self.answer(500, {"error": {"message": "again"}})
        if said == "wrong":
            return self.answer(400, {"type": "error", "error": {"type": "invalid_request_error", "message": "bad é"}})
        if self.path.endswith("/chat/completions"):
            self.openai(q, said)
        else:
            self.anthropic(q, said)

    def openai(self, q, said):
        base = {"id": "c1", "created": 5, "model": q["model"], "system_fingerprint": None}
        if q.get("stream"):
            parts = [{"role": "assistant", "content": ""}] + [{"content": w} for w in ("Ciao ", "è ", "😀")]
            chunks = [{**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": d, "finish_reason": None}]} for d in parts]
            return self.events(chunks + [{**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}], False)
        message = {"role": "assistant", "content": "echo: " + str(said), "refusal": None}
        if "tools" in q:
            message = {"role": "assistant", "content": None, "tool_calls": [{"id": "t1", "type": "function", "function": {"name": "weather", "arguments": '{"city": "Roma"}'}}]}
        if "response_format" in q:
            message["content"] = '{"name": "Ada", "age": 36, "tags": ["x", "y"]}'
        self.answer(200, {**base, "object": "chat.completion", "choices": [{"index": 0, "message": message, "finish_reason": "stop", "logprobs": None}],
                          "usage": {"prompt_tokens": 3, "completion_tokens": 4, "total_tokens": 7}})

    def anthropic(self, q, said):
        base = {"id": "m1", "type": "message", "role": "assistant", "model": q["model"], "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 3, "output_tokens": 1}}
        if q.get("stream"):
            return self.events([{"type": "message_start", "message": {**base, "content": []}},
                                {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}}, {"type": "ping"},
                                {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "Hello "}},
                                {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "wörld"}},
                                {"type": "content_block_stop", "index": 0},
                                {"type": "content_block_start", "index": 1, "content_block": {"type": "tool_use", "id": "u1", "name": "weather", "input": {}}},
                                {"type": "content_block_delta", "index": 1, "delta": {"type": "input_json_delta", "partial_json": '{"city": "Ro'}},
                                {"type": "content_block_delta", "index": 1, "delta": {"type": "input_json_delta", "partial_json": 'ma", "days": 2}'}},
                                {"type": "content_block_stop", "index": 1},
                                {"type": "message_delta", "delta": {"stop_reason": "tool_use", "stop_sequence": None}, "usage": {"output_tokens": 9}}, {"type": "message_stop"}], True)
        self.answer(200, {**base, "stop_reason": "end_turn", "content": [{"type": "text", "text": "echo: " + str(said)}]})


class Person(pydantic.BaseModel):
    name: str
    age: int
    tags: list[str] = []


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
server.daemon_threads = True
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}"
TOOL = {"type": "function", "function": {"name": "weather", "parameters": {"type": "object", "properties": {"city": {"type": "string"}}}}}


def ask(text):
    return [{"role": "user", "content": text}]


def failing(kinds, f, *args, **kwargs):
    try:
        f(*args, **kwargs)
    except kinds as e:
        print(type(e).__name__, e, e.status_code, e.request_id, e.body)


def openai_part():
    client = openai.OpenAI(api_key="k", base_url=url + "/v1", max_retries=0)
    print([m.id for m in client.models.list()], client.models.list().data[0])
    r = client.chat.completions.create(model="m", messages=ask("ciao"), temperature=0.5)
    print(r)
    print(r.model_dump_json(exclude_none=True), r.usage.total_tokens, r._request_id)
    print("".join(c.choices[0].delta.content or "" for c in client.chat.completions.create(model="m", messages=ask("x"), stream=True)))
    r = client.chat.completions.create(model="m", messages=ask("x"), tools=[TOOL])
    print(r.choices[0].message.tool_calls[0].function)
    r = client.chat.completions.parse(model="m", messages=ask("x"), response_format=Person)
    print(repr(r.choices[0].message.parsed))
    with client.chat.completions.stream(model="m", messages=ask("x")) as s:
        print([e.type for e in s], s.get_final_completion().choices[0].message.content)
    failing(openai.RateLimitError, client.chat.completions.create, model="m", messages=ask("limit"))
    failing(openai.BadRequestError, client.chat.completions.create, model="m", messages=ask("wrong"))
    print(client.with_options(max_retries=2).chat.completions.create(model="m", messages=ask("retry")).choices[0].message.content)
    raw = client.chat.completions.with_raw_response.create(model="m", messages=ask("raw"))
    print(raw.headers["x-request-id"], raw.status_code, raw.parse().choices[0].message.content)
    client.close()


def anthropic_part():
    client = anthropic.Anthropic(api_key="k", base_url=url, max_retries=0)
    r = client.messages.create(model="m", max_tokens=10, messages=ask("ciao"))
    print(r)
    print(r.content[0].text, r.usage.input_tokens, r.to_json(indent=None))
    print([e.type for e in client.messages.create(model="m", max_tokens=10, messages=ask("x"), stream=True)])
    with client.messages.stream(model="m", max_tokens=10, messages=ask("x")) as s:
        print(list(s.text_stream), s.get_final_message().content[1].input, s.get_final_message().stop_reason)
    with client.messages.stream(model="m", max_tokens=10, messages=ask("x")) as s:
        print([e.snapshot for e in s if e.type == "input_json"])
    failing(anthropic.RateLimitError, client.messages.create, model="m", max_tokens=10, messages=ask("limit"))
    failing(anthropic.BadRequestError, client.messages.create, model="m", max_tokens=10, messages=ask("wrong"))
    print(client.with_options(max_retries=2).messages.create(model="m", max_tokens=10, messages=ask("retry")).content[0].text)
    client.close()


async def asynchronous():
    async with openai.AsyncOpenAI(api_key="k", base_url=url + "/v1") as a, anthropic.AsyncAnthropic(api_key="k", base_url=url) as b:
        many = await asyncio.gather(*(a.chat.completions.create(model="m", messages=ask(f"n{i}")) for i in range(5)), *(b.messages.create(model="m", max_tokens=5, messages=ask(f"n{i}")) for i in range(5)))
        print([m.choices[0].message.content if hasattr(m, "choices") else m.content[0].text for m in many])
        print([c.choices[0].delta.content async for c in await a.chat.completions.create(model="m", messages=ask("x"), stream=True)])
        async with b.messages.stream(model="m", max_tokens=5, messages=ask("x")) as s:
            print([t async for t in s.text_stream], (await s.get_final_message()).usage.output_tokens)


openai_part()
anthropic_part()
asyncio.run(asynchronous())
server.shutdown()
