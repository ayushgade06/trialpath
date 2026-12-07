// "Show the Cypher": every statement that produced what's on screen, with timing. Same files the CLI runs.
import type { MatchResult } from "../lib/engine";

export function CypherLog({ log, title = "Show the Cypher behind this" }: { log: MatchResult["cypher"]; title?: string }) {
  return (
    <details className="cypher">
      <summary>{title}</summary>
      <p className="hint">These queries ran on the Relate graph inside this browser tab. The command line and the MCP server run the same files from <span className="mono">queries/</span>.</p>
      {log.map((q, i) => (
        <div key={i}>
          <p className="qmeta"><span className="mono">queries/{q.name}.cypher</span> · {q.ms.toFixed(1)} ms · {q.rows} rows</p>
          <pre>{q.query.trim()}</pre>
        </div>
      ))}
    </details>
  );
}
