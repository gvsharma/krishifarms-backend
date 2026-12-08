"use client";

import {
  Alert,
  Box,
  Chip,
  FormControlLabel,
  Stack,
  Switch,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import { Add, DeleteOutline, EditOutlined } from "@mui/icons-material";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useState } from "react";
import { PermissionGuard } from "@/components/auth/permission-guard";
import { MuiPageShell } from "@/components/shell/mui-page-shell";
import { SearchableSelect } from "@/components/ui/searchable-select";
import { ResponsiveTable } from "@/components/ui/responsive-table";
import {
  PremiumDialog,
  PremiumDialogActions,
  PremiumDialogContent,
  PremiumDialogTitle,
} from "@/components/ui/premium-dialog";
import { Button as PremiumButton, PREMIUM_SCOPE } from "@/components/ui/premium";
import { fetchPaymentModes, fetchVillages, type PaymentMode, type Village } from "@/features/master-data/api";
import { formatInr } from "@/features/procurements/api";
import {
  createVendor,
  deleteVendor,
  fetchVendors,
  updateVendor,
  type Vendor,
  type VendorListFilters,
  type VendorPayload,
} from "@/features/vendors/api";
import { useAuth } from "@/hooks/use-auth";
import { useAutoTeluguName } from "@/hooks/use-auto-telugu-name";
import { useTranslation } from "@/i18n/use-translation";
import { formatMasterOptionLabel, pickBilingual } from "@/lib/bilingual";
import { TOUCH_FIELD_SX } from "@/lib/ui/touch-targets";
import { normalizeIndianMobile, sanitizePhoneInput } from "@/lib/validation/phone";

type Buys = Vendor["buys"];
type Reliability = Vendor["reliability"];

interface FormState {
  name: string;
  name_te: string;
  phone: string;
  alternate_phone: string;
  email: string;
  contact_person: string;
  address: string;
  village_id: string;
  gstin: string;
  buys: Buys;
  objective: string;
  objective_te: string;
  reliability: Reliability;
  payment_mode_id: string;
  typical_rate_inr: string;
  requirements: string;
  requirements_te: string;
  notes: string;
  is_active: boolean;
}

const EMPTY_FORM: FormState = {
  name: "",
  name_te: "",
  phone: "",
  alternate_phone: "",
  email: "",
  contact_person: "",
  address: "",
  village_id: "",
  gstin: "",
  buys: "husk",
  objective: "",
  objective_te: "",
  reliability: "unknown",
  payment_mode_id: "",
  typical_rate_inr: "",
  requirements: "",
  requirements_te: "",
  notes: "",
  is_active: true,
};

const BUYS_OPTIONS: Buys[] = ["husk", "brokered_rice", "both"];
const RELIABILITY_OPTIONS: Reliability[] = ["high", "medium", "low", "unknown"];

function emptyToNull(value: string): string | null {
  const trimmed = value.trim();
  return trimmed ? trimmed : null;
}

function formFromVendor(row: Vendor): FormState {
  return {
    name: row.name,
    name_te: row.name_te ?? "",
    phone: row.phone ?? "",
    alternate_phone: row.alternate_phone ?? "",
    email: row.email ?? "",
    contact_person: row.contact_person ?? "",
    address: row.address ?? "",
    village_id: row.village_id ?? "",
    gstin: row.gstin ?? "",
    buys: row.buys,
    objective: row.objective,
    objective_te: row.objective_te ?? "",
    reliability: row.reliability,
    payment_mode_id: row.payment_mode_id,
    typical_rate_inr: row.typical_rate_inr ?? "",
    requirements: row.requirements,
    requirements_te: row.requirements_te ?? "",
    notes: row.notes ?? "",
    is_active: row.is_active,
  };
}

