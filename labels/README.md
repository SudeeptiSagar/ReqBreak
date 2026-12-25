# Labels

- `claude.json`: positions 1-100, labelled by an AI (Claude Opus 5.6) on 25 Dec 2026. It read only the sentences, and the file was committed before any score was calculated. **These are not human labels, and nobody has checked them.**
- `fresh.json`: positions 601-650, labelled the same way after the extraction code was committed. Three pixel values were left out by mistake (612 and 630).
- `claude_second.json`: positions 51-100 again, labelled by the same AI model in a later session on 25 Dec 2026, and committed before it was compared with `claude.json`. 49 of 50 sentences match, with 47 items in common out of 48 and 47. **This shows the AI is consistent, not that it is right.** It is not a human check, and no score uses this file.
- `person1.json`, `person2.json`, `check1.json`, `check2.json`: human labels made with `scripts/label_app.py`. When all 100 exist, they are used instead.

**Rule used:** count every number, written in digits with a unit ReqBreak knows, that states something about the system or the project. Skip names ("Gemini 8m Telescopes"), document numbers, definitions and general background. "Within" and "at most" are `<=`. A plain stated figure is `==`. A range gives two items.
