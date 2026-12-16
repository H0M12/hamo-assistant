![Hamo](docs/banner.png)

# Hamo — هامو

مساعد شخصي على ويندوز بيتكلم معاك بالصوت، بيظهر على الشاشة كشخصية، وبيتحكم فعليًا في الجهاز.

A Windows desktop assistant: talk to it, it talks back, and it actually controls the machine.

![Hamo states](docs/states.png)

---

## بالعربي

### إيه ده؟
هامو تطبيق ويندوز بيقعد على سطح المكتب كشخصية صغيرة. بتكلمه بالصوت، بيرد عليك بصوت طبيعي،
وبينفذ أوامر حقيقية على الجهاز: يفتح برامج، يظبط الصوت، ياخد لقطة شاشة، يكتب مكانك،
يقفل الشاشة، يدور على ملفات، يحفظ ملاحظات.

### المميزات
- **شخصية على الشاشة** بترمش وتتنفس وتتحرك، وبتغير لونها حسب حالتها (سامع / بيفكر / بيتكلم).
- **صوت مصري**: بروفايل صوت ثابت بالعامية المصرية (`ar-EG-SalmaNeural`) بدرجة نغمة وسرعة مضبوطين عشان يبقى صوته هو، مع بديل ويندوز لو مفيش نت.
- **كلامك بيتفهم محليًا**: موديل Whisper (faster-whisper) شغال على جهازك، مفيش صوت بيطلع من الجهاز.
- **مخ جوّه التطبيق**: موديل Qwen2.5-3B كمّي (GGUF) شغال محليًا على جهازك عبر llama.cpp — مفيش سيرفر ولا إنترنت بعد أول تشغيل.
- **اختياري**: أي موديل عبر Ollama أو أي سيرفر متوافق مع OpenAI (LM Studio, Groq, OpenRouter...).
- **تحكم حقيقي**: ٢٦ أداة (برامج، صوت، ميديا، لقطات شاشة، كتابة، نوافذ، ملفات، ملاحظات، طاقة).
- **شغال حتى بدون موديل**: فيه أوامر جاهزة بالعربي والإنجليزي بتشتغل لو مفيش موديل متسطّب.
- **اختصار عام**: `Ctrl + Alt + H` يفتح السماع من أي مكان.

### التسطيب
1. نزّل `Hamo.exe` من صفحة [Releases](../../releases/latest).
2. دبل كليك. أول تشغيل بيعمل كل حاجة لوحده: بينزّل موديل الكلام وموديل المخ
   (حوالي ٢.٥ جيجا، مرة واحدة بس) وبيوريك شريط تقدم.
3. بعد كده التطبيق شغال لوحده، بدون نت وبدون أي حاجة تتسطّب.

> مفيش Ollama ومفيش تيرمنال. لو عايز موديل أكبر بعدين، تقدر تخلي هامو يستخدم
> Ollama من ملف الإعدادات (`llm.provider = "ollama"`).

> أول فتحة للـexe نفسه بتاخد ٢٠–٤٠ ثانية لأنه بيفك الملفات المؤقتة، بعدها عادي.

### الإعدادات
كل حاجة في ملف واحد: `%APPDATA%\Hamo\config.json`
```json
{
  "llm": { "provider": "ollama", "base_url": "http://localhost:11434", "model": "qwen2.5:7b-instruct" },
  "tts": { "voice": "ar-EG-SalmaNeural" },
  "stt": { "model": "small" }
}
```
- عايز أدق في الكلام؟ غير `stt.model` لـ `medium` أو `large-v3` (أبطأ وأدق).
- عايز صوت رجالي؟ `ar-EG-ShakirNeural`.
- عايز موديل أقوى؟ غير `llm.model` لأي موديل عندك على Ollama.

### المشاكل الشائعة
| المشكلة | الحل |
| --- | --- |
| مفيش صوت | اتأكد من النت (أصوات edge محتاجة نت)، أو غير `tts.engine` لـ `sapi` |
| مش بيفهم كلامي | زوّد `audio.vad_multiplier` أو غيّر مايك من `audio.input_device` |
| بيرد بأوامر جاهزة بس | Ollama مش شغال — افتح Terminal واكتب `ollama serve` |
| المايك مش شغال | إعدادات ويندوز ← الخصوصية ← الميكروفون ← اسمح للتطبيقات |

---

## English

### What it is
Hamo is a Windows desktop assistant with an on-screen character. You speak, it answers out
loud, and it runs real actions on the PC through 26 tools.

### Features
- Animated character window (frameless, always on top, draggable) that blinks, floats and
  changes colour with state: listening, thinking, speaking.
- Local speech recognition with faster-whisper, Arabic and English.
- Natural text to speech through Microsoft Edge neural voices, with a Windows SAPI fallback.
- Any LLM: Ollama locally, or any OpenAI-compatible endpoint.
- Real PC control: apps, volume, media keys, screenshots, typing, windows, files, notes,
  power, brightness, clipboard, system info.
- Built-in Arabic/English command parser so it is useful before any model is installed.

### Install
1. Download `Hamo.exe` from [Releases](../../releases/latest).
2. Double-click it. On first run the app fetches its own speech model and its own
   language model (~2.5 GB, once, with a progress window).
3. After that it runs fully offline. Nothing else to install.

Optional: point `llm.provider` at `ollama` in `%APPDATA%\Hamo\config.json` to use a
bigger model you already have.

### How it is put together
```
hamo/
  app.py            wires character + mic + model + tools, tray, hotkey
  llm.py            Ollama / OpenAI-compatible chat with tool calling
  tools.py          26 PC-control tools + offline intent parser
  speech/stt.py     microphone -> VAD -> faster-whisper
  speech/tts.py     edge-tts -> QtMultimedia playback (SAPI fallback)
  ui/character.py   the character, painted with QPainter
  ui/avatar.py      the transparent always-on-top window
  ui/chat.py        chat panel
```
The executable is built by GitHub Actions (`.github/workflows/build-windows.yml`) with
PyInstaller on `windows-latest`, and attached to the release.

### Built on
[faster-whisper](https://github.com/SYSTRAN/faster-whisper) ·
[edge-tts](https://github.com/rany2/edge-tts) ·
[PySide6](https://doc.qt.io/qtforpython/) ·
[Ollama](https://ollama.com) ·
[pycaw](https://github.com/AndreMiras/pycaw) ·
[Pillow](https://python-pillow.org) ·
[pyttsx3](https://github.com/nateshmbhat/pyttsx3)

### Contact the developer
Built by **H0M | ENG_HAMDI** — [h0m12.github.io](https://h0m12.github.io)

Inside the app: the "تواصل مع المطور" button under the chat box, and the same entry
in the tray menu, both open the site in the default browser.

### License
MIT © Hamdi Mohamed
