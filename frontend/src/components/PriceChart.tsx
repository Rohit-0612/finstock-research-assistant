/**
 * Plotly chart canvas. Hydrates a Python-generated figure spec.
 *
 * The figure JSON is built server-side by `src/tools/charts.py` so that
 * pandas + pandas-ta-classic compute on the same OHLCV history already
 * fetched for indicators. The frontend only owns layout and interaction —
 * no chart-shape logic lives here.
 *
 * On window resize we ask Plotly to recompute its layout. On unmount we
 * purge to release the underlying WebGL/canvas context.
 */
import { useEffect, useRef } from "react";
import Plotly from "plotly.js-basic-dist-min";
import { motion } from "framer-motion";
import type { ChartSpec } from "../types";

interface PriceChartProps {
  chart: ChartSpec;
}

export function PriceChart({ chart }: PriceChartProps) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;

    Plotly.newPlot(el, chart.spec.data, chart.spec.layout, {
      responsive: true,
      displayModeBar: false,
      // Disable the embed logo. Editorial; no chartjunk.
      displaylogo: false,
      // Plotly's default scroll-zoom hijacks page scroll, which is jarring
      // inside a long-form brief. Turn it off; double-click still resets.
      scrollZoom: false,
    });

    const onResize = () => Plotly.Plots.resize(el);
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      Plotly.purge(el);
    };
  }, [chart]);

  return (
    <motion.div
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: "easeOut" }}
    >
      <div ref={ref} className="w-full" />
    </motion.div>
  );
}


interface ChartPanelProps {
  charts: ChartSpec[];
}

export function ChartPanel({ charts }: ChartPanelProps) {
  if (!charts || charts.length === 0) return null;
  return (
    <section className="space-y-6">
      <div className="label">Charts</div>
      <div className="space-y-8">
        {charts.map((c, i) => (
          <PriceChart key={`${c.kind}-${i}`} chart={c} />
        ))}
      </div>
    </section>
  );
}
