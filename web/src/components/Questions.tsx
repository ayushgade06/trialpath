// "Ask next": the missing facts ranked by how many undecided trials each answer would settle.
import type { Profile, Question } from "../lib/engine";
import { QUESTIONS, nf } from "../lib/vocab";

export function Questions({ questions, profile, onAnswer, change }: {
  questions: Question[]; profile: Profile; onAnswer: (p: Profile, concept: string, label: string) => void; change: string | null;
}) {
  const asked = questions.filter((q) => QUESTIONS[q.concept]);
  return (
    <div className="rail-inner">
      <div>
        <h2>Ask the oncologist</h2>
        <p className="hint">Facts this profile is missing, ranked by how many undecided trials each one settles. Pick an answer to see what changes.</p>
      </div>
      {change && <p className="change" role="status" aria-live="polite">{change}</p>}
      {asked.length === 0 && <p className="hint">Nothing left to ask: every nearby trial is decided by what the profile already says, or depends on criteria written as free text.</p>}
      {asked.map((q) => {
        const spec = QUESTIONS[q.concept];
        return (
          <section className="q" key={q.concept} aria-label={spec.ask}>
            <div className="q-head"><strong>{spec.ask}</strong><span className="q-n">{nf(q.decides)} trials</span></div>
            <p>{spec.why}</p>
            <div className="seg" role="group" aria-label={`Answer: ${spec.ask}`}>
              {spec.answers.map((a) => (
                <button key={a.label} type="button" aria-pressed={false} onClick={() => onAnswer(a.apply(profile), q.concept, a.label)}>{a.label}</button>
              ))}
            </div>
          </section>
        );
      })}
    </div>
  );
}
