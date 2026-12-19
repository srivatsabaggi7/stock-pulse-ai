import type {
  CovariateOverrides,
  DarkStoreHealth,
  DraftPOItem,
  ForecastQuantileSeries,
  HealthStatus,
  HITLResumeItem,
  IncidentEvidence,
  PurchaseOrderRecord,
  ReplenishmentDecision,
  RunStartResponse,
  RunStateResponse,
  SKUMetricRow,
  SLARisk,
  SSEEventPayload,
  WeatherSnapshot,
} from "../types/stockpulse";

interface StoreSeed {
  store_id: string;
  name: string;
  zone: string;
  latitude: number;
  longitude: number;
  cold_storage_capacity: number;
  demand_multiplier: number;
}

interface SKUSeed {
  sku_id: string;
  name: string;
  category: string;
  shelf_life_hours: number;
  unit_cost_inr: number;
  selling_price_inr: number;
  stockout_penalty_inr: number;
  vendor_id: string;
  vendor_name: string;
  mean_lead_time_hrs: number;
  lead_time_std_hrs: number;
  min_order_qty: number;
  reliability_score: number;
  base_hourly_velocity: number;
  rain_elasticity: number;
  match_elasticity: number;
}

const STORES: StoreSeed[] = [
  {
    store_id: "BLR-KRM-01",
    name: "Koramangala 4th Block",
    zone: "South-East Bengaluru",
    latitude: 12.9352,
    longitude: 77.6245,
    cold_storage_capacity: 2400,
    demand_multiplier: 1.25,
  },
  {
    store_id: "BLR-IND-02",
    name: "Indiranagar 100ft Rd",
    zone: "East-Central Bengaluru",
    latitude: 12.9784,
    longitude: 77.6408,
    cold_storage_capacity: 2100,
    demand_multiplier: 1.15,
  },
  {
    store_id: "BLR-WFD-03",
    name: "Whitefield ITPL",
    zone: "East Tech Corridor",
    latitude: 12.9698,
    longitude: 77.75,
    cold_storage_capacity: 2800,
    demand_multiplier: 1.1,
  },
  {
    store_id: "BLR-HSR-04",
    name: "HSR Layout Sector 2",
    zone: "South Bengaluru",
    latitude: 12.9121,
    longitude: 77.6446,
    cold_storage_capacity: 1950,
    demand_multiplier: 1.0,
  },
];

