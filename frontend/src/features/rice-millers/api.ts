import { fetchApi } from "@/lib/api/client";

export const PAYMENT_TERM_OPTIONS = [
  { value: "one_week", label: "1 week" },
  { value: "10_days", label: "10 days" },
  { value: "2_weeks", label: "2 weeks" },
  { value: "20_days", label: "20 days" },
  { value: "custom", label: "Custom" },
] as const;

export const CREDIBILITY_OPTIONS = [
  { value: "unrated", label: "Unrated" },
  { value: "low", label: "Low" },
  { value: "fair", label: "Fair" },
  { value: "good", label: "Good" },
  { value: "excellent", label: "Excellent" },
] as const;

export const DEDUCTION_KINDS = [
  { value: "moisture", label: "Moisture" },
  { value: "bag_weight", label: "Bag weight" },
  { value: "quality", label: "Quality" },
  { value: "impurity", label: "Impurity" },
  { value: "other", label: "Other" },
] as const;

export const DEDUCTION_BASES = [
  { value: "per_quintal", label: "₹ per quintal" },
  { value: "per_bag", label: "₹ per bag" },
  { value: "flat", label: "Flat ₹" },
  { value: "percent", label: "Percent" },
] as const;

export interface RiceMillerSummary {
  id: string;
  name: string;
  name_te: string | null;
  phone: string | null;
  alternate_phone: string | null;
  contact_person: string | null;
  contact_person_te: string | null;
  village_id: string | null;
  payment_terms: string | null;
  payment_terms_custom: string | null;
  credibility_rating: string;
  credibility_score: string | null;
  is_active: boolean;
  paddy_labels: string[];
  paddy_labels_te: string[];
  moisture_min_pct: string | null;
  moisture_max_pct: string | null;
  deduction_pattern_count: number;
  payments_received_inr: string;
  payments_paid_inr: string;
}

export interface PaddyAcceptance {
  id: string;
  crop_type_id: string | null;
  crop_type_name: string | null;
  crop_type_name_te: string | null;
  variety_name: string | null;
  variety_name_te: string | null;
  notes: string | null;
}

export interface MoistureBand {
  id: string;
  min_moisture_pct: string;
  max_moisture_pct: string;
  notes: string | null;
  notes_te: string | null;
}

export interface DeductionPattern {
  id: string;
  name: string;
  name_te: string | null;
  kind: string;
  basis: string;
  amount_inr: string | null;
  rate_percent: string | null;
  threshold_moisture_pct: string | null;
  per_bag_kg: string | null;
  notes: string | null;
  is_active: boolean;
}

export interface MillerPayment {
  id: string;
  paid_on: string;
  direction: "received" | "paid";
  amount: string;
  payment_mode_id: string | null;
  payment_mode_name: string | null;
  reference_no: string | null;
  notes: string | null;
}

export interface RiceMillerDetail extends RiceMillerSummary {
  email: string | null;
  address: string | null;
  address_te: string | null;
  gstin: string | null;
  payment_notes: string | null;
  payment_notes_te: string | null;
  credibility_notes: string | null;
  credibility_notes_te: string | null;
  notes: string | null;
  notes_te: string | null;
  paddy_types: PaddyAcceptance[];
  moisture_bands: MoistureBand[];
  deduction_patterns: DeductionPattern[];
  payments: MillerPayment[];
}

export interface PaginatedMillers {
  items: RiceMillerSummary[];
  total: number;
  page: number;
  page_size: number;
}

export interface RiceMillerSearch {
  q?: string;
  paddy_type?: string;
  moisture_pct?: string;
  min_credibility_score?: string;
  credibility_rating?: string;
  payment_terms?: string;
  is_active?: boolean;
  page?: number;
  pageSize?: number;
  sort?: string;
}

function queryString(filters: RiceMillerSearch): string {
  const params = new URLSearchParams();
  params.set("page", String(filters.page ?? 1));
  params.set("page_size", String(filters.pageSize ?? 50));
  const text: Array<keyof RiceMillerSearch> = [
    "q",
    "paddy_type",
    "moisture_pct",
    "min_credibility_score",
    "credibility_rating",
    "payment_terms",
    "sort",
  ];
  for (const key of text) {
    const value = filters[key];
    if (typeof value === "string" && value.trim()) params.set(key, value.trim());
  }
  if (filters.is_active !== undefined) params.set("is_active", String(filters.is_active));
  return params.toString();
}

export function searchRiceMillers(filters: RiceMillerSearch): Promise<PaginatedMillers> {
  return fetchApi(`/rice-millers?${queryString(filters)}`, { method: "GET", clientHeaders: false });
}

export function fetchRiceMiller(id: string): Promise<RiceMillerDetail> {
  return fetchApi(`/rice-millers/${id}`, { method: "GET", clientHeaders: false });
}

export function createRiceMiller(payload: Record<string, unknown>): Promise<RiceMillerDetail> {
  return fetchApi("/rice-millers", { method: "POST", body: payload, clientHeaders: true });
}

export function updateRiceMiller(id: string, payload: Record<string, unknown>): Promise<RiceMillerDetail> {
  return fetchApi(`/rice-millers/${id}`, { method: "PATCH", body: payload, clientHeaders: true });
}

export function deleteRiceMiller(id: string): Promise<{ message: string }> {
  return fetchApi(`/rice-millers/${id}`, { method: "DELETE", clientHeaders: true });
}

export function addPaddyType(millerId: string, payload: Record<string, unknown>): Promise<PaddyAcceptance> {
  return fetchApi(`/rice-millers/${millerId}/paddy-types`, { method: "POST", body: payload, clientHeaders: true });
}

export function deletePaddyType(millerId: string, rowId: string): Promise<{ message: string }> {
  return fetchApi(`/rice-millers/${millerId}/paddy-types/${rowId}`, { method: "DELETE", clientHeaders: true });
}

export function addMoistureBand(millerId: string, payload: Record<string, unknown>): Promise<MoistureBand> {
  return fetchApi(`/rice-millers/${millerId}/moisture-bands`, { method: "POST", body: payload, clientHeaders: true });
}

export function deleteMoistureBand(millerId: string, rowId: string): Promise<{ message: string }> {
  return fetchApi(`/rice-millers/${millerId}/moisture-bands/${rowId}`, { method: "DELETE", clientHeaders: true });
}

export function addDeductionPattern(millerId: string, payload: Record<string, unknown>): Promise<DeductionPattern> {
  return fetchApi(`/rice-millers/${millerId}/deduction-patterns`, {
    method: "POST",
    body: payload,
    clientHeaders: true,
  });
}

export function deleteDeductionPattern(millerId: string, rowId: string): Promise<{ message: string }> {
  return fetchApi(`/rice-millers/${millerId}/deduction-patterns/${rowId}`, {
    method: "DELETE",
    clientHeaders: true,
  });
}

export function addMillerPayment(millerId: string, payload: Record<string, unknown>): Promise<MillerPayment> {
  return fetchApi(`/rice-millers/${millerId}/payments`, { method: "POST", body: payload, clientHeaders: true });
}

export function deleteMillerPayment(millerId: string, rowId: string): Promise<{ message: string }> {
  return fetchApi(`/rice-millers/${millerId}/payments/${rowId}`, { method: "DELETE", clientHeaders: true });
}

export function termLabel(value: string | null): string {
  return PAYMENT_TERM_OPTIONS.find((option) => option.value === value)?.label ?? value ?? "—";
}

export function credibilityLabel(value: string | null): string {
  return CREDIBILITY_OPTIONS.find((option) => option.value === value)?.label ?? value ?? "—";
}
