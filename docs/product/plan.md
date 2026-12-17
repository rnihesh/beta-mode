---
title: Beta Mode - Plan
type: feat
topic: beta-mode
artifact_contract: ce-unified-plan/v1
artifact_readiness: requirements-only
build_status: in progress, see README.md and docs/workstreams.md
product_contract_source: ce-brainstorm
execution: code
---

# Beta Mode - Plan

## Goal Capsule

**Objective:** Build Beta Mode, a family scam shield for Indian parents. It must visibly run on AWS, use real data and take real actions.

**Product authority:** The user (team lead). Work splits into four non-colliding workstreams (see How This Work Fits Together) so it can be built solo or handed to up to three teammates.

**Open blockers:**
- No AWS resource may be created, changed, deployed or enabled without the user's explicit permission at that moment. Local development (including LocalStack and SAM local) needs no permission.
- No git repository yet. Do not create one until the user says.

## Product Contract

### Summary

Beta Mode guards an Indian parent during a suspicious phone call. The parent puts the call on speaker near a guard device; Beta Mode transcribes it live in Hindi, English or Hinglish, recognises the scam script, warns the parent out loud, and alerts the adult child within seconds with evidence and the matching official advisory. Two smaller modes complete it: forward-and-check for SMS, screenshots and recordings, and a consented browser fire drill that trains the parent and sends the child a report card.

### Problem Frame

Phone scams aimed at older Indians ("digital arrest" by fake CBI or customs officers, KYC expiry, electricity disconnection, courier parcels, OTP requests) work by keeping the victim on the line, frightened and cut off from family. Reported cyber-fraud losses in India were about Rs 55,050 crore across 65.89 lakh complaints for 2021-2025 (Lok Sabha reply, July 2026); digital-arrest estimates vary widely by source, so any figure quoted must be hedged.

Existing protection leaves a gap. Google Scam Detection warns during live calls but only on Pixel 9+ and some Samsung phones, only for unknown numbers, off by default, with no family alert. Truecaller Family Protection alerts an admin about spam numbers but does not understand what is being said. Telecom filters (Airtel, Jio) block known numbers but cannot catch a live human script. Sanchar Saathi Chakshu is for reporting after the fact. Scam-drill prototypes exist but are drill-only. Nothing combines live understanding of a Hindi/Hinglish call, an instant alert to the child carrying call context, and consented practice.

### Actors

- A1. Parent: older person receiving calls and messages; may have limited tech comfort; prefers Hindi or Hinglish.
- A2. Adult child (guardian): sets up Beta Mode for the parent, receives alerts, views history and drill report cards.
- A3. Scammer: the caller or sender; never interacts with Beta Mode directly.
- A4. Beta Mode agent: transcribes, classifies, cites advisories, decides when to alert.

### Key Decisions

- **Live call guard is the hero feature; forward-and-check and fire drill are supporting modes.** The user asked for the hardest, most winnable build; live understanding of a call is the clearest gap in prior art. (session-settled: user-approved — chosen over forward-and-check or drill as hero: hardest and least covered by existing products) Governs R1-R6.
- **A second guard device listens to the speakerphone.** Android and iOS block apps and web pages from reading call audio, so a spare phone, tablet or laptop running the guard web app is the only path that works on every handset. Governs R1, R2.
- **Alerts to the child go over Telegram and email first; WhatsApp is a stretch.** WhatsApp via AWS needs Meta business verification and templates, and Indian SMS needs DLT registration; Telegram works immediately. Governs R8.
- **The fire drill runs in the browser with a speech-to-speech voice, not as a real phone call.** Amazon Connect cannot be relied on to call Indian numbers. Governs R13-R15.
- **No automatic call blocking or hang-up.** Beta Mode warns and alerts; the parent and child stay in control. Governs R5.
- **Detection may use Bedrock cross-region inference, so transcripts can leave India; this is disclosed.** Claude and Nova reasoning models are not hosted in-region in Mumbai.
- **Every warning cites evidence.** Each verdict quotes the transcript lines that triggered it and links the matching official advisory, so judges and families can check it. Governs R4, R10.

### Requirements

**Live call guard**
- R1. The parent (or child, during setup) can start a guard session on any device with a browser and microphone, in one tap, with no account needed on the parent's side once paired.
- R2. During a session, Beta Mode transcribes speech from the speakerphone in near real time and handles Hindi, English and mixed Hinglish.
- R3. Beta Mode assesses risk continuously during the call and recognises the major Indian scam patterns: impersonation of police, CBI, customs, courts or regulators; "digital arrest" and threats; KYC or account blocking; electricity or utility disconnection; courier or parcel; requests for OTP, PIN, remote-access apps or money transfer; instructions to stay on the line or keep it secret.
- R4. When risk crosses the alert threshold, the guard shows and speaks a short, calm warning in the parent's language, naming the specific red flag heard.
- R5. Beta Mode never ends, blocks or interferes with the call itself.
- R6. A warning fires within 10 seconds of the first clear scam cue being spoken.

**Family loop**
- R7. A child can register, pair one or more parents, and choose alert channels.
- R8. When a warning fires (live or forwarded), the child receives an alert within 5 seconds containing the parent's name, what was detected, the triggering transcript lines, the matching advisory, and a one-tap way to call the parent.
- R9. The parent's screen tells them "Your child has been alerted" so they know help is coming.
- R10. The child dashboard shows a timeline of sessions and checks, each with the verdict, evidence and advisory, plus drill report cards.

**Forward and check**
- R11. The parent or child can submit a suspicious SMS text, screenshot or short call recording and get a verdict with evidence and advisory in plain Hindi or English.
- R12. A high-risk forwarded item triggers the same child alert as R8.

