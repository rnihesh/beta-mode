import Link from "next/link";
import { Shell } from "@/components/Shell";

export default function Page() {
  return (
    <Shell wide>
      <section className="board mt-2 grid gap-10 p-8 sm:p-14 lg:grid-cols-[1.35fr_1fr] lg:items-end">
        <div className="space-y-6">
          <p lang="hi" className="font-sign text-3xl sm:text-4xl">“मैं सीबीआई से बोल रहा हूँ।”</p>
          <h1 className="font-sign text-[clamp(2.5rem,6.2vw,4.75rem)] leading-[1.08]">
            Your parents shouldn't face that call alone
          </h1>
        </div>
        <div className="space-y-5">
          <p className="text-xl">
            Beta Mode listens beside the phone. When a caller follows a scam script, it warns your parent out loud and tells you within seconds.
          </p>
          <div className="flex flex-wrap gap-3">
            <Link href="/try" className="btn min-h-14 bg-black px-7 text-xl text-white">Play a scam call</Link>
            <Link href="/start" className="btn min-h-14 border-2 border-black px-6 text-xl">Set up my family</Link>
          </div>
        </div>
      </section>

      <div className="grid gap-12 pt-16 lg:grid-cols-[1fr_1.4fr]">
        <h2 className="font-sign text-3xl">What happens during a call</h2>
        <ol className="list-decimal space-y-5 pl-6 text-lg marker:font-bold">
          <li>Your parent puts the call on speaker, next to any old phone, tablet or laptop with Beta Mode open.</li>
          <li>It writes down what is said, in eleven Indian languages or a mix of them, and looks for the script: a fake officer, a threat, secrecy, an OTP, money.</li>
          <li>When the script shows, the screen turns red and a calm voice says what to do. The call itself is never touched.</li>
          <li>You get an alert with the caller's exact words, the official advisory that matches, and a button to call home. If you want to report it, the complaint is already written.</li>
        </ol>
      </div>

      <div className="grid gap-12 pt-16 lg:grid-cols-[1fr_1.4fr]">
        <h2 className="font-sign text-3xl">Why a second device</h2>
        <p className="max-w-[65ch] text-lg">
          Android and iPhones don't let apps hear a phone call. Listening from beside the phone works with every handset, including a keypad phone, and your parent has nothing to install.
        </p>
      </div>

      <div className="grid gap-12 pt-16 lg:grid-cols-[1fr_1.4fr]">
        <h2 className="font-sign text-3xl">Also in Beta Mode</h2>
        <div className="max-w-[65ch] space-y-4 text-lg">
          <p><strong>Check a message.</strong> Paste a suspicious SMS or WhatsApp message and see what's wrong with it.</p>
          <p><strong>Practise.</strong> A pretend scammer calls your parent, if they agreed to it. They learn in two minutes, and you see how it went.</p>
        </div>
      </div>

      <p className="mt-16 border-t border-line pt-6 text-lg">
        Already lost money? Call <a className="link font-bold" href="tel:1930">1930</a> now, or report it at{" "}
        <a className="link" href="https://cybercrime.gov.in" rel="noreferrer">cybercrime.gov.in</a>.
      </p>
    </Shell>
  );
}
