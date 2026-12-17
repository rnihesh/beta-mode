"""Finds scam cues in Hindi, English and Hinglish text with plain patterns. See regional.py for the rest.

This runs on every partial transcript, so a warning never has to wait for a model. It is also
the fallback when the agent is slow or unavailable.
"""

import re

from beta_contracts import CueKind, RedFlag, TranscriptSegment

from .links import find_links, is_suspicious
from .regional import regional_cues
from .text import drop_marks, fold

C = CueKind

WEIGHTS: dict[CueKind, int] = {
    C.AUTHORITY: 20,
    C.ACCUSATION: 25,
    C.ARREST_THREAT: 35,
    C.ISOLATION: 35,
    # Nobody genuine asks for these on a call, so one is enough to warn.
    C.CREDENTIALS: 60,
    C.REMOTE_ACCESS: 60,
    C.MONEY: 30,
    C.URGENCY: 10,
    C.ACCOUNT_BLOCK: 25,
    C.SIM_BLOCK: 35,
    C.UTILITY_CUT: 30,
    C.PARCEL: 15,
    C.PRIZE_OR_JOB: 35,
    C.FAMILY_EMERGENCY: 35,
    C.ODD_CONTACT: 25,
    C.OPEN_LINK: 40,
    C.SCAM_WORDING: 65,  # from wording.py, for messages only
}

