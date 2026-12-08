import { fetchApi } from "@/lib/api/client";

export const BUYER_DEMAND_COMMODITIES = [
  "paddy",
  "husk",
  "broken_rice",
  "paddy_waste",
  "corn",
] as const;

export type BuyerDemandCommodityCode = (typeof BUYER_DEMAND_COMMODITIES)[number];
export type CornCondition = "wet" | "dry" | "both";

export interface BuyerDemandCommodity {
  id: string;
  commodity: BuyerDemandCommodityCode;
  corn_condition: CornCondition | null;
  quantity_quintals: string | null;
  requirement: string | null;
  requirement_te: string | null;
}

export interface BuyerDemandCommodityInput {
  commodity: BuyerDemandCommodityCode;
  corn_condition?: CornCondition | null;
  quantity_quintals?: string | null;
  requirement?: string | null;
  requirement_te?: string | null;
}

export interface BuyerDemand {
  id: string;
  name: string;
  name_te: string | null;
  phone: string | null;
  gstin: string | null;
  contact_person: string | null;
  address: string | null;
  village_id: string | null;
  village_name: string | null;
  notes: string | null;
  is_active: boolean;
  commodities: BuyerDemandCommodity[];
}

export interface BuyerDemandList {
  items: BuyerDemand[];
  total: number;
  page: number;
  page_size: number;
}

export interface BuyerDemandWrite {
  name: string;
  name_te?: string | null;
  phone?: string | null;
  gstin?: string | null;
  contact_person?: string | null;
  address?: string | null;
  village_id?: string | null;
  notes?: string | null;
  is_active?: boolean;
  commodities: BuyerDemandCommodityInput[];
}

export interface BuyerDemandFilters {
  q?: string;
  commodity?: BuyerDemandCommodityCode | "";
  cornCondition?: CornCondition | "";
  isActive?: boolean;
  page?: number;
  pageSize?: number;
}

export function fetchBuyerDemands(filters: BuyerDemandFilters = {}): Promise<BuyerDemandList> {
  const params = new URLSearchParams();
  params.set("page", String(filters.page ?? 1));
  params.set("page_size", String(filters.pageSize ?? 20));
  if (filters.q?.trim()) params.set("q", filters.q.trim());
  if (filters.commodity) params.set("commodity", filters.commodity);
  if (filters.commodity === "corn" && filters.cornCondition) {
    params.set("corn_condition", filters.cornCondition);
  }
  if (filters.isActive !== undefined) params.set("is_active", String(filters.isActive));
  return fetchApi(`/buyer-demands?${params.toString()}`, { method: "GET", clientHeaders: false });
}

export function createBuyerDemand(payload: BuyerDemandWrite): Promise<BuyerDemand> {
  return fetchApi("/buyer-demands", { method: "POST", body: payload });
}

export function updateBuyerDemand(id: string, payload: BuyerDemandWrite): Promise<BuyerDemand> {
  return fetchApi(`/buyer-demands/${id}`, { method: "PATCH", body: payload });
}

export function deleteBuyerDemand(id: string): Promise<{ message: string }> {
  return fetchApi(`/buyer-demands/${id}`, { method: "DELETE" });
}
