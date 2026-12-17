# Beta Mode

A family scam shield for Indian parents. It listens beside the phone during a suspicious call, warns the parent out loud in their own language, and tells their child within seconds.

**Languages:** Hindi, English, Telugu, Tamil, Kannada, Malayalam, Marathi, Gujarati, Bengali, Punjabi, Odia, and mixes of them.

## What it does

- **Call guard.** A spare phone, tablet or laptop listens to the speakerphone. When the caller follows a scam script, the screen turns red and a voice says what to do.
- **Family alert.** The child gets the caller's exact words, the matching official advisory and a way to call home. If they don't answer in a minute, a backup person is told.
- **Message check.** Paste a suspicious message, or send a screenshot or recording. Screenshots are read on our own server with Tesseract.
- **Practice calls.** With the parent's consent, a pretend scammer calls. It stops at the first risky answer and teaches.
- **Ready-made complaint.** The report is written in the exact format of the Chakshu form on Sanchar Saathi, or as an SMS to 1909. A person submits it, because the portal needs their OTP and declaration.

## How it works

```mermaid
flowchart LR
  mic[Browser mic] -->|PCM over WebSocket| ears[Amazon Transcribe<br/>or Sarvam Saaras]
  ears --> rules[Cue patterns<br/>instant]
  ears --> jev[Sarvam Prism<br/>14 yes/no questions per line,<br/>and who is speaking]
  ears --> agent[Strands agent<br/>GPT-6 Luna, Claude Haiku 5.5 or Bedrock]
  rules & jev & agent --> verdict[Verdict with quotes<br/>and official advisory]
  verdict --> parent[Spoken warning]
  verdict --> sfn[Step Functions] --> child[Telegram, email, web page]
  sfn -->|no answer| backup[Backup person]
  verdict --> ddb[(DynamoDB)]
```

Three readers work at different speeds. Patterns react at once. Prism understands each finished line in about a tenth of a second and gives a probability for every cue. The agent reads the whole call, can clear a false suspicion, and catches scripts nobody wrote a pattern for. Its quotes are checked against the transcript, so an invented quote cannot raise an alarm. Spoken warnings are fixed sentences, never model output.

## Run it

Needs [uv](https://docs.astral.sh/uv/), Node 26, pnpm, ffmpeg and Tesseract. No AWS account or keys.

```sh
make setup
make api    # terminal 1
make web    # terminal 2, then open http://localhost:4127/try
```

To use your microphone offline, run `uv sync --extra local` and start the API with `EARS_ENGINE=whisper`. This handles Hindi, English and Tamil. For Telugu, also run `ears/scripts/get_language_model.py`. For every language with one key, set `SARVAM_API_KEY`, `EARS_ENGINE=sarvam` and `FAST_READER=prism` in `.env`. All settings are in [.env.example](.env.example).

## Results

| Calls, 110 in 11 languages | Scams caught | False alarms |
|---|---|---|
| Keyword list | 55% | 11% |
| Beta Mode, fast check only (Prism) | 95% | 1.8% |
| **Beta Mode (Prism and GPT-6 Luna)** | **100%** | **1.8%** |

| Messages, 639 in Hindi, English and Hinglish | Scams caught | False alarms |
|---|---|---|
| Keyword list | 58% | 30% |
| Beta Mode, offline | 90% | 1.2% |
| **Beta Mode (offline and GPT-6 Luna)** | **96%** | **1.2%** |

Half the warnings in scam calls come by the caller's second line. In a live run the warning started about half a second after the sentence ended.

All 55 scam calls were caught, but they were written by an AI model (DeepSeek), not recorded from real victims, so expect less in real life. They were kept apart from the calls used for tuning, which came from a different model. The messages are from a [synthetic, audited dataset](https://huggingface.co/datasets/Ridham115/indian-scam-sms-synthetic-audited) (CC BY 4.0), and the offline model was trained on other messages from it.

## Layout

| Folder | Owns |
|---|---|
| [contracts](contracts) | Shared types. The only thing the others have in common |
| [ears](ears) | Audio to text |
| [brain](brain) | Detection, advisories, practice calls, benchmark |
| [family](family) | Storage, alerts, API, deployment |
| [web](web) | Parent and child screens |

See [docs/workstreams.md](docs/workstreams.md) for how to work on one without touching the others, and [docs/deploy.md](docs/deploy.md) for AWS.

## Limits

- It can miss a scam. A quiet screen is not proof that a caller is honest.
- Warnings and word lists outside Hindi and English still need review by native speakers.
- Sound and text go to the speech and language services you turn on. Audio is never stored.