**Fire drill**
- R13. A child can schedule a drill only for a parent who has given consent, and can cancel it.
- R14. In a drill, a realistic scammer voice runs a known script with the parent in the browser, reveals itself at the first risky action or after a time limit, and then teaches the specific red flags in under a minute.
- R15. After a drill, the child receives a report card: script used, how far the parent went, which red flags they caught or missed, and one tip.

**Evidence and benchmark**
- R16. A knowledge base of real official advisories (I4C / cybercrime.gov.in, RBI, CERT-In, Sanchar Saathi, state police) backs every citation.
- R17. A labelled evaluation set combines public Hinglish scam datasets with real scam messages and transcripts collected by the team (with personal data removed) plus genuine non-scam messages and calls.
- R18. A benchmark page reports Beta Mode's recall and false-positive rate against a keyword baseline and a plain LLM prompt baseline on held-out data.

**Trust and safety**
- R19. The parent's audio is not stored by default; transcripts and verdicts are kept for the child's timeline and can be deleted by the child.
- R20. Users see a plain-language note on what data is processed, where, and for how long.

**Languages and complaints**
- R21. Listening, detection, warnings and the parent's screen support eleven languages: Hindi, English, Telugu, Tamil, Kannada, Malayalam, Marathi, Gujarati, Bengali, Punjabi and Odia.
- R22. A flagged call or message can be turned into a complaint that matches the Chakshu form or the 1909 SMS format. The person submits it themselves, because Chakshu needs their OTP, a CAPTCHA and a declaration and no public API was found.
- R23. Warnings use natural recorded voices where available.

### Acceptance Examples

- AE1. Covers R3, R4, R6, R8. Given a guard session is running, when the caller says (in Hinglish) they are from CBI, there is a case against the parent's Aadhaar, and the parent must stay on video call, then within 10 seconds the guard says "Yeh fraud call ho sakta hai, CBI phone par giraftaar nahi karti" and the child's Telegram receives the alert with those transcript lines and the I4C digital-arrest advisory.
- AE2. Covers R3, R5. Given a genuine call from a relative discussing a family wedding, when no scam cue appears, then no warning fires and the call is untouched.
- AE3. Covers R11, R12. Given a forwarded SMS saying the electricity connection will be cut tonight unless a number is called, when checked, then the verdict is high risk with the matching advisory, and the child is alerted.
- AE4. Covers R13. Given a parent has not consented, when the child tries to schedule a drill, then it is refused and the consent request is shown instead.
- AE5. Covers R14, R15. Given a drill in progress, when the parent starts reading out an OTP, then the voice stops, reveals the drill, explains the red flag, and the child's report card marks "shared OTP".

### Success Criteria

- On the held-out evaluation set, Beta Mode beats both baselines on recall at a false-positive rate of 5% or lower; the README states the numbers plainly with dataset size and caveats.
- A judge can run the live guard end to end in the demo (play a scam script near the guard device, see the warning, get the child alert) with no setup beyond opening a link.
- The 3-minute video shows AWS services running (console or traces) for each step: transcription, detection agent, workflow, alert.
- Someone not on the team understands what to do within 10 seconds of opening the parent or child screen.

### Scope Boundaries

**Deferred for later**
- Merge-call bridge: the parent merges the scam call with a Beta Mode phone number so no second device is needed. Stretch, pending a telephony feasibility spike in planning.
- WhatsApp alerts and SMS alerts in India.

**Outside this product's identity**
- A native mobile app or anything that reads call audio directly on the phone.
- Network-level or automatic call blocking.
- Video-call scams except when the call audio is on speaker near the guard device.

### Dependencies / Assumptions

- Streaming transcription supports Hindi and English with language identification; Hinglish accuracy is unverified and must be tested with real audio early.
- The speech-to-speech drill voice (Nova 2 Sonic) is available in us-east-1, not Mumbai; the drill may run cross-region.
- Public datasets are thin and partly synthetic (largest Hinglish set: 1,580 messages, CC BY 4.0), so team-collected real messages are needed for a credible benchmark.
- Telegram Bot API is free and needs no approval.

<!-- ce-section: work-relationships -->
### How This Work Fits Together

This plan owns the whole Beta Mode product. For building, it splits into four workstreams that meet only at a shared event contract (session events, verdicts, alerts), so each can be built and tested alone. This is the current understanding and planning may refine it.

- Ears (audio in): guard web capture, live transcription stream, forwarded-media intake. Enables Brain.
- Brain (detection): scam-detection agent, advisory knowledge base, evaluation set and benchmark. Depends on Ears for transcripts; can proceed independently against recorded transcripts.
- Family loop (alerts and infra): alert workflow, Telegram and email delivery, child dashboard data, shared AWS infrastructure. Depends on Brain's verdict events; can proceed independently with fake verdicts.
- Parent and drill app (frontend): parent guard screen, child dashboard UI, forward-and-check UI, fire drill experience. Shares the event contract with all three; can proceed independently against mocks.

### Outstanding Questions

**Deferred to Planning**
- Which transcription path gives the best Hinglish latency and accuracy (streaming Transcribe with language identification vs alternatives).
- How the risk score accumulates over a call and where the alert threshold sits.
- Whether the merge-call bridge is feasible (Amazon Connect number availability for India, or an Indian telephony provider streaming audio into AWS).
- Exact AWS service choices per workstream and their cost, to be approved by the user before any resource is created.

### Sources / Research

- Google Scam Detection India rollout (Nov 2025) and Truecaller Family Protection, as closest prior art.
- Hinglish scam dataset (Ridham115, Hugging Face, CC BY 4.0).
- Nova 2 Sonic language and region docs: https://docs.aws.amazon.com/nova/latest/nova2-userguide/using-conversational-speech.html
