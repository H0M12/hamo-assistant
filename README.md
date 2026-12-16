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
- **صوت طبيعي**: أصوات مايكروسوفت العصبية (edge-tts) بالعامية المصرية — `ar-EG-SalmaNeural` أو `ar-EG-ShakirNeural`.
- **كلامك بيتفهم محليًا**: موديل Whisper (faster-whisper) شغال على جهازك، مفيش صوت بيطلع من الجهاز.
- **مخ ذكي**: أي موديل عبر Ollama أو أي سيرفر متوافق مع OpenAI (LM Studio, Groq, OpenRouter...).
- **تحكم حقيقي**: ٢٦ أداة (برامج، صوت، ميديا، لقطات شاشة، كتابة، نوافذ، ملفات، ملاحظات، طاقة).
- **شغال حتى بدون موديل**: فيه أوامر جاهزة بالعربي والإنجليزي بتشتغل لو مفيش موديل متسطّب.
- **اختصار عام**: `Ctrl + Alt + H` يفتح السماع من أي مكان.

### التسطيب
1. نزّل `Hamo.exe` من صفحة [Releases](../../releases/latest).
2. دبل كليك. أول تشغيل محتاج نت مرة واحدة عشان ينزّل موديل الكلام (حوالي ٥٠٠ ميجا).
3. عشان تفهم أي كلام (مش أوامر جاهزة بس): سطّب [Ollama](https://ollama.com) وشغّل:
   ```
   ollama pull qwen2.5:7b-instruct
   ```
4. خلاص. هامو هيظهر على الشاشة، اتكلم أو اكتب في الشات.

> ملاحظة صريحة: ملف الـexe بيتعمل تلقائيًا على GitHub Actions (ويندوز ٦٤ بت).
> أول فتح بيكون بطيء شوية (٢٠–٤٠ ثانية) لأنه بيفك الملفات المؤقتة، بعدها عادي.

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
2. Double-click it. First launch needs internet once to fetch the speech model.
3. Optional but recommended, for real conversation: install [Ollama](https://ollama.com)
   and `ollama pull qwen2.5:7b-instruct`.
4. Settings live in `%APPDATA%\Hamo\config.json`.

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

### License
MIT © Hamdi Mohamed