function toPayload(form: FormState, rateInvalid: string, phoneInvalid: string, requiredMsg: string): VendorPayload {
  const phone = form.phone.trim() ? normalizeIndianMobile(form.phone) : null;
  const alternate = form.alternate_phone.trim() ? normalizeIndianMobile(form.alternate_phone) : null;
  if (form.phone.trim() && !phone) throw new Error(phoneInvalid);
  if (form.alternate_phone.trim() && !alternate) throw new Error(phoneInvalid);
  const rate = form.typical_rate_inr.trim();
  if (rate && !/^\d+(\.\d{1,2})?$/.test(rate)) throw new Error(rateInvalid);
  if (!form.name.trim() || !form.objective.trim() || !form.requirements.trim() || !form.payment_mode_id) {
    throw new Error(requiredMsg);
  }
  return {
    name: form.name.trim(),
    name_te: emptyToNull(form.name_te),
    phone,
    alternate_phone: alternate,
    email: emptyToNull(form.email),
    contact_person: emptyToNull(form.contact_person),
    address: emptyToNull(form.address),
    village_id: form.village_id || null,
    gstin: emptyToNull(form.gstin),
    buys: form.buys,
    objective: form.objective.trim(),
    objective_te: emptyToNull(form.objective_te),
    reliability: form.reliability,
    payment_mode_id: form.payment_mode_id,
    typical_rate_inr: rate || null,
    requirements: form.requirements.trim(),
    requirements_te: emptyToNull(form.requirements_te),
    notes: emptyToNull(form.notes),
    is_active: form.is_active,
  };
}