const SKUS: SKUSeed[] = [
  {
    sku_id: "SKU-MILK-500",
    name: "Nandini Blue Toned Milk 500ml",
    category: "Chilled Dairy",
    shelf_life_hours: 36,
    unit_cost_inr: 23,
    selling_price_inr: 26,
    stockout_penalty_inr: 18,
    vendor_id: "VND-NANDINI",
    vendor_name: "Nandini Cold-Chain Express",
    mean_lead_time_hrs: 4.5,
    lead_time_std_hrs: 1.1,
    min_order_qty: 40,
    reliability_score: 0.96,
    base_hourly_velocity: 28,
    rain_elasticity: 0.28,
    match_elasticity: 0.08,
  },
  {
    sku_id: "SKU-CURD-400",
    name: "Milky Mist Farm Fresh Curd 400g",
    category: "Chilled Dairy",
    shelf_life_hours: 48,
    unit_cost_inr: 36,
    selling_price_inr: 45,
    stockout_penalty_inr: 24,
    vendor_id: "VND-NANDINI",
    vendor_name: "Nandini Cold-Chain Express",
    mean_lead_time_hrs: 4.5,
    lead_time_std_hrs: 1.1,
    min_order_qty: 40,
    reliability_score: 0.96,
    base_hourly_velocity: 16,
    rain_elasticity: 0.15,
    match_elasticity: 0.1,
  },
  {
    sku_id: "SKU-BREAD-BR",
    name: "Modern Multigrain Sandwich Bread",
    category: "Fresh Bakery",
    shelf_life_hours: 42,
    unit_cost_inr: 44,
    selling_price_inr: 55,
    stockout_penalty_inr: 28,
    vendor_id: "VND-NILGIRIS",
    vendor_name: "Nilgiris Fresh Logistics",
    mean_lead_time_hrs: 6.0,
    lead_time_std_hrs: 1.8,
    min_order_qty: 30,
    reliability_score: 0.91,
    base_hourly_velocity: 14,
    rain_elasticity: 0.34,
    match_elasticity: 0.12,
  },
  {
    sku_id: "SKU-AVOCADO-2",
    name: "Hass Avocado Pack (2 pcs)",
    category: "Exotic Produce",
    shelf_life_hours: 54,
    unit_cost_inr: 165,
    selling_price_inr: 219,
    stockout_penalty_inr: 85,
    vendor_id: "VND-DECCAN",
    vendor_name: "Deccan Agri-Hub",
    mean_lead_time_hrs: 8.0,
    lead_time_std_hrs: 2.4,
    min_order_qty: 50,
    reliability_score: 0.87,
    base_hourly_velocity: 6.5,
    rain_elasticity: 0.1,
    match_elasticity: 0.18,
  },
  {
    sku_id: "SKU-CORIANDER",
    name: "Hydroponic Coriander & Curry Leaves",
    category: "Leafy Greens",
    shelf_life_hours: 28,
    unit_cost_inr: 14,
    selling_price_inr: 22,
    stockout_penalty_inr: 15,
    vendor_id: "VND-DECCAN",
    vendor_name: "Deccan Agri-Hub",
    mean_lead_time_hrs: 8.0,
    lead_time_std_hrs: 2.4,
    min_order_qty: 50,
    reliability_score: 0.87,
    base_hourly_velocity: 20,
    rain_elasticity: 0.22,
    match_elasticity: 0.05,
  },
  {
    sku_id: "SKU-COLA-ZERO",
    name: "Coke Zero Can 6-Pack (300ml)",
    category: "Match-Night Beverages",
    shelf_life_hours: 720,
    unit_cost_inr: 198,
    selling_price_inr: 240,
    stockout_penalty_inr: 95,
    vendor_id: "VND-KAVERI",
    vendor_name: "Kaveri Beverage & Ice",
    mean_lead_time_hrs: 5.0,
    lead_time_std_hrs: 1.4,
    min_order_qty: 60,
    reliability_score: 0.93,
    base_hourly_velocity: 11,
    rain_elasticity: -0.05,
    match_elasticity: 0.72,
  },
  {
    sku_id: "SKU-CHIPS-TRIO",
    name: "Kettle Studio Peri-Peri Party Pack",
    category: "Impulse Snacks",
    shelf_life_hours: 360,
    unit_cost_inr: 78,
    selling_price_inr: 99,
    stockout_penalty_inr: 42,
    vendor_id: "VND-KAVERI",
    vendor_name: "Kaveri Beverage & Ice",
    mean_lead_time_hrs: 5.0,
    lead_time_std_hrs: 1.4,
    min_order_qty: 60,
    reliability_score: 0.93,
    base_hourly_velocity: 15,
    rain_elasticity: 0.26,
    match_elasticity: 0.65,
  },
  {
    sku_id: "SKU-IDLI-BAT",
    name: "iD Fresh Idli & Dosa Batter 1kg",
    category: "Chilled Ready-to-Cook",
    shelf_life_hours: 60,
    unit_cost_inr: 72,
    selling_price_inr: 95,
    stockout_penalty_inr: 45,
    vendor_id: "VND-NILGIRIS",
    vendor_name: "Nilgiris Fresh Logistics",
    mean_lead_time_hrs: 6.0,
    lead_time_std_hrs: 1.8,
    min_order_qty: 30,
    reliability_score: 0.91,
    base_hourly_velocity: 19,
    rain_elasticity: 0.31,
    match_elasticity: 0.1,
  },
];

