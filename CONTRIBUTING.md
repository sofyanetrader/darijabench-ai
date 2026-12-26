# Help review DarijaBench AI

You can contribute without writing code. Open an issue with the case identifier shown on the quiz or in a source table. Write in Darija, French or English. Explain when the phrasing would sound natural and whether the three versions ask for the same thing.

```text
Case ID
Writing style
Current phrase
Proposed phrase
Intended label
Why this helps
```

Propose original, fictional examples that you can share under the project license. Exclude private messages, contact details, names of real customers, API keys and account screenshots. Flag AI-assisted suggestions so reviewers can prioritize independent feedback.

## Editing the data

1. Change the relevant UTF-8 TSV source. Keep existing IDs stable. For a new scenario, include all three forms, a fresh c-number and one final intent.
2. Check whether the sample confuses a reminder with automatic sending, or cancellation with keeping the original plan.
3. Run `python darijabench.py check` to catch duplicate texts and broken alignments.
4. Run `python sync_play.py`, then `python darijabench.py export fresh-data`. Review the generated files and copy both JSONL files from the fresh directory into the project root.
5. If adding cases, update the counts and baseline in the docs, release version, and balance tests. Keep the eight intent classes balanced for a release.
6. Run `python -m unittest -v` and open the quiz locally. Describe which examples changed in the pull request.

A reviewer should read each form independently before checking the proposed label. When two readings are plausible, explain the ambiguity and suggest a minimal clarification.
