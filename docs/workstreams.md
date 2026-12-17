# Workstreams

Each folder can be built by one person. They meet only in `contracts/`.

| Work on | Edit only | Run without the others |
|---|---|---|
| Ears | `ears/` | `uv run pytest ears`, `ears/scripts/hear_samples.py` |
| Brain | `brain/` | `uv run pytest brain`, `make bench` |
| Family | `family/` | `uv run pytest family` |
| Web | `web/` | `make api` with default settings plays sample calls |

## Changing the contract

1. Tell everyone. This is the one shared file.
2. Edit `contracts/src/beta_contracts/models.py`. Adding a field is safe. Renaming or removing one needs a new `CONTRACT_VERSION`.
3. Run `make contracts` and commit the schema and the web types with it.

## Easy things to pick up

- **Correct a language.** Warnings are in `brain/src/beta_brain/data/warnings.json`, scam words in `regional_words.json`, screen text in `web/src/lib/words-indian.json`. No code needed.
- **Translate practice calls.** `brain/src/beta_brain/data/drills.json` has Hindi, Telugu and English.
- **Add real messages.** Remove names and numbers first, then add them to the benchmark.
