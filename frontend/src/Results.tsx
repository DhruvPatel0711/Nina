// What was measured in stage 3. The numbers come from eval/results/stage3/summary.json, written by eval/report.py.
type Interval = { mean: number; low: number; high: number; papers: number; questions: number }
type Gain = Interval & { keep: boolean; better: number; worse: number }
export type Summary = {
  questions: number; papers: number
  search: { run: string; label: string; against: string | null; 'section@5': Interval; seconds: number; gain: { 'section@5': Gain } | null; decision: string; why: string }[]
  control: { gold_of_another_paper: number; sham: { trials: number; wrongly_kept: number } }
  answers: { model: string; used?: boolean; summary: { [k in 'answered_but_should_refuse' | 'refused_but_should_answer' | 'refused_with_gold_section_read']: Interval | null } & { seconds_median: number } }[]
  test: { questions: number; papers: number; passed: boolean; search: { run: string; label: string; 'section@5': Interval; seconds: number }[]; answers: Summary['answers'][number] } | null
  limits: string[]
}
const pct = (v: number) => `${(v * 100).toFixed(1)}%`
const points = (v: number) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v * 100).toFixed(1)}`

/** A dot for the measured value and a line for the interval, on one scale for the whole column. */
function Range({ value, from }: { value: Interval; from: number }) {
  const at = (v: number) => `${((v - from) / (1 - from)) * 100}%`
  return <span className="range" aria-hidden="true" title={`${pct(value.low)} to ${pct(value.high)}`}><i style={{ left: at(value.low), right: `calc(100% - ${at(value.high)})` }} /><b style={{ left: at(value.mean) }} /></span>
}
const Rate = ({ v }: { v?: Interval | null }) => v ? <td><b>{pct(v.mean)}</b><small>{pct(v.low)} to {pct(v.high)}<br />{v.questions} questions</small></td> : <td>–</td>

export function Results({ data }: { data: Summary }) {
  const from = Math.floor(Math.min(...data.search.map((r) => r['section@5'].low)) * 20) / 20
  const label = (run: string) => data.search.find((r) => r.run === run)?.label.toLowerCase() ?? run
  return (
    <div className="results">
      <section>
        <h2>Finding the right section</h2>
        <p>{data.questions} questions about {data.papers} papers, always searching all 110. A step counts only if it puts the right section among the five passages Nina reads.</p>
        <p className="key" id="search-key">The line shows the 95% interval, drawn by picking papers at random. The scale runs from {pct(from)} to 100%.</p>
        <div className="trace-scroll" tabIndex={0} role="region" aria-label="Search results">
          <table aria-describedby="search-key">
            <thead><tr><th scope="col">Technique</th><th scope="col">Found in the first five</th><th scope="col">Change, in points</th><th scope="col">Time</th></tr></thead>
            <tbody>{data.search.map((r) => {
              const g = r.gain?.['section@5']
              return <tr key={r.run}>
                <th scope="row"><b>{r.label}</b><small><strong data-kept={r.decision === 'kept' || undefined}>{r.decision}</strong> {r.why}</small></th>
                <td><b>{pct(r['section@5'].mean)}</b><Range value={r['section@5']} from={from} /><small className="sr-only">{pct(r['section@5'].low)} to {pct(r['section@5'].high)}</small></td>
                <td>{g ? <><b>{points(g.mean)}</b><small>{points(g.low)} to {points(g.high)}<br />against {label(r.against!)}</small></> : <small>the starting point</small>}</td>
                <td>{r.seconds < 1 ? `${Math.round(r.seconds * 1000)} ms` : `${r.seconds.toFixed(1)} s`}</td>
              </tr>
            })}</tbody>
          </table>
        </div>
        <p>Two checks that had to fail: scored against another paper’s questions, the same search found {pct(data.control.gold_of_another_paper)}. With the two sides swapped at random, {data.control.sham.wrongly_kept} of {data.control.sham.trials} trials looked like a gain; chance allows about 5.</p>
      </section>
      {data.answers.length > 0 && <section>
        <h2>Answering, and knowing when not to</h2>
        <p>Half of these questions are about papers that were left out, so the right reply is a refusal.</p>
        <p className="key" id="answer-key">Two mistakes, for each model. Lower is better in both.</p>
        <div className="trace-scroll" tabIndex={0} role="region" aria-label="Answer results">
          <table aria-describedby="answer-key">
            <thead><tr><th scope="col">Model</th><th scope="col">Answered, should refuse</th><th scope="col">No answer, should answer</th><th scope="col">Refused with the right section read</th><th scope="col">Time</th></tr></thead>
            <tbody>{data.answers.map((a) => <tr key={a.model}><th scope="row"><b>{a.model}{a.used && ' (used in the app)'}</b></th><Rate v={a.summary.answered_but_should_refuse} /><Rate v={a.summary.refused_but_should_answer} /><Rate v={a.summary.refused_with_gold_section_read} /><td>{a.summary.seconds_median.toFixed(1)} s</td></tr>)}</tbody>
          </table>
        </div>
      </section>}
      {data.test && <section>
        <h2>The one test run</h2>
        <p>{data.test.questions} questions about {data.test.papers} other papers, opened once after every choice was made. {data.test.passed ? 'Every check passed.' : 'One check failed: with the first embedding model, meaning and words together found no more than words alone. The rule said to drop meaning search. It was kept as a recorded exception, because the search used in the app found somewhat more than words alone, though that lead is not certain.'}</p>
        <div className="trace-scroll" tabIndex={0} role="region" aria-label="Test results">
          <table>
            <thead><tr><th scope="col">Technique</th><th scope="col">Found in the first five</th><th scope="col">Time</th></tr></thead>
            <tbody>{data.test.search.map((r) => <tr key={r.run}><th scope="row"><b>{r.label}</b></th><Rate v={r['section@5']} /><td>{Math.round(r.seconds * 1000)} ms</td></tr>)}</tbody>
          </table>
        </div>
        <p>{data.test.answers.model}, the model used at that time, answered {pct(data.test.answers.summary.answered_but_should_refuse!.mean)} of the questions it should refuse, and refused {pct(data.test.answers.summary.refused_but_should_answer!.mean)} of those it should answer, with 50 questions of each kind.</p>
      </section>}
      <section><h2>What these numbers do not show</h2><ul>{data.limits.map((l) => <li key={l}>{l}</li>)}</ul></section>
    </div>
  )
}
