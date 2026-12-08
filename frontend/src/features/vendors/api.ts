import { fetchApi } from "@/lib/api/client";

export interface Vendor {
  id: string;
  name: string;
  name_te: string | null;
  phone: string | null;
  alternate_phone: string | null;
  email: string | null;
  contact_person: string | null;
  address: string | null;
  village_id: string | null;
  village_name: string | null;
  gstin: string | null;
  buys: "husk" | "brokered_rice" | "both";
  objective: string;
  objective_te: string | null;
  reliability: "high" | "medium" | "low" | "unknown";
  payment_mode_id: string;
  payment_mode_name: string | null;
  payment_mode_code: string | null;
  typical_rate_inr: string | null;
  requirements: string;
  requirements_te: string | null;
  notes: string | null;
  is_active: boolean;
}

export interface VendorListFilters {
  q?: string;
  buys?: string;
  reliability?: string;
  payment_mode_id?: string;
  objective?: string;
  requirements?: string;
  is_active?: boolean;
  page?: number;
  pageSize?: number;
}

export interface VendorPayload {
  name: string;
  name_te?: string | null;
  phone?: string | null;
  alternate_phone?: string | null;
  email?: string | null;
  contact_person?: string | null;
  address?: string | null;
  village_id?: string | null;
  gstin?: string | null;
  buys: Vendor["buys"];
  objective: string;
  objective_te?: string | null;
  reliability: Vendor["reliability"];
  payment_mode_id: string;
  typical_rate_inr?: string | null;
  requirements: string;
  requirements_te?: string | null;
  notes?: string | null;
  is_active?: boolean;
}

function queryString(filters: VendorListFilters): string {
  const search = new URLSearchParams();
  search.set("page", String(filters.page ?? 1));
  search.set("page_size", String(filters.pageSize ?? 20));
  const entries: Array<[string, string | boolean | undefined]> = [
    ["q", filters.q],
    ["buys", filters.buys],
    ["reliability", filters.reliability],
    ["payment_mode_id", filters.payment_mode_id],
    ["objective", filters.objective],
    ["requirements", filters.requirements],
    ["is_active", filters.is_active],
  ];
  for (const [key, value] of entries) {
    if (value === undefined || value === null || value === "") continue;
    search.set(key, String(value));
  }
  return search.toString();
}

export function fetchVendors(filters: VendorListFilters = {}): Promise<{
  items: Vendor[];
  total: number;
  page: number;
  page_size: number;
}> {
  return fetchApi(`/vendors?${queryString(filters)}`, { method: "GET", clientHeaders: false });
}

export function createVendor(payload: VendorPayload): Promise<Vendor> {
  return fetchApi("/vendors", { method: "POST", body: payload, clientHeaders: true });
}

export function updateVendor(id: string, payload: VendorPayload): Promise<Vendor> {
  return fetchApi(`/vendors/${id}`, { method: "PATCH", body: payload, clientHeaders: true });
}

export function deleteVendor(id: string): Promise<{ message: string }> {
  return fetchApi(`/vendors/${id}`, { method: "DELETE", clientHeaders: true });
}
