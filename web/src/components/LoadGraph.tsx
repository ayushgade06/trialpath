// Load screen visual: a real slice of the trial graph, each node and link drawn once Relate has written it.
import { useEffect, useMemo, useRef, useState } from "react";
import ForceGraph2D, { type ForceGraphMethods } from "react-force-graph-2d";
import type { SampleLink, SampleNode } from "../lib/client";

// Canvas can't read CSS variables: these mirror --pen, --ink, --ink-3 and --rule-strong.
export const KINDS = [
  { label: "Trial", color: "#2742a6", r: 5, name: "trials" },
  { label: "Criterion", color: "#5c6762", r: 2.5, name: "eligibility rules" },
  { label: "Facility", color: "#b6bfb9", r: 2.5, name: "hospitals" },
  { label: "*", color: "#15211d", r: 3.5, name: "diseases, drugs and biomarkers" },
] as const;
const kind = (label: string) => KINDS.find((k) => k.label === label) ?? KINDS[3];
const reduced = typeof matchMedia !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;
const esc = (s: string) => s.replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);

export function LoadGraph({ nodes, links, done }: { nodes: SampleNode[]; links: SampleLink[]; done: number }) {
  const box = useRef<HTMLDivElement>(null);
  const fg = useRef<ForceGraphMethods<any, any>>(undefined);
  const [size, setSize] = useState({ w: 0, h: 0 });
  useEffect(() => {
    const ro = new ResizeObserver(([e]) => setSize({ w: e.contentRect.width, h: e.contentRect.height }));
    ro.observe(box.current!);
    return () => ro.disconnect();
  }, []);
  // Same objects every render so the simulation keeps positions; only the visible subset grows.
  const data = useMemo(() => ({ nodes: nodes.filter((n) => n.at <= done), links: links.filter((l) => l.at <= done) }), [nodes, links, done]);
  useEffect(() => { // keep the growing graph framed
    const t = setTimeout(() => fg.current?.zoomToFit(reduced ? 0 : 600, 48), 250);
    return () => clearTimeout(t);
  }, [data.nodes.length]);

  return (
    <div ref={box} className="load-graph" aria-hidden>
      {size.w > 0 && (
        <ForceGraph2D ref={fg} graphData={data} width={size.w} height={size.h} backgroundColor="rgba(0,0,0,0)"
          nodeId="id" nodeLabel={(n: any) => `<span class="fg-tip">${esc(n.label)} · ${esc(n.name)}</span>`}
          nodeRelSize={1} nodeVal={(n: any) => kind(n.label).r ** 2}
          nodeCanvasObject={(n: any, ctx) => {
            const k = kind(n.label);
            ctx.beginPath(); ctx.arc(n.x, n.y, k.r, 0, 2 * Math.PI);
            ctx.fillStyle = k.color; ctx.fill();
          }}
          linkColor={() => "rgba(21,33,29,0.16)"} linkWidth={0.6}
          d3VelocityDecay={0.35} cooldownTicks={reduced ? 0 : 300} warmupTicks={reduced ? 120 : 0}
          enableZoomInteraction={false} enablePanInteraction={false} />
      )}
    </div>
  );
}