const INCIDENTS: IncidentEvidence[] = [
  {
    id: 1,
    store_id: "BLR-KRM-01",
    sku_id: "SKU-MILK-500",
    event_date: "2026-10-14",
    summary:
      "Heavy Koramangala evening cloudburst (14mm/hr) drove +38% dairy hoarding and delayed Nandini van on Inner Ring Rd.",
    root_cause: "Monsoon waterlogging + unbuffered morning-evening replenishment gap caused 2.5h stockout.",
    similarity: 0.92,
  },
  {
    id: 2,
    store_id: "BLR-IND-02",
    sku_id: "SKU-COLA-ZERO",
    event_date: "2026-11-02",
    summary:
      "RCB vs CSK Chinnaswamy match night triggered 2.1x beverage velocity surge between 19:30 and 22:30 IST.",
    root_cause: "Static moving-average forecast lacked match-night covariate flag; ROP breached 90 mins into match.",
    similarity: 0.89,
  },
  {
    id: 3,
    store_id: "BLR-WFD-03",
    sku_id: "SKU-CORIANDER",
    event_date: "2026-11-18",
    summary:
      "Over-ordered leafy greens during tech-park long weekend led to 24% cold-bin spoilage.",
    root_cause: "EOQ ignored 28h shelf-life ceiling when weekend demand dropped 30%.",
    similarity: 0.84,
  },
  {
    id: 4,
    store_id: "BLR-HSR-04",
    sku_id: "SKU-IDLI-BAT",
    event_date: "2026-11-28",
    summary:
      "Payday weekend + light drizzle spiked breakfast batter orders by 44% across HSR Sector 2.",
    root_cause: "Payday elasticity not applied to chilled ready-to-cook category.",
    similarity: 0.81,
  },
  {
    id: 5,
    store_id: "BLR-KRM-01",
    sku_id: "SKU-CHIPS-TRIO",
    event_date: "2026-12-01",
    summary:
      "Match night + 15% app flash promo drained party snacks shelf by 21:15 IST.",
    root_cause: "Compound promo and match-night multiplier exceeded safety stock buffer.",
    similarity: 0.87,
  },
  {
    id: 6,
    store_id: "BLR-IND-02",
    sku_id: "SKU-AVOCADO-2",
    event_date: "2026-11-22",
    summary:
      "Chiller door seal drift in Indiranagar bay 2 accelerated avocado ripening and 19% spoilage waste.",
    root_cause: "High unit-cost exotic produce over-buffered without perishability cap.",
    similarity: 0.78,
  },
];

// Mutable in-browser inventory & PO ledger for interactive demo sessions
const stockState: Record<string, number> = {};
for (const store of STORES) {
  for (const sku of SKUS) {
    const key = `${store.store_id}:${sku.sku_id}`;
    const coverHours: Record<string, number> = {
      "BLR-KRM-01:SKU-MILK-500": 3.2,
      "BLR-KRM-01:SKU-COLA-ZERO": 2.5,
      "BLR-IND-02:SKU-AVOCADO-2": 2.2,
      "BLR-IND-02:SKU-CHIPS-TRIO": 3.8,
      "BLR-WFD-03:SKU-IDLI-BAT": 4.0,
      "BLR-HSR-04:SKU-BREAD-BR": 5.5,
    };
    const hrs = coverHours[key] ?? 13.5;
    stockState[key] = Math.round(sku.base_hourly_velocity * store.demand_multiplier * hrs);
  }
}

const ordersState: PurchaseOrderRecord[] = [
  {
    po_id: "PO-BLR-SEED-001",
    thread_id: "seed-thread-001",
    store_id: "BLR-KRM-01",
    sku_id: "SKU-IDLI-BAT",
    vendor_id: "VND-NILGIRIS",
    recommended_qty: 240,
    approved_qty: 240,
    total_cost_inr: 17280,
    spoilage_risk_pct: 4.2,
    status: "AUTO_APPROVED",
    reasoning_trace:
      "Autonomously cleared policy gate (< ₹50,000 and spoilage risk 4.2% <= 15%).",
    created_at: new Date(Date.now() - 6 * 3600 * 1000).toISOString(),
    resolved_at: new Date(Date.now() - 6 * 3600 * 1000).toISOString(),
  },
];

let cachedWeather: WeatherSnapshot | null = null;
const activeThreads: Record<string, { runId: string; draftPOs: DraftPOItem[] }> = {};

function diurnalFactor(istHour: number, category: string): number {
  const morning = Math.exp(-((istHour - 8.5) ** 2) / 5.5);
  const evening = Math.exp(-((istHour - 20.0) ** 2) / 7.5);
  if (category === "Match-Night Beverages" || category === "Impulse Snacks") {
    return 0.42 + 0.32 * morning + 1.38 * evening;
  }
  if (
    category === "Chilled Dairy" ||
    category === "Fresh Bakery" ||
    category === "Chilled Ready-to-Cook"
  ) {
    return 0.38 + 1.2 * morning + 0.85 * evening;
  }
  return 0.4 + 0.82 * morning + 0.92 * evening;
}

