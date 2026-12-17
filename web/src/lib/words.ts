import type { CueKind, DrillReport, Lang, ScamKind } from "./contract";
import INDIAN from "./words-indian.json";

export const KIND: Record<ScamKind, string> = {
  digital_arrest: "Fake police or CBI",
  kyc_block: "Account block threat",
  utility_cut: "Electricity cut threat",
  parcel: "Fake parcel or customs",
  credentials: "Asked for OTP or PIN",
  remote_access: "Screen-sharing app",
  sim_block: "SIM block threat",
  family_emergency: "Relative in trouble",
  prize_or_job: "Fake prize, loan or job",
  other: "Suspicious",
};

export const CUE: Record<CueKind, string> = {
  authority: "Claims to be an official",
  accusation: "Says there's a case",
  arrest_threat: "Threatens arrest",
  isolation: "Wants secrecy, or to stay on the line",
  credentials: "Asks for an OTP, PIN or bank details",
  remote_access: "Wants an app installed",
  money: "Asks for money",
  urgency: "Rushes",
  account_block: "Threatens to block an account",
  sim_block: "Threatens to block the SIM",
  utility_cut: "Threatens to cut power",
  parcel: "Parcel trouble",
  prize_or_job: "Too-good offer",
  family_emergency: "Says a relative is in trouble",
  odd_contact: "Unofficial link or number",
  open_link: "Wants you to use their link or number",
  scam_wording: "Worded like known scam messages",
};

export const OUTCOME: Record<DrillReport["outcome"] & string, string> = {
  running: "In progress",
  hung_up: "Hung up on the caller",
  slipped: "Gave in",
  held_out: "Refused every time",
  cancelled: "Stopped early",
};

const HI = {
  caller: "फ़ोन करने वाला",
  ready: "अजीब फ़ोन आया? मुझे सुनाइए।",
  listen: "सुनना शुरू करें",
  listenHelp: "फ़ोन को स्पीकर पर रखिए और इस स्क्रीन के पास लाइए।",
  listening: "मैं सुन रहा हूँ",
  listeningHelp: "आप आराम से बात कीजिए। कुछ गड़बड़ लगी तो बता दूँगा।",
  stop: "बंद करें",
  told: "{name} को बता दिया है",
  telling: "{name} के पेज पर सूचना भेज दी है",
  call: "कॉल",
  message: "मैसेज",
  practice: "अभ्यास",
  messageHelp: "जो मैसेज आया है, उसे यहाँ डालिए।",
  check: "जाँच कीजिए",
  checking: "देख रहा हूँ…",
  picture: "स्क्रीनशॉट या रिकॉर्डिंग चुनें",
  safe: "कोई गड़बड़ नहीं मिली।",
  safeHelp: "फिर भी ओटीपी या पिन किसी को मत बताइए।",
  watch: "पक्का नहीं है। पहले घर वालों से पूछिए।",
  connecting: "जोड़ रहा हूँ…",
  micBlocked: "माइक चालू नहीं हुआ। ब्राउज़र की सेटिंग में माइक की अनुमति दीजिए।",
  lost: "सुनना रुक गया। फिर से शुरू कीजिए।",
  practiceHelp: "एक नक़ली ठग फ़ोन करेगा। यह सिर्फ़ अभ्यास है, कोई असली पैसा या कोड मत डालिए।",
  agree: "हाँ, मुझे अभ्यास करना है",
  disagree: "अभ्यास बंद करें",
  asked: "{name} चाहते हैं कि आप यह अभ्यास करें",
  hangUp: "फ़ोन काट दें",
  send: "जवाब दें",
  typeReply: "यहाँ जवाब लिखिए",
  drillWon: "शाबाश!",
  drillLost: "यह अभ्यास था। यहीं पर ठग जीत जाता।",
  again: "फिर से",
};

const EN: typeof HI = {
  caller: "Caller",
  ready: "Strange call? Let me listen.",
  listen: "Start listening",
  listenHelp: "Put your phone on speaker and keep it near this screen.",
  listening: "I'm listening",
  listeningHelp: "Talk as usual. I'll tell you if something is wrong.",
  stop: "Stop",
  told: "{name} has been told",
  telling: "Alert sent to {name}'s page",
  call: "Call",
  message: "Message",
  practice: "Practise",
  messageHelp: "Paste the message you received.",
  check: "Check it",
  checking: "Looking…",
  picture: "Choose a screenshot or recording",
  safe: "Nothing wrong found.",
  safeHelp: "Still, never tell anyone an OTP or PIN.",
  watch: "Not sure about this one. Ask your family first.",
  connecting: "Connecting…",
  micBlocked: "The microphone didn't start. Allow it in your browser settings.",
  lost: "Listening stopped. Start again.",
  practiceHelp: "A pretend scammer will call. This is only practice, so don't enter a real code.",
  agree: "Yes, I want to practise",
  disagree: "Turn off practice calls",
  asked: "{name} asked you to try this one",
  hangUp: "Hang up",
  send: "Answer",
  typeReply: "Type your answer",
  drillWon: "Well done!",
  drillLost: "This was practice. Here the scammer would have won.",
  again: "Try again",
};

export type Words = typeof HI;

/** Every language a parent can pick, written the way its speakers write it. */
export const LANGUAGES: Record<Lang, string> = {
  hi: "हिन्दी", en: "English", te: "తెలుగు", ta: "தமிழ்", kn: "ಕನ್ನಡ", ml: "മലയാളം",
  mr: "मराठी", gu: "ગુજરાતી", bn: "বাংলা", pa: "ਪੰਜਾਬੀ", or: "ଓଡ଼ିଆ",
};

/** Words nobody has translated yet stay in English. */
export function words(lang: Lang): Words {
  if (lang === "hi") return HI;
  if (lang === "en") return EN;
  return { ...EN, ...(INDIAN[lang] as Partial<Words>) };
}

export const fill = (line: string, name: string) => line.replace("{name}", name);

export function when(iso: string): string {
  return new Intl.DateTimeFormat("en-IN", {
    day: "numeric", month: "short", hour: "numeric", minute: "2-digit",
  }).format(new Date(iso));
}
