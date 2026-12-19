/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_DEMO_MODE?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

declare module "plotly.js/dist/plotly-cartesian.min.js" {
  import Plotly from "plotly.js";
  export default Plotly;
}