function computeStoreSkuMetrics(
  store: StoreSeed,
  sku: SKUSeed,
  horizonHours: number,
  cov: CovariateOverrides,
  weather: WeatherSnapshot
) {
  const key = `${store.store_id}:${sku.sku_id}`;
  const currentStock = stockState[key] ?? 150;
  const now = new Date();
  now.setMinutes(0, 0, 0);

  const histTs: string[] = [];
  const histUnits: number[] = [];
  const base = sku.base_hourly_velocity * store.demand_multiplier;

  for (let i = 47; i >= 0; i--) {
    const ts = new Date(now.getTime() - i * 3600 * 1000);
    const istHr = (ts.getUTCHours() + 5) % 24;
    const wave = 1 + 0.08 * Math.sin(i * 0.7);
    histTs.push(ts.toISOString());
    histUnits.push(Number((base * diurnalFactor(istHr, sku.category) * wave).toFixed(1)));
  }

  const rainMm = cov.rain_mm ?? weather.current_rain_mm;
  const tempC = cov.temp_c ?? weather.current_temp_c;
  const isMatch = cov.is_match_night ?? false;
  const isPayday = cov.is_payday ?? false;
  const promoPct = cov.promo_pct ?? 0;

  const futTs: string[] = [];
  const p10: number[] = [];
  const p25: number[] = [];
  const p50: number[] = [];
  const p75: number[] = [];
  const p90: number[] = [];
  const quantilesMatrix: number[][] = [];

  for (let step = 0; step < horizonHours; step++) {
    const fts = new Date(now.getTime() + (step + 1) * 3600 * 1000);
    const istHr = (fts.getUTCHours() + 5) % 24;
    futTs.push(fts.toISOString());

    let mult = 1.0;
    mult += sku.rain_elasticity * Math.min(rainMm / 10, 1.8);
    mult += 0.015 * Math.max(0, tempC - 28);
    if (isMatch) mult += sku.match_elasticity;
    if (isPayday) mult += 0.18;
    mult += (promoPct / 100) * 1.35;

    const point = Math.max(1.0, base * diurnalFactor(istHr, sku.category) * mult);
    const sigma = Math.max(point * 0.15, 1.5) * (1 + 0.018 * step);
    const zDeciles = [-1.2816, -0.8416, -0.5244, -0.2533, 0, 0.2533, 0.5244, 0.8416, 1.2816];
    const row = zDeciles.map((z) => Number(Math.max(0.5, point + z * sigma).toFixed(2)));
    quantilesMatrix.push(row);
    p10.push(row[0]);
    p25.push(Number(((row[1] + row[2]) / 2).toFixed(2)));
    p50.push(row[4]);
    p75.push(Number(((row[5] + row[6]) / 2).toFixed(2)));
    p90.push(row[8]);
  }

  const avgHourly = Math.max(0.5, p50.reduce((a, b) => a + b, 0) / p50.length);
  const avgSpread =
    p90.reduce((acc, hi, idx) => acc + Math.max(0.2, hi - p10[idx]), 0) / p90.length;
  const hourlySigma = avgSpread / 2.5632;

  const effLtMean = sku.mean_lead_time_hrs * (1 + 0.15 * Math.min(rainMm / 10, 1.5));
  const effLtStd = sku.lead_time_std_hrs * (1 + 0.25 * Math.min(rainMm / 10, 1.5));
  const dlVar = effLtMean * hourlySigma ** 2 + avgHourly ** 2 * effLtStd ** 2;
  const rop = Number((avgHourly * effLtMean + 1.28 * Math.sqrt(Math.max(0, dlVar))).toFixed(1));

  const usableShelfHrs = Math.max(6, sku.shelf_life_hours * 0.82);
  const maxShelfCap = avgHourly * usableShelfHrs;
  const holdingCost = Math.max(0.5, sku.unit_cost_inr * (0.04 + 1 / Math.max(12, sku.shelf_life_hours)));
  const rawEoq = Math.sqrt((2 * avgHourly * 24 * 420) / holdingCost);
  const cappedEoq = Math.min(rawEoq, maxShelfCap);
  const eoq = Math.max(sku.min_order_qty, Math.round(cappedEoq));

  let decision: ReplenishmentDecision = "HOLD";
  let recommendedQty = 0;
  if (currentStock < rop) {
    decision = "ORDER";
    const netNeed = Math.max(0, rop + cappedEoq * 0.65 - currentStock);
    const expectedOnArrival = Math.max(0, currentStock - avgHourly * effLtMean);
    const maxSafeOrder = Math.max(0, maxShelfCap - expectedOnArrival);
    recommendedQty = Math.round(
      Math.max(sku.min_order_qty, Math.min(netNeed, Math.max(sku.min_order_qty, maxSafeOrder)))
    );
  } else if (currentStock < rop * 1.22) {
    decision = "WATCH";
  }

  const p10Mean = Math.max(0.3, p10.reduce((a, b) => a + b, 0) / p10.length);
  const p10Sellable = p10Mean * sku.shelf_life_hours;
  const projectedPost = Math.max(0, currentStock - avgHourly * effLtMean) + recommendedQty;
  const spoilageRiskPct =
    projectedPost > p10Sellable && projectedPost > 0
      ? Number(Math.min(95, ((projectedPost - p10Sellable) / projectedPost) * 100).toFixed(1))
      : Number(Math.max(1.2, (12 / Math.max(24, sku.shelf_life_hours)) * 10).toFixed(1));

  const stockoutRiskPct =
    currentStock < rop
      ? Number(Math.min(98, 22 + ((rop - currentStock) / Math.max(1, rop)) * 75).toFixed(1))
      : currentStock < rop * 1.22
        ? 18.5
        : 4.0;

  return {
    currentStock,
    histTs,
    histUnits,
    futTs,
    p10,
    p25,
    p50,
    p75,
    p90,
    quantilesMatrix,
    rop,
    eoq,
    recommendedQty,
    spoilageRiskPct,
    stockoutRiskPct,
    decision,
    effLtMean,
    effLtStd,
    avgHourly,
    appliedCovariates: {
      rain_mm: Number(rainMm.toFixed(2)),
      temp_c: Number(tempC.toFixed(1)),
      is_match_night: isMatch,
      is_payday: isPayday,
      promo_pct: Number(promoPct.toFixed(1)),
      weather_source: `${weather.source} (demo)`,
    },
  };
}

