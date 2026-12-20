import { createContext, useContext, useState, type ReactNode } from "react";

interface DateFilterContextValue {
  asOf: string;
  setAsOf: (date: string) => void;
  startDate: string;
  setStartDate: (date: string) => void;
  endDate: string;
  setEndDate: (date: string) => void;
  resetDateRange: () => void;
}

const DateFilterContext = createContext<DateFilterContextValue | null>(null);

export const DEFAULT_AS_OF = "2026-12-15";

export function DateFilterProvider({ children }: { children: ReactNode }) {
  const [asOf, setAsOf] = useState<string>(DEFAULT_AS_OF);
  const [startDate, setStartDate] = useState<string>("");
  const [endDate, setEndDate] = useState<string>("");

  const resetDateRange = () => {
    setStartDate("");
    setEndDate("");
  };

  return (
    <DateFilterContext.Provider
      value={{
        asOf,
        setAsOf,
        startDate,
        setStartDate,
        endDate,
        setEndDate,
        resetDateRange,
      }}
    >
      {children}
    </DateFilterContext.Provider>
  );
}

export function useDateFilters() {
  const ctx = useContext(DateFilterContext);
  if (!ctx) {
    throw new Error("useDateFilters must be used inside DateFilterProvider");
  }
  return ctx;
}