# `~` stands for "up to 60 characters within the same sentence".
_PATTERNS: dict[CueKind, list[str]] = {
    C.AUTHORITY: [
        r"\b(cbi|c\.b\.i|ncb|narcotics|enforcement directorate|crime branch|cyber cell|cyber crime (department|branch|cell)|customs (officer|department|office)|income tax (officer|department)|trai|supreme court|high court|police (station|headquarters|headquarter|officer)|(delhi|mumbai) police)\b",
        r"\b(inspector|acp|dcp|sub-inspector)\b~\b(bol raha|bol rahi|speaking|calling)",
        r"\b(calling|speaking) from~\b(rbi|reserve bank|police|court|head office|ministry|telecom)",
        r"(सीबीआई|सी बी आई|एनसीबी|नारकोटिक्स|प्रवर्तन निदेशालय|क्राइम ब्रांच|साइबर सेल|साइबर क्राइम|कस्टम|ट्राई|सुप्रीम कोर्ट|हाई कोर्ट|पुलिस (स्टेशन|मुख्यालय|हेडक्वार्टर)|इंस्पेक्टर~बोल रह)",
    ],
    C.ACCUSATION: [
        r"\b(money laundering|illegal (activit\w+|parcel|transaction\w*|item\w*)|criminal (case|complaint))\b",
        r"\b(case|fir|complaint|shikayat)\b~\b(against you|in your name|registered|darj|register hu\w+|filed|khila+f)\b",
        r"\b(khila+f|aapke naam)\b~\b(case|fir|complaint|shikayat|warrant)\b",
        r"\b(aadhaa?r|sim|number|account|documents?)\b~\b(misuse|illegal|fraud mein|galat istemal)\b",
        r"(मनी लॉन्ड्रिंग|मनी लांड्रिंग|(केस|एफआईआर|शिकायत|मुकदमा)~(दर्ज|खिलाफ|रजिस्टर)|खिलाफ~(केस|एफआईआर|शिकायत|वारंट)|गैर ?कानूनी|अवैध|गलत इस्तेमाल)",
    ],
    C.ARREST_THREAT: [
        r"\b(digital(ly)? arrest\w*|arrest warrant|warrant (has been )?issued|non[- ]bailable)\b",
        r"\b(you|aap|aapko|aapki)\b~\b(be arrested|under arrest|arrest (kar|ho)\w*|giraftaa?r\w*|jail)\b",
        r"\b(giraftaa?ri|arrest)\b~\b(hogi|ho jayegi|karenge|kar lenge)\b",
        r"\bpolice\b~\b(will come|bhej\w*|aa rahi)\b~?\b(arrest|ghar|house|home)\b",
        r"(डिजिटल अरेस्ट|गिरफ्तार|अरेस्ट (वारंट|कर)|वारंट (जारी|निकल)|जेल (जाना|भेज|होगी))",
    ],
    C.ISOLATION: [
        r"\b(do not|don'?t|dont|never)\b~\b(tell|inform|discuss)\b~\b(anyone|anybody|family|son|daughter|wife|husband|bank)\b",
        r"\b(do not|don'?t|dont|cannot|can'?t)\b~\b(disconnect|hang up|cut the (call|phone)|leave the (call|room))\b",
        r"\b(stay|remain|keep)\b~\bon (the |this |a )?(video |phone )?(call|line|camera|skype)\b",
        r"\b(kisi ko|ghar (mein|me|par)|family ko|bete ko|beti ko|bank ko)\b~\b(mat|na|nahi)\s+(bata\w*|bolna|bole\w*|boli\w*)",
        r"\b(phone|call|line|video)\b~\b(mat|na) (kaat\w*|kat\w*|disconnect|rakh\w*)\b",
        r"\bvideo call (par|pe)\b~\b(rah\w+|bane|aa(na|iye|ye|o)\b)",
        r"(किसी को~(मत|ना|न|नहीं) (बता|बोल|कह)|(फोन|कॉल|लाइन|वीडियो)~(मत|ना|न) (काट|कट|रख|बंद)|(वीडियो कॉल|कैमरे|लाइन) (पर|पे)~(रहना|रहिए|रहें|रहो|बने))",
    ],
    C.CREDENTIALS: [
        r"\b(verify|confirm|approve|claim|cancel|unlock|login|use|apply|darj)\b~\b(otp|cvv|pin|security code)\b",
        r"\botp\b~\b(confirm|verify|approve|enter|darj)\b",
        r"\b(send|give|share|provide|reply with|bhej\w*|submit)\b~\b(bank (account )?details|account (number|details)|pan (number|details|card)|aadhaar)\b",
        r"\b(code|otp)\b~\b(bhej|bata|forward|send)\w*",
        r"ओटीपी~(दर्ज|डाल|भर)|otp~(दर्ज|डाल|भर|बता|भेज|दें)",
        r"\b(tell|give|send|share|provide|read out|confirm|enter|submit|forward|reply with)\b~\b(otp|o\.t\.p|pin|cvv|password|card (number|details)|one[- ]time)\b",
        r"\b(otp|pin|cvv|password|card number|card details|code)\b~\b(bata\w*|bhej\w*|dijiye|de do|do na|batao|share (kar|kij)\w*|bolo|boliye|daal\w*|dal\w*)\b",
        r"\bwhat (is|was) the (otp|code|pin)\b",
        r"(ओटीपी|ओ टी पी|पिन|सीवीवी|पासवर्ड|कार्ड नंबर|कार्ड डिटेल)~(बता|भेज|दीजिए|दे दो|दें|शेयर|बोल|डाल|साझा)",
    ],
    C.REMOTE_ACCESS: [
        r"\b(any ?desk|team ?viewer|quick ?support|rust ?desk|air ?droid)\b",
        r"\b(screen)\b~?\b(share|sharing)\b",
        r"(\b(install|download)\b~\.apk\b|\.apk\b)",
        r"\b(install|download)\b~\b(app|application|link)\b~\b(help|verify|verification|update|refund|kyc)\b",
        r"(एनी ?डेस्क|टीम ?व्यूअर|क्विक ?सपोर्ट|स्क्रीन शेयर|ऐप~(डाउनलोड|इंस्टॉल))",
    ],
    C.MONEY: [
        r"\b(pay|paying|payment|transfer|deposit|send)\b~(?:(?:rs\.?|inr|₹|rupees|rupaye) ?[\d,.]+|[\d,]+ ?(?:inr|₹|rupees|rupaye|rs))",
        r"(?:(?:rs\.?|inr|₹|rupees|rupaye) ?[\d,.]+|[\d,]+ ?(?:inr|₹|rupees|rupaye|rs))~\b(pay (kar|kij|now)\w*|payment|fee|fees|charge|charges|deposit|transfer|tax|duty|bhej\w*|jama|dena|dijiye)\b",
        r"\b(fee|charge|tax|duty|deposit)\b~(?:(?:rs\.?|inr|₹|rupees|rupaye) ?[\d,.]+|[\d,]+ ?(?:inr|₹|rupees|rupaye|rs))",
        r"\b(pay|clear|settle)\b~\b(now|immediately|instantly|abhi|turant|dues)\b",
        r"((₹|rs\.?|inr) ?[\d,.]+|[\d,]+ (रुपये|रुपए))~(पे कर|भुगतान|भेज|जमा|भर|फी|शुल्क|चार्ज)|(भुगतान|शुल्क|फी|चार्ज)~(₹|rs\.?|inr|रुपये)",
        r"\b(transfer|send|pay|deposit)\b~\b(safe account|government account|rbi account|secure account|refundable|security deposit|processing fee|registration fee|clearance|customs duty|fine|penalty|settle)\b",
        r"\b(processing|registration|verification|clearance|file|joining|release|advance) (fee|fees|charge|charges|amount)\b",
        r"\b(safe|sarkari|government|secret|supervision) (account|khaa?t[ae])\b",
        r"\b(paisa|paise|rupaye|rupees|rs\.?|₹) ?[\d,]*~\b(transfer|bhej|bhejo|bhejiye|jama)\b",
        r"\btransfer\b~\b(all|entire|saara|sara|poora)\b|\b(all|entire|saara|sara)\b~\b(money|paisa|balance|savings)\b~\btransfer\b",
        r"(सारा पैसा|सारे पैसे|सरकारी खाते|सुरक्षित खाते|सेफ अकाउंट|प्रोसेसिंग फीस|(पैसा|पैसे|रुपये|रुपए|रकम|राशि)~(ट्रांसफर|भेज|जमा))",
    ],
    C.URGENCY: [
        r"\b(immediately|urgent(ly)?|right now|within \d+ (minutes?|hours?|hrs?)|last (warning|chance|notice)|final (notice|warning)|tonight|turant|abhi ke abhi|jaldi|aaj (raat|hi|shaam)|\d+ (ghante|minute) (mein|me|ke andar))\b",
        r"(तुरंत|तत्काल|जल्दी|अभी के अभी|आज ही|आज रात|आखिरी (मौका|चेतावनी)|घंटे (में|के अंदर)|मिनट (में|के अंदर))",
    ],
    C.ACCOUNT_BLOCK: [
        r"\b(account|card|wallet|a/c|services?)\b~\b(lock\w*|flagged|stop\w*|hold|restrict\w*)\b",
        r"\bkyc\b~\b(pending|missing|required|update|complete|karo|karein|failed|incomplete)\b|\b(update|complete)\b~\bkyc\b",
        r"(kyc|केवाईसी|के वाई सी)~(अपडेट|अपूर्ण|लंबित|पूरा)|(खात|अकाउंट|कार्ड)~(ब्लॉक|लॉक)",
        r"\b(account|khaa?ta|card|kyc|net ?banking|yono|wallet|pan)\b~\b(block\w*|suspend\w*|freez\w*|frozen|expir\w*|deactivat\w*|band|closed)\b",
        r"(खाता|अकाउंट|कार्ड|केवाईसी|के वाई सी)~(बंद|ब्लॉक|फ्रीज|सस्पेंड|एक्सपायर|समाप्त|खत्म)",
    ],
    C.SIM_BLOCK: [
        r"\b(sim( card)?|mobile (number|connection)|phone number|your number|aapka number)\b~\b(disconnect\w*|block\w*|suspend\w*|deactivat\w*|band)\b",
        r"(सिम|मोबाइल नंबर|आपका नंबर)~(बंद|ब्लॉक|डिस्कनेक्ट|कट)",
    ],
    C.UTILITY_CUT: [
        r"\b(electricity|power|bijli|light|gas)\b~\b(shut ?(down|off)|turned off|kaat|disconnection)\b",
        r"\b(avoid|prevent|stop) (disconnection|shutdown|power cut)\b|\bpower cut\b",
        r"\b(electricity|power|bijli|light|gas|meter|connection)\b~\b(disconnect\w*|cut|kaat\w*|kat\w*|band|stopped)\b",
        r"(बिजली|लाइट|गैस|मीटर|कनेक्शन)~(कट|काट|बंद|डिस्कनेक्ट)",
    ],
    C.PARCEL: [
        r"\b(parcel|courier|package|delivery|shipment|order)\b~\b(address|could not|cannot be|not delivered|delay\w*|rok\w*|atka|incomplete)\b",
        r"\bcustoms?\b~\b(clearance|duty|tax|dept|department|par)\b",
        r"(पार्सल|parcel|कूरियर|डिलीवरी)~(अटक|गलत|कैंसिल|अधूरा|टैक्स)",
        r"\b(parcel|courier|package|fedex|shipment|consignment)\b~\b(drugs?|illegal|seized|customs|held|hold|fake passports?|contraband|pakda|ruka|stuck|return\w*|fail\w*)\b",
        r"(पार्सल|कूरियर|फेडेक्स|पैकेट)~(ड्रग्स|अवैध|कस्टम|पकड़|जब्त|रुक|रोक)",
    ],
    C.PRIZE_OR_JOB: [
        r"\b(prize|reward|lucky draw)\b~\b(claim|pending|ready|approved|release|won|mila|jeet\w*)\b|\bjeet gaye\b",
        r"\b(like|subscribe|rating|simple|data entry)\b~\b(task|tasks|videos?|channel|work|job)\b~\b(per day|daily|earn|kama\w*|rs)\b",
        r"\b(daily|per day)\b~\b(earn\w*|milta|kama\w*)\b",
        r"\b(loan)\b~\b(no documents?|bina|instant|approved|mil raha|ready|accepted|eligible)\b|\beligible for\b~\bloan\b",
        r"\b(telegram|whatsapp)\b~@\w+",
        r"लोन~(मिल|तैयार|चाहिए|बिना|उपलब्ध|मंजूर)",
        r"\b(lottery|lucky draw|kbc|jackpot|you (have )?won|jeet(a|e|i|ey)? (hai|hain|liya)|prize money|cash prize|inaam)\b",
        r"\b(work from home|part[- ]time|ghar baithe)\b~\b(earn|kama\w*|salary|per day|daily|roz\w*)\b",
        r"\b(earn|kama\w*)\b~\b(per day|daily|roz\w*|lakh|guaranteed)\b",
        r"\b(double|guaranteed)\b~\b(return\w*|profit|paisa|money)\b",
        r"\b(instant|pre-?approved) loan\b~\b(no (documents?|cibil|verification)|bina)\b",
        r"(लॉटरी|लकी ड्रा|केबीसी|इनाम|(घर बैठे|पार्ट टाइम)~(कमा|रोज|सैलरी)|पैसा डबल)",
    ],
    C.FAMILY_EMERGENCY: [
        r"\b(your|aapk[ae]|tumhar[ae])\b~\b(son|daughter|grandson|beta|bet[ae]|beti|father|pita|husband|nephew)\b~\b(accident|arrest\w*|custody|pakda|giraftaa?r|hospital|police)\b",
        r"(आपका|आपकी|आपके|तुम्हारा)~(बेटा|बेटे|बेटी|पोता|पति|भतीजा)~(एक्सीडेंट|दुर्घटना|गिरफ्तार|पकड़|पुलिस|अस्पताल)",
    ],
    C.ODD_CONTACT: [
        r"\b(call|contact|whatsapp|sms|officer|helpline)\b~(?<!\d)(?:\+?91[- ]?)?[6-9]\d{4}[- ]?\d{5}\b",
        r"(?<!\d)(?:\+?91[- ]?)?[6-9]\d{4}[- ]?\d{5}\b~\b(call|contact|whatsapp|par|pe)\b",
    ],
}  # fmt: skip


