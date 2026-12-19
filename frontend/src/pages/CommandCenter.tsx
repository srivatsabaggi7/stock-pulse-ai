import { useCallback, useEffect, useState } from "react";
import { DarkStoreMatrix } from "../components/DarkStoreMatrix";
import { HITLApprovalDrawer } from "../components/HITLApprovalDrawer";
import { LangGraphTraceSidebar } from "../components/LangGraphTraceSidebar";
import { QuantileFanChart } from "../components/QuantileFanChart";
import { SKUTelemetryTable } from "../components/SKUTelemetryTable";
import type { useLangGraphStream } from "../hooks/useLangGraphStream";
import { stockpulseApi } from "../services/stockpulseApi";
import type {
  CovariateOverrides,
  DarkStoreHealth,
  ForecastQuantileSeries,
  SKUMetricRow,
} from "../types/stockpulse";

interface CommandCenterProps {
  stores: DarkStoreHealth[];
  onRefreshDashboard: () => void;
  stream: ReturnType<typeof useLangGraphStream>;
  covariates: CovariateOverrides;
  onChangeCovariates: (next: CovariateOverrides) => void;
  onResetCovariates: () => void;
}

export function CommandCenter({
  stores,
  onRefreshDashboard,
  stream,
  covariates,
  onChangeCovariates,
  onResetCovariates,
}: CommandCenterProps) {
  const [selectedStoreId, setSelectedStoreId] = useState<string>("BLR-KRM-01");
  const [skus, setSkus] = useState<SKUMetricRow[]>([]);
  const [selectedSkuId, setSelectedSkuId] = useState<string>("SKU-MILK-500");
  const [horizonHours, setHorizonHours] = useState<number>(24);
  const [forecast, setForecast] = useState<ForecastQuantileSeries | null>(null);
  const [simLoading, setSimLoading] = useState<boolean>(false);

  useEffect(() => {
    if (stores.length > 0 && !stores.some((s) => s.store_id === selectedStoreId)) {
      setSelectedStoreId(stores[0].store_id);
    }
  }, [selectedStoreId, stores]);

  const loadStoreSkus = useCallback(async (storeId: string) => {
    if (!storeId) return;
    const rows = await stockpulseApi.getStoreSkus(storeId);
    setSkus(rows);
    if (rows.length > 0 && !rows.some((r) => r.sku_id === selectedSkuId)) {
      setSelectedSkuId(rows[0].sku_id);
    }
  }, [selectedSkuId]);

  useEffect(() => {
    void loadStoreSkus(selectedStoreId);
  }, [selectedStoreId, loadStoreSkus, stream.status]);

  useEffect(() => {
    if (!selectedStoreId || !selectedSkuId) return;
    let active = true;
    setSimLoading(true);
    const timer = window.setTimeout(() => {
      stockpulseApi
        .simulateForecast(selectedStoreId, selectedSkuId, horizonHours, covariates)
        .then((res) => {
          if (active) setForecast(res);
        })
        .finally(() => {
          if (active) setSimLoading(false);
        });
    }, 140);

    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [selectedStoreId, selectedSkuId, horizonHours, covariates]);

  return (
    <>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="space-y-4 xl:col-span-8">
          <DarkStoreMatrix
            stores={stores}
            selectedStoreId={selectedStoreId}
            onSelectStore={setSelectedStoreId}
          />

          <QuantileFanChart
            forecast={forecast}
            loading={simLoading}
            horizonHours={horizonHours}
            onChangeHorizon={setHorizonHours}
            covariates={covariates}
            onChangeCovariates={onChangeCovariates}
            onResetCovariates={onResetCovariates}
          />

          <SKUTelemetryTable
            skus={skus}
            selectedSkuId={selectedSkuId}
            onSelectSku={setSelectedSkuId}
          />
        </div>

        <div className="xl:col-span-4">
          <div className="xl:sticky xl:top-16 xl:h-[calc(100vh-5.5rem)]">
            <LangGraphTraceSidebar
              threadId={stream.threadId}
              runId={stream.runId}
              status={stream.status}
              events={stream.events}
              escalatedPOs={stream.escalatedPOs}
              onOpenDrawer={() => stream.setDrawerOpen(true)}
              errorMsg={stream.errorMsg}
            />
          </div>
        </div>
      </div>

      <HITLApprovalDrawer
        open={stream.drawerOpen}
        threadId={stream.threadId}
        escalatedPOs={stream.escalatedPOs}
        allDraftPOs={stream.allDraftPOs}
        isSubmitting={stream.isResuming}
        onClose={() => stream.setDrawerOpen(false)}
        onSubmit={async (decisions, reviewer) => {
          await stream.submitHITLDecisions(decisions, reviewer);
          onRefreshDashboard();
          await loadStoreSkus(selectedStoreId);
        }}
      />
    </>
  );
}
