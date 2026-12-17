import type { Advisory, Verdict } from "@/lib/contract";
import { CUE } from "@/lib/words";

export function Source({ advisory }: { advisory: Advisory }) {
  return (
    <figure className="space-y-1 border-l-4 border-blue pl-4">
      <blockquote>“{advisory.quote}”</blockquote>
      <figcaption className="text-quiet">
        {advisory.issuer}. <a className="link" href={advisory.url} target="_blank" rel="noreferrer">Read the original</a>
      </figcaption>
    </figure>
  );
}

export function Evidence({ verdict }: { verdict: Verdict }) {
  return (
    <div className="space-y-4">
      {verdict.reason && <p>{verdict.reason}</p>}
      {verdict.flags.length > 0 && (
        <dl className="space-y-2">
          {[...Map.groupBy(verdict.flags, (flag) => flag.quote)].map(([quote, flags]) => (
            <div key={quote}>
              <dt className="text-quiet">{flags.map((flag) => CUE[flag.cue]).join("; ")}</dt>
              <dd><mark>{quote}</mark></dd>
            </div>
          ))}
        </dl>
      )}
      {verdict.advisory && <Source advisory={verdict.advisory} />}
    </div>
  );
}