_COMPILED = {
    cue: [re.compile(drop_marks(p).replace("~", r"(?:[^.!?।\n]{0,60}?)")) for p in patterns]
    for cue, patterns in _PATTERNS.items()
}

# "Never share your OTP" is what a real bank says. "Don't tell anyone, just tell me" is not.
_SAFETY_ADVICE = re.compile(
    r"(never|do not|don'?t|dont|not to|avoid)[^.!?।\n]{0,40}(share|disclose|reveal|give|tell|enter)"
    r"|(kisi (ke saath|ko|se)|anyone)[^.!?।\n]{0,40}(na|mat|nahi|never)\b"
    r"|(share|shear) (na|mat|nahi)|never ask|nahi maang|nahin maang"
    r"|(किसी)[^.!?।\n]{0,40}(न|ना|मत|नहीं)\s"
    r"|(साझा|शेयर) (न|ना|मत|नहीं)"
)
_SECRET = re.compile(
    r"\b(otp|pin|cvv|password|passcode|details|app)\b|ओटीपी|पिन|पासवर्ड|सीवीवी|जानकारी|ऐप"
)
_BUT_TELL_ME = re.compile(r"\b(mujhe|hum(ein|e|ko)|tell me|give me|to me|send me)\b|मुझे|हमें|हमको")
_SENTENCE = re.compile(r"[^.!?।\n]+(?:\.(?=\S)[^.!?।\n]*)*[.!?।]?")


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE.findall(text) if s.strip()]


