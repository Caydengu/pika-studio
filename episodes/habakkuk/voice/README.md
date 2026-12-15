# An original reading

The included performance is synthetic. The description specifies a fictional adult storyteller. No samples of an existing speaker, presenter or channel were used. This preserves a specific approved performance across machines. To substitute a human reader, place a mono FLAC here, record the source in and out points and the destination in seconds in edits.json, then realign the new words and captions.

[Qwen3 TTS VoiceDesign, 1.7B, pinned revision](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign/tree/5ecdb67327fd37bb2e042aab12ff7391903235d3) produced this take locally. Model card licence Apache 2.0. The take was made with Python 3.12.3, qwen-tts 0.1.1, PyTorch 2.8.0, CUDA 12.8, bfloat16 and SDPA. The settings and spoken input are in [take.json](take.json). A new synthesis can give another performance. The audio file is the editorial source.

Pronunciation was auditioned in complete takes. The displayed text uses Habakkuk and pykrete. The voice prompt uses phonetic spellings. Compare the name with [Cambridge](https://dictionary.cambridge.org/us/pronunciation/english/habakkuk). The [alignment pass](../../../docs/align.md) uses the original recording and its spoken input. The editor maps the resulting timings through the cuts in recorded silence. A word scoring well is only a cue for where to listen.

For exact film rebuilds run `python -m studio mix` from the repository root. This needs neither speech model nor any network service. To direct another reading, see [the narration exercise](../../../docs/DIRECTOR.md).