export const demoEngine = {
  async getWeather(): Promise<WeatherSnapshot> {
    if (cachedWeather) return cachedWeather;
    try {
      const resp = await fetch(
        "https://api.open-meteo.com/v1/forecast?latitude=12.9716&longitude=77.5946&current=temperature_2m,rain&hourly=temperature_2m,rain&forecast_days=1&timezone=Asia/Kolkata"
      );
      if (resp.ok) {
        const data = (await resp.json()) as {
          current?: { temperature_2m?: number; rain?: number };
          hourly?: { time?: string[]; temperature_2m?: number[]; rain?: number[] };
        };
        const times = data.hourly?.time ?? [];
        const temps = data.hourly?.temperature_2m ?? [];
        const rains = data.hourly?.rain ?? [];
        cachedWeather = {
          source: "open-meteo-live",
          latitude: 12.9716,
          longitude: 77.5946,
          current_temp_c: Number((data.current?.temperature_2m ?? 25.4).toFixed(1)),
          current_rain_mm: Number((data.current?.rain ?? 0.0).toFixed(1)),
          hourly: times.slice(0, 24).map((t, idx) => ({
            timestamp: t,
            temp_c: Number((temps[idx] ?? 25.4).toFixed(1)),
            rain_mm: Number((rains[idx] ?? 0.0).toFixed(1)),
          })),
        };
        return cachedWeather;
      }
    } catch {
      // fall through to deterministic Bengaluru snapshot
    }
    cachedWeather = {
      source: "open-meteo-fallback",
      latitude: 12.9716,
      longitude: 77.5946,
      current_temp_c: 25.2,
      current_rain_mm: 1.4,
      hourly: [],
    };
    return cachedWeather;
  },

  async getHealth(): Promise<HealthStatus> {
    return {
      status: "ok",
      service: "StockPulse AI",
      db_backend: "demo-client-sim",
      timesfm_checkpoint: "google/timesfm-3.0-pytorch",
      timesfm_weights_enabled: false,
      stores_count: STORES.length,
      skus_count: SKUS.length,
      purchase_orders_count: ordersState.length,
    };
  },

  async getStoresHealth(): Promise<DarkStoreHealth[]> {
    const weather = await demoEngine.getWeather();
    return STORES.map((store) => {
      let totalStock = 0;
      let belowRop = 0;
      const spoilRates: number[] = [];

      for (const sku of SKUS) {
        const metrics = computeStoreSkuMetrics(store, sku, 24, {
          rain_mm: null,
          temp_c: null,
          is_match_night: null,
          is_payday: null,
          promo_pct: null,
        }, weather);
        totalStock += metrics.currentStock;
        spoilRates.push(sku.shelf_life_hours <= 48 ? 3.8 : 1.1);
        if (metrics.currentStock < metrics.rop) belowRop += 1;
      }

      const avgSpoil = Number(
        (spoilRates.reduce((a, b) => a + b, 0) / spoilRates.length).toFixed(1)
      );
      const slaRisk: SLARisk =
        belowRop >= 2 ? "BREACH" : belowRop === 1 ? "WATCH" : "OPTIMAL";

      return {
        store_id: store.store_id,
        name: store.name,
        zone: store.zone,
        latitude: store.latitude,
        longitude: store.longitude,
        cold_storage_capacity: store.cold_storage_capacity,
        total_stock_on_hand: Math.round(totalStock),
        avg_spoilage_rate_pct: avgSpoil,
        active_rain_mm: weather.current_rain_mm,
        active_temp_c: weather.current_temp_c,
        is_match_night: false,
        sla_risk: slaRisk,
        skus_below_rop: belowRop,
        total_skus: SKUS.length,
      };
    });
  },

  async getStoreSkus(storeId: string): Promise<SKUMetricRow[]> {
    const store = STORES.find((s) => s.store_id === storeId) ?? STORES[0];
    const weather = await demoEngine.getWeather();
    return SKUS.map((sku) => {
      const m = computeStoreSkuMetrics(
        store,
        sku,
        24,
        {
          rain_mm: null,
          temp_c: null,
          is_match_night: null,
          is_payday: null,
          promo_pct: null,
        },
        weather
      );
      return {
        sku_id: sku.sku_id,
        name: sku.name,
        category: sku.category,
        shelf_life_hours: sku.shelf_life_hours,
        unit_cost_inr: sku.unit_cost_inr,
        selling_price_inr: sku.selling_price_inr,
        stockout_penalty_inr: sku.stockout_penalty_inr,
        vendor_id: sku.vendor_id,
        vendor_name: sku.vendor_name,
        mean_lead_time_hrs: sku.mean_lead_time_hrs,
        lead_time_std_hrs: sku.lead_time_std_hrs,
        min_order_qty: sku.min_order_qty,
        reliability_score: sku.reliability_score,
        current_stock: m.currentStock,
        hourly_velocity: Number(m.avgHourly.toFixed(1)),
        spoilage_burn_pct: m.spoilageRiskPct,
        rop: m.rop,
        eoq: m.eoq,
        status: m.decision,
      };
    });
  },

  async simulateForecast(
    storeId: string,
    skuId: string,
    horizonHours: number,
    covariates: CovariateOverrides
  ): Promise<ForecastQuantileSeries> {
    const store = STORES.find((s) => s.store_id === storeId) ?? STORES[0];
    const sku = SKUS.find((k) => k.sku_id === skuId) ?? SKUS[0];
    const weather = await demoEngine.getWeather();
    const m = computeStoreSkuMetrics(store, sku, horizonHours, covariates, weather);

    return {
      store_id: store.store_id,
      sku_id: sku.sku_id,
      sku_name: sku.name,
      engine: "timesfm3-statistical-fallback",
      horizon_hours: horizonHours,
      historical_timestamps: m.histTs,
      historical_units: m.histUnits,
      timestamps: m.futTs,
      p10: m.p10,
      p25: m.p25,
      p50: m.p50,
      p75: m.p75,
      p90: m.p90,
      quantiles_matrix: m.quantilesMatrix,
      rop: m.rop,
      eoq: m.eoq,
      current_stock: m.currentStock,
      spoilage_risk_pct: m.spoilageRiskPct,
      applied_covariates: m.appliedCovariates,
    };
  },

  async startDemoRun(
    covariates: CovariateOverrides,
    onEvent: (ev: SSEEventPayload) => void
  ): Promise<RunStartResponse> {
    const runId = `RUN-${Math.random().toString(16).slice(2, 10).toUpperCase()}`;
    const threadId = `thr-${Math.random().toString(16).slice(2, 12)}`;
    const weather = await demoEngine.getWeather();

    const draftPOs: DraftPOItem[] = [];
    for (const store of STORES) {
      for (const sku of SKUS) {
        const m = computeStoreSkuMetrics(store, sku, 24, covariates, weather);
        if (m.decision === "ORDER" && m.recommendedQty > 0) {
          const totalCost = Math.round(m.recommendedQty * sku.unit_cost_inr);
          const reasons: string[] = [];
          if (totalCost > 50000) reasons.push(`PO value ₹${totalCost.toLocaleString("en-IN")} > ₹50,000`);
          if (m.spoilageRiskPct > 15) reasons.push(`Spoilage risk ${m.spoilageRiskPct}% > 15%`);
          const requiresHitl = reasons.length > 0;
          draftPOs.push({
            po_id: `PO-${store.store_id.split("-")[1]}-${Math.random().toString(16).slice(2, 8).toUpperCase()}`,
            store_id: store.store_id,
            store_name: store.name,
            sku_id: sku.sku_id,
            sku_name: sku.name,
            vendor_id: sku.vendor_id,
            vendor_name: sku.vendor_name,
            recommended_qty: m.recommendedQty,
            approved_qty: requiresHitl ? null : m.recommendedQty,
            unit_cost_inr: sku.unit_cost_inr,
            total_cost_inr: totalCost,
            spoilage_risk_pct: m.spoilageRiskPct,
            stockout_risk_pct: m.stockoutRiskPct,
            rop: m.rop,
            current_stock: m.currentStock,
            shelf_life_hours: sku.shelf_life_hours,
            lead_time_hrs: m.effLtMean,
            decision: m.decision,
            reasoning: `Stock ${m.currentStock} vs ROP ${m.rop} (LT ${m.effLtMean.toFixed(1)}h ± ${m.effLtStd.toFixed(1)}h). Shelf life ${sku.shelf_life_hours}h caps EOQ at ${m.eoq}.`,
            requires_hitl: requiresHitl,
            hitl_reason: requiresHitl ? reasons.join(" · ") : null,
            status: requiresHitl ? "PENDING_HITL" : "AUTO_APPROVED",
          });
        }
      }
    }

    activeThreads[threadId] = { runId, draftPOs };

    const emit = (
      event_type: SSEEventPayload["event_type"],
      node: string,
      status: string,
      message: string,
      latency_ms = 0,
      evidence: IncidentEvidence[] = [],
      data: Record<string, unknown> = {}
    ) => {
      onEvent({
        event_type,
        thread_id: threadId,
        run_id: runId,
        node,
        status,
        latency_ms,
        message,
        evidence,
        data,
        timestamp: new Date().toISOString(),
      });
    };

    const sleep = (ms: number) => new Promise((r) => window.setTimeout(r, ms));
    void (async () => {
      emit(
        "node_start",
        "supervisor_router",
        "running",
        "Validating Bengaluru dark-store scope and fetching Open-Meteo live covariates."
      );
      await sleep(320);
      emit(
        "node_complete",
        "supervisor_router",
        "completed",
        `Scoped 4 dark stores × 8 SKUs (${weather.source}: ${(covariates.rain_mm ?? weather.current_rain_mm).toFixed(1)}mm/hr rain, ${weather.current_temp_c.toFixed(1)}°C).`,
        318
      );
      await sleep(220);
      emit(
        "node_complete",
        "anomaly_memory_detective",
        "completed",
        "[BLR-KRM-01 · BLR-IND-02 · BLR-WFD-03 · BLR-HSR-04] Parallel Z-score scans & pgvector incident recall complete.",
        184,
        INCIDENTS.slice(0, 2)
      );
      await sleep(280);
      emit(
        "node_complete",
        "timesfm_forecaster",
        "completed",
        "Generated 24h P10-P90 quantile trajectories for 32 store-SKU series via timesfm3-statistical-fallback.",
        265
      );
      await sleep(180);
      emit(
        "node_complete",
        "perishability_risk_optimizer",
        "completed",
        `Evaluated 32 SKU plans: ${draftPOs.length} below stochastic ROP requiring replenishment.`,
        42
      );
      const escalated = draftPOs.filter((d) => d.requires_hitl);
      await sleep(180);
      emit(
        "node_complete",
        "decision_synthesizer",
        "completed",
        `Synthesized ${draftPOs.length} draft POs (${escalated.length} escalated to Policy Gate HITL).`,
        18
      );

      if (escalated.length > 0) {
        emit(
          "interrupt",
          "hitl_approval_gate",
          "interrupted",
          `Policy Gate paused execution for ${escalated.length} escalated PO(s). Awaiting operator sign-off.`,
          0,
          [],
          { escalated_pos: escalated, all_draft_pos: draftPOs }
        );
      } else {
        await demoEngine.commitOrders(threadId, []);
        emit(
          "completed",
          "commit_purchase_orders",
          "completed",
          `Persisted ${draftPOs.length} auto-approved Purchase Order(s) and closed thread ${threadId}.`,
          24,
          [],
          { committed_pos: draftPOs }
        );
      }
    })();

    return {
      run_id: runId,
      thread_id: threadId,
      status: "RUNNING",
      sse_url: `/api/v1/runs/${threadId}/stream`,
    };
  },

  async commitOrders(
    threadId: string,
    decisions: HITLResumeItem[]
  ): Promise<RunStateResponse> {
    const entry = activeThreads[threadId];
    const draftPOs = entry?.draftPOs ?? [];
    const decMap = new Map(decisions.map((d) => [d.po_id, d]));
    const nowIso = new Date().toISOString();

    const finalPOs: DraftPOItem[] = draftPOs.map((po) => {
      const ov = decMap.get(po.po_id);
      let status = po.requires_hitl ? "HITL_APPROVED" : "AUTO_APPROVED";
      let approvedQty = po.recommended_qty;
      if (ov) {
        if (ov.action === "REJECT") {
          status = "REJECTED";
          approvedQty = 0;
        } else if (ov.action === "EDIT") {
          status = "MODIFIED_APPROVED";
          approvedQty = ov.approved_qty ?? po.recommended_qty;
        } else {
          status = "HITL_APPROVED";
          approvedQty = ov.approved_qty ?? po.recommended_qty;
        }
      }
      const totalCost = Math.round(approvedQty * po.unit_cost_inr);

      if (approvedQty > 0) {
        const key = `${po.store_id}:${po.sku_id}`;
        stockState[key] = (stockState[key] ?? po.current_stock) + approvedQty;
      }

      ordersState.unshift({
        po_id: po.po_id,
        thread_id: threadId,
        store_id: po.store_id,
        sku_id: po.sku_id,
        vendor_id: po.vendor_id,
        recommended_qty: po.recommended_qty,
        approved_qty: approvedQty,
        total_cost_inr: totalCost,
        spoilage_risk_pct: po.spoilage_risk_pct,
        status,
        reasoning_trace: po.reasoning,
        created_at: nowIso,
        resolved_at: nowIso,
      });

      return { ...po, approved_qty: approvedQty, total_cost_inr: totalCost, status };
    });

    return {
      thread_id: threadId,
      run_id: entry?.runId ?? threadId,
      status: "COMPLETED",
      requires_hitl: draftPOs.some((d) => d.requires_hitl),
      interrupt_payload: null,
      draft_pos: finalPOs,
      audit_log: [],
    };
  },

  async getOrders(limit = 50): Promise<PurchaseOrderRecord[]> {
    return ordersState.slice(0, limit);
  },

  async searchIncidents(q?: string, storeId?: string): Promise<IncidentEvidence[]> {
    let list = INCIDENTS;
    if (storeId) {
      list = list.filter((i) => i.store_id === storeId);
    }
    if (q && q.trim()) {
      const terms = q.toLowerCase().split(/\s+/);
      list = [...list]
        .map((item) => {
          const hay = `${item.summary} ${item.root_cause} ${item.store_id} ${item.sku_id}`.toLowerCase();
          const hits = terms.filter((t) => hay.includes(t)).length;
          return { ...item, similarity: Math.min(0.99, 0.55 + hits * 0.14) };
        })
        .sort((a, b) => b.similarity - a.similarity);
    }
    return list;
  },
};
