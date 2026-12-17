import type { Metadata } from "next";
import { Shell } from "@/components/Shell";

export const metadata: Metadata = { title: "Privacy" };

export default function Page() {
  return (
    <Shell>
      <h1 className="pt-4 font-sign text-4xl">What we keep</h1>
      <div className="mt-6 max-w-[65ch] space-y-5 text-lg">
        <p><strong>Sound is never saved.</strong> It is turned into text as it arrives and then dropped.</p>
        <p><strong>Text is kept for 30 days</strong> so you can look back at a call or message. You can delete one item, or everything, from your family page at any time.</p>
        <p><strong>Practice answers</strong> are saved with every digit removed, in case someone types a real PIN.</p>
        <p><strong>Where it's processed.</strong> Sound goes to a speech service, either Sarvam in India or Amazon Transcribe in Mumbai, and comes back as text. The text is read by Sarvam's model, or by Claude on Amazon Bedrock, kept to the Mumbai and Hyderabad regions. If you connect Telegram, alerts pass through Telegram.</p>
        <p><strong>Complaints</strong> are prepared here but filed by you. We never send anything to a government portal ourselves.</p>
        <p><strong>Everyone on the call is heard,</strong> including the caller. Only listen to calls your parent wants help with.</p>
        <p><strong>It can be wrong.</strong> A quiet screen doesn't prove a caller is honest. Never share an OTP or PIN, and call 1930 if money is gone.</p>
      </div>
    </Shell>
  );
}
