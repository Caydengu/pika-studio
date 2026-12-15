# An original reading

The included performance is synthetic. The description specifies a fictional adult storyteller. No samples of an existing speaker, presenter or channel were used. This preserves a specific approved performance across machines. The fourth edit uses a 58.08-second take conformed to a 57-second film. Pauses, breaths and mix automation change its delivery while preserving every spoken word. To substitute a human reader, follow the [take and receipt instructions](../../../docs/VOICE.md). Update timings, the pause edits, the caption sheet and the reviewed transcript before mixing.

[Qwen3 TTS VoiceDesign, 1.7B, pinned revision](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign/tree/5ecdb67327fd37bb2e042aab12ff7391903235d3) produced this take locally. Model card licence Apache 2.0. The take was made with Python 3.12.3, qwen-tts 0.1.1, PyTorch 2.8.0, CUDA 12.8, bfloat16 and SDPA. The settings and spoken input are in [take.json](take.json). A new synthesis can give another performance. The audio file is the editorial source.

Pronunciation was auditioned in complete takes. The displayed text uses Habakkuk and pykrete. The voice prompt uses phonetic spellings. Compare the name with [Cambridge](https://dictionary.cambridge.org/us/pronunciation/english/habakkuk). The [alignment pass](../../../docs/align.md) uses the original recording and its spoken input. The editor maps the resulting timings through the cuts in recorded silence. A word scoring well is only a cue for where to listen.

For exact film rebuilds run `python -m studio mix` from the repository root. This needs neither speech model nor any network service. To direct another reading, see [the narration exercise](../../../docs/DIRECTOR.md).
