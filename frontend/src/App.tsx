import { useCallback, useEffect, useState } from "react";
import { TopTelemetryRibbon } from "./components/TopTelemetryRibbon";
import { useLangGraphStream } from "./hooks/useLangGraphStream";
import { CommandCenter } from "./pages/CommandCenter";
import { OrderAuditPage } from "./pages/OrderAuditPage";
import { stockpulseApi } from "./services/stockpulseApi";
import type {
  CovariateOverrides,
  DarkStoreHealth,
  HealthStatus,
  WeatherSnapshot,
} from "./types/stockpulse";

const DEFAULT_COVARIATES: CovariateOverrides = {
  rain_mm: null,
  temp_c: null,
  is_match_night: null,
  is_payday: null,
  promo_pct: null,
};

export default function App() {
  const [activeView, setActiveView] = useState<"terminal" | "audit">("terminal");
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [weather, setWeather] = useState<WeatherSnapshot | null>(null);
  const [stores, setStores] = useState<DarkStoreHealth[]>([]);
  const [covariates, setCovariates] = useState<CovariateOverrides>(DEFAULT_COVARIATES);

  const loadSnapshot = useCallback(() => {
    void stockpulseApi.getHealth().then(setHealth).catch(() => {});
    void stockpulseApi.getWeather().then(setWeather).catch(() => {});
    void stockpulseApi.getStoresHealth().then(setStores).catch(() => {});
  }, []);

  useEffect(() => {
    loadSnapshot();
  }, [loadSnapshot]);

  const stream = useLangGraphStream(loadSnapshot);

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <TopTelemetryRibbon
        activeView={activeView}
        onChangeView={setActiveView}
        health={health}
        weather={weather}
        isRunning={stream.status === "RUNNING"}
        onStartRun={() => {
          setActiveView("terminal");
          void stream.startReplenishmentRun(null, null, covariates);
        }}
      />

      <main className="mx-auto max-w-[1680px] px-4 py-4 lg:px-6">
        {activeView === "terminal" ? (
          <CommandCenter
            stores={stores}
            onRefreshDashboard={loadSnapshot}
            stream={stream}
            covariates={covariates}
            onChangeCovariates={setCovariates}
            onResetCovariates={() => setCovariates(DEFAULT_COVARIATES)}
          />
        ) : (
          <OrderAuditPage />
        )}
      </main>
    </div>
  );
}
