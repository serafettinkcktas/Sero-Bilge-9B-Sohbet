# Değişiklikler ve kaynaklar / Changes and attribution

**Built with Bilge — https://bilge.gov.tr/license**  
Derived from Bilge-9B, developed by TÜBİTAK BİLGEM. Independent modifications by Sero, 12 December 2026. Not endorsed by the original developer.

## File-level changes

- Original model: `BILGEM-AI/Bilge-9B-base@80a1afcddd45b33cebad7924d3233316d33dde88`. Bilge Community License 1.0 applies to the derivative model; the dataset licenses are not a replacement for it. See LICENSE, NOTICE and TRADEMARK.md.
- `adapter/adapter_model.safetensors`: new two-stage PEFT LoRA weights. SHA256 `a86c43993cff83302349583122b729621b2d66cd756bac265b58633ea871660c`. `adapter/adapter_config.json`: original local path replaced with pinned upstream model identifier and revision.
- `model-*.safetensors`, index and `config.json`: merged LoRA into the BF16 base with PEFT 0.22.0 safe merge; reserialized and sharded. `gguf/*.gguf`: converted the merged model to BF16 GGUF then quantized independently without importance matrices. Do not attach the adapter to merged weights. Quantizing the base before loading a LoRA is a different operation.
- `tokenizer.json` and `tokenizer_config.json` copied from the base. `chat_template.jinja` added for text ChatML. `generation_config.json` replaced: no sampling, no repetition penalty, end marker 1. `compat/bilge.patch` adds a pre-tokenizer mapping and regex for llama.cpp `7bc939427c7bb76d770e90d944790db5bc3eabfd`; see `compat/LLAMA-LICENSE`.

## Data / Veri

The following revisions were inspected at packaging time. The original chat training loader did not pin dataset revisions; byte-identical reconstruction of that run is not claimed.

- [serhatkagans/turkish-chat-sft-v4](https://huggingface.co/datasets/serhatkagans/turkish-chat-sft-v4/tree/52a33d3f8b720630d76294de8001db107b304bdf), Apache-2.0 per card, synthetic conversations and replay prompts. [License](licenses/turkish-chat-sft-v4.txt).
- [cisimcik/turkish-chat-max-25k](https://huggingface.co/datasets/cisimcik/turkish-chat-max-25k/tree/7cf29049fd24970df3a32fb19a49eedd937128b9), config `all`, Apache-2.0 per card. [License](licenses/turkish-chat-max-25k.txt). Upstream third-party provenance is not independently certified.
- [Turkish Wikipedia contributors via Wikimedia](https://huggingface.co/datasets/wikimedia/wikipedia/tree/b04c8d1ceb2f5cd4588862100d08de323dccfbaa), `20231101.tr`. The dataset card lists [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) and [GFDL](https://www.gnu.org/licenses/fdl-1.3.html), with exceptions. Consult individual article histories and applicable article-specific terms. See [2,430 article titles and links](SOURCES.tsv). Selected excerpts were transformed into 3,704 training tasks via Qwen/Qwen3-32B-AWQ and rule-based pairing, including summarization, rewriting, extraction and answerability. No article text or generated training corpus is distributed in this model package.
- Custom identity examples; 163 distinct rows in the continuation identity file, used three times. Repetition across phases is intentional. Replayed general chats: 2,000. The 500 synthetic strict evaluation items were not used to train the model. Full pretraining overlap is unknown.

Veri kartı beyanları kayıt altına alınmıştır; bunlar tüm üçüncü taraf haklarının tek tek doğrulandığı anlamına gelmez. Eğitim derlemi bu dağıtımın parçası değildir. Değiştirilen ağırlıklar, şablon ve üretim ayarları Sero tarafından hazırlanmıştır.
