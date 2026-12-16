"""The language model brain: talks to Ollama or any OpenAI-compatible server
and runs tool calls against hamo.tools."""
from __future__ import annotations

import datetime as dt
import json
import re

import requests

from . import tools


class BrainError(RuntimeError):
    """Raised when the model cannot be reached at all."""


SYSTEM_PROMPT = """\
انت "هامو"، مساعد شخصي ذكي شغال جوه جهاز {user} بنظام ويندوز، وبتظهر على الشاشة كشخصية كرتونية.
- بتتكلم مع {user} بالصوت، وبتشوف كلامه مكتوب من التعرف على الصوت فممكن يكون فيه أخطاء إملائية، خمّن المعنى.
- ردودك قصيرة وطبيعية، بالعامية المصرية، من غير مقدمات ولا شرح زايد. جملة أو جملتين.
- عندك أدوات حقيقية بتتحكم في الجهاز: تفتح برامج، تظبط الصوت، تعمل لقطة شاشة، تكتب، تقفل الشاشة، تدور على ملفات، تحفظ ملاحظات.
- لو الطلب محتاج فعل على الجهاز، نادي الأداة المناسبة فورًا. لو محتاج تأكيد لحاجة خطيرة (قفل الجهاز، إغلاق برنامج) اسأل الأول.
- لو مش عارف حاجة أو الأداة فشلت، قول كده بصراحة بدل ما تخترع.
- متقولش انك موديل ولا تتكلم عن نفسك كبرنامج، انت هامو.
- الوقت الحالي: {now}.
"""

JSON_TOOLS_HINT = """\
مفيش tool calling في الموديل ده، فاستخدم بروتوكول JSON ده بدل منه:
لو عايز تنفذ أداة، رد بجسون واحد بس بالشكل:
{{"tool": "اسم الأداة", "args": {{...}}}}
ولو عايز ترد على المستخدم بكلام، رد بجسون بالشكل:
{{"reply": "كلامك"}}
الأدوات المتاحة:
{tools}
"""


def _now() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


