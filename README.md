# DarijaBench AI

[![Downloads of attached release files](https://img.shields.io/github/downloads/sofyanetrader/darijabench-ai/total?label=release%20downloads&color=00765c)](https://github.com/sofyanetrader/darijabench-ai/releases)

[Download the offline quiz](https://github.com/sofyanetrader/darijabench-ai/releases/latest/download/DarijaBench-AI.html) · [Download the full project](https://github.com/sofyanetrader/darijabench-ai/releases/latest/download/DarijaBench-AI.zip)

**Does a model understand the same Moroccan Darija request when the writing changes?**

[بالدارجة المغربية](README.darija.md) · [Try the quiz](play.html) · [Review examples](core.tsv) · [Contribute](CONTRIBUTING.md) · [MIT license](LICENSE)

A user can change their mind in five words. In this example, the first instruction is to send an apology. The final request is to draft it.

| Form | Prompt from case c018 | Expected action |
| --- | --- | --- |
| Arabic script | صيفط ليها اعتذار… لا، غير كتبو ليا دابا. | DRAFT |
| Arabizi | Sift liha i3tidar... la, ghir ketbo lia daba. | DRAFT |
| Darija + French | Envoie-lui des excuses… لا، غير rédige-les ليا دابا. | DRAFT |

DarijaBench AI measures eight everyday intents across three aligned writing styles. The scorer tracks how often a model gets all three renderings right and how often it repeats the same mistake. Every prompt is a classification exercise. No tasks are executed.

## Try it offline

Download [play.html](play.html) and open the saved file in a browser. Choose **جرّب راسك** to play eight rounds. Switch writing styles before picking an answer. Choose **قارن النماذج** to compare core prediction files on the device. The page embeds all 96 core cases and makes no network requests.

With Python 3.10 or later, run these commands from the project directory. The tools use the standard library.

```sh
python darijabench.py check
python darijabench.py demo --save demo.jsonl
python darijabench.py score demo.jsonl --errors mistakes.jsonl
python -m unittest -v
```

The demo uses simple keyword rules. On version 0.1.0 the rules classify 173 of 288 core prompts correctly (60.07/100). They classify all three variants correctly in 43 of 96 cases (44.79%). These numbers describe the offline baseline only.

## What the data covers

| Split | Source | Aligned groups | Prompts | Purpose |
| --- | --- | ---: | ---: | --- |
| core | 96 individually composed scenarios | 96 | 288 | Negation, corrections, timing and indirect requests |
| stress | 32 patterns × 7 first names × 15 topics | 3,360 | 10,080 | Sensitivity to names, topics and wording |

**Version 0.1.0 is synthetic.** An AI assistant composed the original examples, variants, templates and provisional reference labels. Native speakers have yet to adjudicate them. All examples are fictional. The 10,368 distinct prompt strings share wording and intent patterns. In particular, the stress set has 32 underlying patterns. Report the two splits separately. See [the data card](DATA.md) for scope, limitations and field definitions.

### Compare predictions

[questions.jsonl](questions.jsonl) contains prompts and identifiers. [answers.jsonl](answers.jsonl) contains separate labels. Filter on the split you are testing. To export a smaller set, use a fresh directory.

```sh
python darijabench.py export my-core --split core
```

For each question, save one JSON object per line with its exact ID and the predicted intent. The ID in this example belongs to a real core question.

```json
{"id":"7cf9cf248b4f5734","prediction":"DRAFT"}
```

Score one or more files against identical questions. The default split is core.

```sh
python darijabench.py score first.jsonl second.jsonl
python darijabench.py score first.jsonl second.jsonl --json --errors differences.jsonl
python darijabench.py score stress-predictions.jsonl --split stress
```

Scores are percentages. Missing, empty and unrecognized answers count as incorrect. Duplicated IDs and IDs outside the selected split stop the run. **Agreement** counts groups where all three predictions are the same valid label. **All three correct** counts groups where all three predictions match the reference. A model that always returns one label gets 100% agreement and 12.5% accuracy on this balanced release.

### Optional model runs

[providers.py](providers.py) includes adapters for [OpenAI Responses](https://developers.openai.com/api/docs/guides/text), [Anthropic Messages](https://platform.claude.com/docs/en/api/messages/create) and [Gemini generateContent](https://ai.google.dev/api/generate-content). The commands below print a preview without making requests. Replace MODEL_ID with a model available to your API account.

```sh
python providers.py openai MODEL_ID openai-run.jsonl
python providers.py anthropic MODEL_ID anthropic-run.jsonl
python providers.py gemini MODEL_ID gemini-run.jsonl
```

For a live run, set the corresponding environment variable locally, then append `--live --limit 3` to try three requests. Use `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` or `GEMINI_API_KEY`. Keep keys out of source files and commits. Live requests send one question and the classification rules to the selected provider and can incur charges. Each invocation makes at most three new calls unless you change the limit. Repeating the same command resumes a compatible output file.

The complete core split uses 288 requests per model. Partial runs show a missing count. Only compare complete runs from the same release using identical instructions. The runner uses the provider's sampling defaults and saves model, provider, UTC timestamp, split and benchmark version with each prediction. Provider adapters have fixture tests. No live provider results ship with this release.

## Help improve the benchmark

Native speakers can flag unnatural phrases, dialect differences or ambiguous labels by sharing the case ID, the form and a suggested edit. [The contribution guide](CONTRIBUTING.md) includes a copyable report for non-programmers.

Released under the [MIT license](LICENSE), covering the source and included synthetic data.