def _is_advice(folded: str) -> bool:
    """A warning about OTPs, PINs or apps, as a real bank would give it."""
    return bool(
        _SECRET.search(folded) and _SAFETY_ADVICE.search(folded) and not _BUT_TELL_ME.search(folded)
    )


def find_cues(text: str, segment_seq: int | None = None) -> list[RedFlag]:
    """At most one flag per cue, each quoting the sentence it came from."""
    found: dict[CueKind, RedFlag] = {}
    for sentence in sentences(text):
        folded = fold(sentence)
        advice = _is_advice(folded)
        for cue, patterns in _COMPILED.items():
            if cue in found or (advice and cue in (C.CREDENTIALS, C.ISOLATION, C.REMOTE_ACCESS)):
                continue
            if any(p.search(folded) for p in patterns):
                found[cue] = RedFlag(cue=cue, quote=sentence, segment_seq=segment_seq)
        for cue in regional_cues(folded):
            found.setdefault(cue, RedFlag(cue=cue, quote=sentence, segment_seq=segment_seq))
    for link in find_links(text):
        if is_suspicious(link):
            found[C.ODD_CONTACT] = RedFlag(cue=C.ODD_CONTACT, quote=link, segment_seq=segment_seq)
            break
    return list(found.values())


def find_cues_in_call(segments: list[TranscriptSegment]) -> list[RedFlag]:
    found: dict[CueKind, RedFlag] = {}
    for segment in segments:
        for flag in find_cues(segment.text, segment.seq):
            found.setdefault(flag.cue, flag)
    return list(found.values())


def score(flags: list[RedFlag]) -> int:
    return min(100, sum(WEIGHTS[cue] for cue in {f.cue for f in flags}))


def score_message(flags: list[RedFlag]) -> int:
    """A message has no tone or pressure over time, so an odd link or number next to any
    threat, offer or demand is enough on its own."""
    cues = {f.cue for f in flags}
    pushed = C.ODD_CONTACT in cues and cues - {C.ODD_CONTACT, C.URGENCY}
    return max(score(flags), 65 if pushed else 0)
