import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/ui/AppShell";
import { DateFilterProvider } from "./context/DateFilterContext";
import { BacktestingPage } from "./pages/BacktestingPage";
import { ChaseListPage } from "./pages/ChaseListPage";
import { DailyReadinessPage } from "./pages/DailyReadinessPage";
import { OrdersPage } from "./pages/OrdersPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ProcurementPage } from "./pages/ProcurementPage";
import { ValueChainInboxPage } from "./pages/ValueChainInboxPage";
import { WhatIfSimulatorPage } from "./pages/WhatIfSimulatorPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <DateFilterProvider>
        <BrowserRouter>
          <AppShell>
            <Routes>
              <Route path="/" element={<OverviewPage />} />
              <Route path="/daily" element={<DailyReadinessPage />} />
              <Route path="/orders" element={<OrdersPage />} />
              <Route path="/procurement" element={<ProcurementPage />} />
              <Route path="/chase" element={<ChaseListPage />} />
              <Route path="/what-if" element={<WhatIfSimulatorPage />} />
              <Route path="/backtest" element={<BacktestingPage />} />
              <Route path="/inbox" element={<ValueChainInboxPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </AppShell>
        </BrowserRouter>
      </DateFilterProvider>
    </QueryClientProvider>
  );
}