export default function VendorsPage() {
  const { t, locale } = useTranslation();
  const { hasPermission } = useAuth();
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState<VendorListFilters>({ is_active: true });
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Vendor | null>(null);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);

  const buysLabel = (value: string) => {
    if (value === "husk") return t("vendors.buys.husk");
    if (value === "brokered_rice") return t("vendors.buys.rice");
    if (value === "both") return t("vendors.buys.both");
    return value;
  };
  const reliabilityLabel = (value: string) => {
    if (value === "high") return t("vendors.reliability.high");
    if (value === "medium") return t("vendors.reliability.medium");
    if (value === "low") return t("vendors.reliability.low");
    if (value === "unknown") return t("vendors.reliability.unknown");
    return value;
  };

  const setNameTe = useCallback((value: string) => {
    setForm((current) => (current.name_te === value ? current : { ...current, name_te: value }));
  }, []);
  const { onTeluguChange, resetTeluguEditFlag } = useAutoTeluguName(form.name, form.name_te, setNameTe);

  const listQuery = useQuery({
    queryKey: ["vendors", filters, page],
    queryFn: () => fetchVendors({ ...filters, page, pageSize: 20 }),
  });
  const modesQuery = useQuery({
    queryKey: ["payment-modes", "vendors"],
    queryFn: () => fetchPaymentModes(1, 100),
  });
  const villagesQuery = useQuery({
    queryKey: ["villages", "vendors"],
    queryFn: () => fetchVillages(1, 100),
  });

  const allModes = modesQuery.data?.items ?? [];
  const modes = allModes.filter((mode) => mode.is_active);
  const formModes = allModes.filter((mode) => mode.is_active || mode.id === form.payment_mode_id);
  const selectedMode = modes.find((mode) => mode.id === filters.payment_mode_id) ?? null;
  const villages = villagesQuery.data?.items ?? [];
  const items = listQuery.data?.items ?? [];
  const total = listQuery.data?.total ?? 0;

  function patchFilters(patch: Partial<VendorListFilters>) {
    setFilters((current) => ({ ...current, ...patch }));
    setPage(1);
  }

  function openCreate() {
    setEditing(null);
    setForm(EMPTY_FORM);
    setFormError(null);
    resetTeluguEditFlag();
    setOpen(true);
  }

  function openEdit(row: Vendor) {
    setEditing(row);
    setForm(formFromVendor(row));
    setFormError(null);
    if (row.name_te) onTeluguChange(row.name_te);
    else resetTeluguEditFlag();
    setOpen(true);
  }

  const saveMut = useMutation({
    mutationFn: async () => {
      const payload = toPayload(
        form,
        t("vendors.rateInvalid"),
        t("vendors.phoneInvalid"),
        t("vendors.required"),
      );
      if (editing) return updateVendor(editing.id, payload);
      return createVendor(payload);
    },
    onSuccess: async () => {
      setOpen(false);
      await queryClient.invalidateQueries({ queryKey: ["vendors"] });
    },
    onError: (error: Error) => setFormError(error.message),
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => deleteVendor(id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["vendors"] });
    },
  });

  const canEdit = hasPermission("vendors:update");
  const canDelete = hasPermission("vendors:delete");

  return (
    <MuiPageShell title={t("vendors.title")} description={t("vendors.description")}>
      <Stack spacing={2}>
        <Stack direction={{ xs: "column", md: "row" }} spacing={1.5} useFlexGap flexWrap="wrap">
          <TextField
            label={t("vendors.searchPlaceholder")}
            value={filters.q ?? ""}
            onChange={(event) => patchFilters({ q: event.target.value })}
            sx={{ ...TOUCH_FIELD_SX, minWidth: 220, flex: 1 }}
          />
          <Box sx={{ minWidth: 180 }}>
            <SearchableSelect
              options={[
                { value: "", label: t("vendors.buys.any") },
                ...BUYS_OPTIONS.map((value) => ({ value, label: buysLabel(value) })),
              ]}
              value={{
                value: filters.buys ?? "",
                label: filters.buys ? buysLabel(filters.buys) : t("vendors.buys.any"),
              }}
              onChange={(option) => patchFilters({ buys: option?.value || undefined })}
              getOptionLabel={(option) => option.label}
              isOptionEqualToValue={(a, b) => a.value === b.value}
              label={t("vendors.buys")}
            />
          </Box>
          <Box sx={{ minWidth: 180 }}>
            <SearchableSelect
              options={[
                { value: "", label: t("vendors.reliability.any") },
                ...RELIABILITY_OPTIONS.map((value) => ({ value, label: reliabilityLabel(value) })),
              ]}
              value={{
                value: filters.reliability ?? "",
                label: filters.reliability ? reliabilityLabel(filters.reliability) : t("vendors.reliability.any"),
              }}
              onChange={(option) => patchFilters({ reliability: option?.value || undefined })}
              getOptionLabel={(option) => option.label}
              isOptionEqualToValue={(a, b) => a.value === b.value}
              label={t("vendors.reliability")}
            />
          </Box>
          <Box sx={{ minWidth: 200 }}>
            <SearchableSelect
              options={[
                { id: "", label: t("vendors.paymentMode.any") },
                ...modes.map((mode) => ({
                  id: mode.id,
                  label: formatMasterOptionLabel(locale, mode.name, mode.name_te),
                })),
              ]}
              value={{
                id: selectedMode?.id ?? "",
                label: selectedMode
                  ? formatMasterOptionLabel(locale, selectedMode.name, selectedMode.name_te)
                  : t("vendors.paymentMode.any"),
              }}
              onChange={(option) => patchFilters({ payment_mode_id: option?.id || undefined })}
              getOptionLabel={(option) => option.label}
              isOptionEqualToValue={(a, b) => a.id === b.id}
              label={t("vendors.paymentMode")}
            />
          </Box>
        </Stack>
        <Stack direction={{ xs: "column", md: "row" }} spacing={1.5}>
          <TextField
            label={t("vendors.objective")}
            value={filters.objective ?? ""}
            onChange={(event) => patchFilters({ objective: event.target.value })}
            sx={{ ...TOUCH_FIELD_SX, flex: 1 }}
          />
          <TextField
            label={t("vendors.requirementsFilter")}
            value={filters.requirements ?? ""}
            onChange={(event) => patchFilters({ requirements: event.target.value })}
            sx={{ ...TOUCH_FIELD_SX, flex: 1 }}
          />
          <FormControlLabel
            control={
              <Switch
                checked={filters.is_active !== true}
                onChange={(event) => patchFilters({ is_active: event.target.checked ? undefined : true })}
              />
            }
            label={t("vendors.includeInactive")}
          />
          <PermissionGuard permission="vendors:create">
            <PremiumButton variant="primary" size="sm" onClick={openCreate}>
              <Add fontSize="small" /> {t("vendors.add")}
            </PremiumButton>
          </PermissionGuard>
        </Stack>

        {listQuery.isError && (
          <Alert severity="error">
            {listQuery.error instanceof Error ? listQuery.error.message : t("vendors.loadFailed")}
          </Alert>
        )}

        <ResponsiveTable>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>{t("vendors.colContact")}</TableCell>
                <TableCell>{t("vendors.colBuys")}</TableCell>
                <TableCell>{t("vendors.colObjective")}</TableCell>
                <TableCell>{t("vendors.colReliability")}</TableCell>
                <TableCell>{t("vendors.colPayment")}</TableCell>
                <TableCell>{t("vendors.colRequirements")}</TableCell>
                <TableCell />
              </TableRow>
            </TableHead>
            <TableBody>
              {items.length === 0 && !listQuery.isLoading && (
                <TableRow>
                  <TableCell colSpan={7}>{t("vendors.empty")}</TableCell>
                </TableRow>
              )}
              {items.map((row) => (
                <TableRow key={row.id} hover>
                  <TableCell>
                    <Typography variant="body2" fontWeight={600}>
                      {pickBilingual(locale, row.name, row.name_te)}
                    </Typography>
                    <Typography variant="caption" color="text.secondary" display="block">
                      {[row.contact_person, row.phone, row.village_name].filter(Boolean).join(" · ") || "—"}
                    </Typography>
                  </TableCell>
                  <TableCell>
                    <Chip size="small" label={buysLabel(row.buys)} />
                  </TableCell>
                  <TableCell>{pickBilingual(locale, row.objective, row.objective_te)}</TableCell>
                  <TableCell>{reliabilityLabel(row.reliability)}</TableCell>
                  <TableCell>
                    <Typography variant="body2">{row.payment_mode_name ?? "—"}</Typography>
                    {row.typical_rate_inr && (
                      <Typography variant="caption" color="text.secondary">
                        {formatInr(row.typical_rate_inr)} / qtl
                      </Typography>
                    )}
                  </TableCell>
                  <TableCell>{pickBilingual(locale, row.requirements, row.requirements_te)}</TableCell>
                  <TableCell align="right">
                    {canEdit && (
                      <PremiumButton variant="secondary" size="sm" onClick={() => openEdit(row)}>
                        <EditOutlined fontSize="small" />
                      </PremiumButton>
                    )}
                    {canDelete && (
                      <PremiumButton
                        variant="secondary"
                        size="sm"
                        onClick={() => {
                          if (window.confirm(t("vendors.deleteConfirm", { name: row.name }))) {
                            deleteMut.mutate(row.id);
                          }
                        }}
                      >
                        <DeleteOutline fontSize="small" />
                      </PremiumButton>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </ResponsiveTable>

        <Stack direction="row" spacing={1} alignItems="center">
          <Typography variant="body2">
            {t("vendors.page", { page: String(page), total: String(total) })}
          </Typography>
          <PremiumButton variant="secondary" size="sm" disabled={page <= 1} onClick={() => setPage((n) => n - 1)}>
            {t("vendors.prev")}
          </PremiumButton>
          <PremiumButton
            variant="secondary"
            size="sm"
            disabled={page * 20 >= total}
            onClick={() => setPage((n) => n + 1)}
          >
            {t("vendors.next")}
          </PremiumButton>
        </Stack>
      </Stack>

      <PremiumDialog open={open} onClose={() => setOpen(false)} fullWidth maxWidth="md">
        <PremiumDialogTitle>{editing ? t("vendors.edit") : t("vendors.add")}</PremiumDialogTitle>
        <PremiumDialogContent>
          <Stack spacing={1.5} sx={{ pt: 1 }}>
            <TextField
              required
              label={t("vendors.name")}
              value={form.name}
              onChange={(event) => setForm({ ...form, name: event.target.value })}
              sx={TOUCH_FIELD_SX}
            />
            <TextField
              label={t("vendors.nameTe")}
              value={form.name_te}
              onChange={(event) => onTeluguChange(event.target.value)}
              sx={TOUCH_FIELD_SX}
              slotProps={{ htmlInput: { lang: "te" } }}
            />
            <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5}>
              <TextField
                label={t("vendors.phone")}
                value={form.phone}
                onChange={(event) => setForm({ ...form, phone: sanitizePhoneInput(event.target.value) })}
                sx={TOUCH_FIELD_SX}
              />
              <TextField
                label={t("vendors.altPhone")}
                value={form.alternate_phone}
                onChange={(event) =>
                  setForm({ ...form, alternate_phone: sanitizePhoneInput(event.target.value) })
                }
                sx={TOUCH_FIELD_SX}
              />
            </Stack>
            <TextField
              label={t("vendors.contactPerson")}
              value={form.contact_person}
              onChange={(event) => setForm({ ...form, contact_person: event.target.value })}
              sx={TOUCH_FIELD_SX}
            />
            <TextField
              label={t("vendors.email")}
              value={form.email}
              onChange={(event) => setForm({ ...form, email: event.target.value })}
              sx={TOUCH_FIELD_SX}
            />
            <TextField
              label={t("vendors.address")}
              value={form.address}
              onChange={(event) => setForm({ ...form, address: event.target.value })}
              sx={TOUCH_FIELD_SX}
              multiline
              minRows={2}
            />
            <SearchableSelect<Village>
              options={villages}
              value={villages.find((village) => village.id === form.village_id) ?? null}
              onChange={(village) => setForm({ ...form, village_id: village?.id ?? "" })}
              getOptionLabel={(village) => formatMasterOptionLabel(locale, village.name, village.name_te)}
              isOptionEqualToValue={(a, b) => a.id === b.id}
              label={t("vendors.village")}
              inDialog
            />
            <SearchableSelect
              options={BUYS_OPTIONS.map((value) => ({ value, label: buysLabel(value) }))}
              value={{ value: form.buys, label: buysLabel(form.buys) }}
              onChange={(option) => option && setForm({ ...form, buys: option.value })}
              getOptionLabel={(option) => option.label}
              isOptionEqualToValue={(a, b) => a.value === b.value}
              label={t("vendors.buys")}
              required
              clearable={false}
              inDialog
            />
            <TextField
              required
              label={t("vendors.objective")}
              value={form.objective}
              onChange={(event) => setForm({ ...form, objective: event.target.value })}
              sx={TOUCH_FIELD_SX}
              multiline
              minRows={2}
            />
            <TextField
              label={t("vendors.objectiveTe")}
              value={form.objective_te}
              onChange={(event) => setForm({ ...form, objective_te: event.target.value })}
              sx={TOUCH_FIELD_SX}
              multiline
              minRows={2}
            />
            <SearchableSelect
              options={RELIABILITY_OPTIONS.map((value) => ({ value, label: reliabilityLabel(value) }))}
              value={{ value: form.reliability, label: reliabilityLabel(form.reliability) }}
              onChange={(option) => option && setForm({ ...form, reliability: option.value })}
              getOptionLabel={(option) => option.label}
              isOptionEqualToValue={(a, b) => a.value === b.value}
              label={t("vendors.reliability")}
              clearable={false}
              inDialog
            />
            <SearchableSelect<PaymentMode>
              options={formModes}
              value={formModes.find((mode) => mode.id === form.payment_mode_id) ?? null}
              onChange={(mode) => setForm({ ...form, payment_mode_id: mode?.id ?? "" })}
              getOptionLabel={(mode) => formatMasterOptionLabel(locale, mode.name, mode.name_te)}
              isOptionEqualToValue={(a, b) => a.id === b.id}
              label={t("vendors.paymentMode")}
              required
              inDialog
            />
            {formModes.length === 0 && <Alert severity="info">{t("vendors.noPaymentModes")}</Alert>}
            <TextField
              label={t("vendors.rate")}
              value={form.typical_rate_inr}
              onChange={(event) => setForm({ ...form, typical_rate_inr: event.target.value })}
              sx={TOUCH_FIELD_SX}
              placeholder="850.50"
              helperText={t("vendors.rateHint")}
            />
            <TextField
              required
              label={t("vendors.requirements")}
              value={form.requirements}
              onChange={(event) => setForm({ ...form, requirements: event.target.value })}
              sx={TOUCH_FIELD_SX}
              multiline
              minRows={2}
            />
            <TextField
              label={t("vendors.requirementsTe")}
              value={form.requirements_te}
              onChange={(event) => setForm({ ...form, requirements_te: event.target.value })}
              sx={TOUCH_FIELD_SX}
              multiline
              minRows={2}
            />
            <TextField
              label={t("vendors.gstin")}
              value={form.gstin}
              onChange={(event) => setForm({ ...form, gstin: event.target.value })}
              sx={TOUCH_FIELD_SX}
            />
            <TextField
              label={t("vendors.notes")}
              value={form.notes}
              onChange={(event) => setForm({ ...form, notes: event.target.value })}
              sx={TOUCH_FIELD_SX}
              multiline
              minRows={2}
            />
            <FormControlLabel
              control={
                <Switch
                  checked={form.is_active}
                  onChange={(event) => setForm({ ...form, is_active: event.target.checked })}
                />
              }
              label={t("vendors.active")}
            />
            {formError && <Alert severity="error">{formError}</Alert>}
          </Stack>
        </PremiumDialogContent>
        <PremiumDialogActions className={PREMIUM_SCOPE}>
          <PremiumButton variant="secondary" size="sm" onClick={() => setOpen(false)}>
            {t("common.cancel")}
          </PremiumButton>
          <PremiumButton variant="primary" size="sm" disabled={saveMut.isPending} onClick={() => saveMut.mutate()}>
            {saveMut.isPending ? t("common.loading") : t("common.save")}
          </PremiumButton>
        </PremiumDialogActions>
      </PremiumDialog>
    </MuiPageShell>
  );
}
