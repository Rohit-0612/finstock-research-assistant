// Minimal type shim for the basic-dist build (the official @types package
// targets the full plotly.js). We only use newPlot / purge / Plots.resize.
declare module "plotly.js-basic-dist-min" {
  const Plotly: {
    newPlot(
      el: HTMLElement,
      data: any[],
      layout?: any,
      config?: any,
    ): Promise<HTMLElement>;
    purge(el: HTMLElement): void;
    Plots: { resize(el: HTMLElement): void };
    relayout(el: HTMLElement, layout: any): Promise<HTMLElement>;
  };
  export default Plotly;
}