class Brain:
    def __init__(self, cfg, user_name: str = "Hamdi"):
        self.cfg = cfg
        self.user_name = user_name
        self.history: list[dict] = []
        self.tools_mode = "native"
        if str(cfg.get_path("llm.provider", "local")).lower() == "local":
            # llama.cpp models answer through the JSON protocol below
            self.tools_mode = "json"

    # ------------------------------------------------------------------
    def _system(self) -> dict:
        prompt = SYSTEM_PROMPT.format(user=self.user_name, now=_now())
        if self.tools_mode == "json":
            listing = "\n".join(
                f"- {s['function']['name']}: {s['function']['description']} "
                f"({json.dumps(s['function']['parameters'].get('properties', {}), ensure_ascii=False)})"
                for s in tools.describe()
            )
            prompt += "\n" + JSON_TOOLS_HINT.format(tools=listing)
        return {"role": "system", "content": prompt}

    def reset(self) -> None:
        self.history.clear()

    # ------------------------------------------------------------------
    def _http(self, path: str, payload: dict) -> dict:
        base = str(self.cfg.get_path("llm.base_url", "")).rstrip("/")
        timeout = int(self.cfg.get_path("llm.timeout", 120))
        headers = {"Content-Type": "application/json"}
        key = self.cfg.get_path("llm.api_key", "")
        if key:
            headers["Authorization"] = f"Bearer {key}"
        try:
            resp = requests.post(base + path, json=payload, headers=headers, timeout=timeout)
        except requests.RequestException as exc:
            raise BrainError(f"مش قادر أوصل للموديل على {base} ({exc.__class__.__name__})") from exc
        if resp.status_code >= 400:
            raise BrainError(f"الموديل رجّع خطأ {resp.status_code}: {resp.text[:300]}")
        return resp.json()

    # ------------------------------------------------------------------
    def _complete(self, messages: list[dict]) -> dict:
        provider = str(self.cfg.get_path("llm.provider", "local")).lower()
        if provider == "local":
            from .local_llm import LocalModel, LocalModelError

            try:
                text = LocalModel.get(self.cfg).complete(
                    messages, float(self.cfg.get_path("llm.temperature", 0.6)))
            except LocalModelError as exc:
                raise BrainError(str(exc)) from exc
            return {"content": text, "calls": [],
                    "raw_assistant": {"role": "assistant", "content": text}}
        model = self.cfg.get_path("llm.model", "qwen2.5:7b-instruct")
        temperature = float(self.cfg.get_path("llm.temperature", 0.6))
        use_tools = self.tools_mode == "native"

        if provider == "ollama":
            payload = {
                "model": model,
                "messages": messages,
                "stream": False,
                "options": {"temperature": temperature},
            }
            if use_tools:
                payload["tools"] = tools.describe()
            data = self._http("/api/chat", payload)
            msg = data.get("message", {}) or {}
            calls = []
            for call in msg.get("tool_calls") or []:
                fn = call.get("function", {}) if isinstance(call, dict) else {}
                args = fn.get("arguments", {})
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except Exception:
                        args = {}
                calls.append({"name": fn.get("name", ""), "args": args or {}})
            return {"content": (msg.get("content") or "").strip(), "calls": calls,
                    "raw_assistant": {"role": "assistant", "content": msg.get("content") or ""}}

        # OpenAI-compatible (OpenAI, Groq, LM Studio, llama.cpp server, OpenRouter...)
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "stream": False,
        }
        if use_tools:
            payload["tools"] = tools.describe()
            payload["tool_choice"] = "auto"
        data = self._http("/chat/completions", payload)
        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message", {}) or {}
        calls = []
        for call in msg.get("tool_calls") or []:
            fn = call.get("function", {})
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except Exception:
                args = {}
            calls.append({"name": fn.get("name", ""), "args": args,
                          "id": call.get("id", "")})
        return {"content": (msg.get("content") or "").strip(), "calls": calls,
                "raw_assistant": msg}

    # ------------------------------------------------------------------
    def _parse_json_protocol(self, text: str) -> dict:
        match = re.search(r"\{.*\}", text or "", re.S)
        if not match:
            return {"content": text.strip(), "calls": []}
        try:
            data = json.loads(match.group(0))
        except Exception:
            return {"content": text.strip(), "calls": []}
        if isinstance(data, dict) and data.get("tool"):
            return {"content": "", "calls": [{"name": str(data["tool"]),
                                              "args": data.get("args") or {}}]}
        if isinstance(data, dict) and data.get("reply"):
            return {"content": str(data["reply"]).strip(), "calls": []}
        return {"content": text.strip(), "calls": []}

    # ------------------------------------------------------------------
    def ask(self, text: str, on_tool=None) -> str:
        """Send user text, run any tool calls, return the final spoken reply."""
        self.history.append({"role": "user", "content": text})
        self.history = self.history[-16:]
        max_rounds = int(self.cfg.get_path("llm.max_tool_rounds", 4))
        messages = [self._system()] + self.history
        final = ""

        for _ in range(max_rounds):
            try:
                result = self._complete(messages)
            except BrainError as exc:
                if self.tools_mode == "native":
                    # the server may reject the tools field: retry once in JSON mode
                    self.tools_mode = "json"
                    messages = [self._system()] + self.history
                    try:
                        result = self._complete(messages)
                    except BrainError:
                        raise exc
                else:
                    raise

            if self.tools_mode == "json":
                parsed = self._parse_json_protocol(result.get("content", ""))
                result["content"] = parsed["content"]
                result["calls"] = parsed["calls"]

            calls = result.get("calls") or []
            if not calls:
                final = result.get("content", "").strip()
                break

            messages.append(result.get("raw_assistant") or
                            {"role": "assistant", "content": result.get("content", "")})
            for call in calls:
                outcome = tools.run(call["name"], call.get("args") or {})
                if on_tool:
                    on_tool(call["name"], call.get("args") or {}, outcome)
                messages.append({"role": "tool", "content": outcome,
                                 "tool_name": call["name"]})
        else:
            final = "خلصت اللي قدرت عليه، بس الموضوع طال شوية."

        if final:
            self.history.append({"role": "assistant", "content": final})
        return final or "تم."


def health_check(cfg) -> tuple[bool, str]:
    """Quick check that the configured model is usable."""
    if str(cfg.get_path("llm.provider", "local")).lower() == "local":
        from .local_llm import LocalModel

        model = LocalModel.get(cfg)
        if model.is_ready():
            return True, "الموديل المحلي جاهز"
        return False, "موديل المخ لسه ما نزّلش"
    base = str(cfg.get_path("llm.base_url", "")).rstrip("/")
    try:
        resp = requests.get(base + "/api/tags", timeout=4)
        if resp.status_code == 200:
            names = [m.get("name", "") for m in resp.json().get("models", [])]
            return True, ", ".join(names[:6]) or "مفيش موديلات متسطبة"
    except Exception:
        pass
    try:
        resp = requests.get(base + "/models", timeout=4,
                            headers={"Authorization": f"Bearer {cfg.get_path('llm.api_key', '')}"})
        if resp.status_code == 200:
            return True, "الموديل متاح"
    except Exception:
        pass
    return False, "مش لاقي الموديل شغال"
