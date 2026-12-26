# Data card · 0.1.0

## Intended use

DarijaBench AI is an exploratory evaluation of final intent in short, standalone Moroccan Arabic requests. The label describes what a user wants, regardless of whether an assistant has enough information or permission to carry it out. The task measures classification. It does not establish general language fluency, factual knowledge or suitability for deployment.

## Provenance and review

An AI assistant composed these synthetic examples for this repository. There are no scraped messages, customer records, actual bookings or conversation logs. Names are fictional first-name substitutions. A native-speaker review has yet to take place. Spelling, translations, regional coverage and labels may need corrections. Contributions should identify their source and review status.

Each core scenario has three aligned texts. The Arabic form uses Arabic script. Arabizi uses Latin letters and may use numerals such as 3 and 7. Mixed examples combine French with Moroccan Arabic. Some forms are paraphrases, so accuracy differences can reflect vocabulary as well as script.

## Reference policy

Take the last clear instruction after self-correction. A request to send now phrased as a polite question is SEND. Asking if something was already sent is STATUS. A fresh unsent message is DRAFT. A revision to existing text is EDIT. Programming a future delivery is SCHEDULE. Asking for a reminder so the speaker can act is REMIND. CANCEL removes an existing plan, while KEEP preserves the original state. See the exact classification instructions in [darijabench.py](darijabench.py).

## Layout

The editable sources are [core.tsv](core.tsv), [templates.tsv](templates.tsv), [people.tsv](people.tsv) and [items.tsv](items.tsv). All files use UTF-8. Source IDs beginning with c refer to core scenarios. A reference such as t03-p02-i04 identifies a pattern, person and topic.

| File | Field | Meaning |
| --- | --- | --- |
| questions.jsonl | id | Stable identifier for one form of one case |
| questions.jsonl | group | Shared ID for three aligned forms |
| questions.jsonl | split | core or stress |
| questions.jsonl | form | arabic, arabizi or mixed |
| questions.jsonl | text | The request to classify |
| answers.jsonl | id | Joins to the question ID |
| answers.jsonl | label | One of the eight reference intents |
| answers.jsonl | source | Original case or expanded template key |

Source keys map deterministically to opaque 16-character IDs. IDs remain stable when a spelling changes. Record the dataset version with results. The files are ordered by ID. To reproduce them, run `python darijabench.py export fresh-data` from the project root.

## Limitations and reporting

All variants within a group share one reference label. Each intent appears 12 times per form in core and 420 times per form in stress. The name and topic permutations are correlated. Treat each template as a family when studying robustness. Avoid training on the public answer key or randomly splitting closely related rows into training and test data. This release has no private holdout set.

Report the release, model ID, run date, prompt, coverage, invalid count and scores by split and writing style. Inspect small score differences against the original cases. No independent native review, population sampling or statistical significance testing is implied.
