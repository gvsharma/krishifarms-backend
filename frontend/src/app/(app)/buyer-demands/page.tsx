"use client";

import { useMemo, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Checkbox,
  Chip,
  FormControlLabel,
  MenuItem,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MuiPageShell } from "@/components/shell/mui-page-shell";
import { PremiumDialogChrome } from "@/components/ui/premium-dialog";
import { ResponsiveTable } from "@/components/ui/responsive-table";
import {
  BUYER_DEMAND_COMMODITIES,
  createBuyerDemand,
  deleteBuyerDemand,
  fetchBuyerDemands,
  updateBuyerDemand,
  type BuyerDemand,
  type BuyerDemandCommodityCode,
  type BuyerDemandWrite,
  type CornCondition,
} from "@/features/buyer-demands/api";
import { useAuth } from "@/hooks/use-auth";
import type { MessageKey } from "@/i18n/messages";
import { useTranslation } from "@/i18n/use-translation";
import { isValidIndianMobile, sanitizePhoneInput } from "@/lib/validation/phone";

const COMMODITY_KEYS: Record<BuyerDemandCommodityCode, MessageKey> = {
  paddy: "buyerDemands.commodity.paddy",
  husk: "buyerDemands.commodity.husk",
  broken_rice: "buyerDemands.commodity.broken_rice",
  paddy_waste: "buyerDemands.commodity.paddy_waste",
  corn: "buyerDemands.commodity.corn",
};

const CORN_KEYS: Record<CornCondition, MessageKey> = {
  wet: "buyerDemands.corn.wet",
  dry: "buyerDemands.corn.dry",
  both: "buyerDemands.corn.both",
};

type LineDraft = {
  corn_condition: CornCondition | "";
  quantity_quintals: string;
  requirement: string;
  requirement_te: string;
};

type FormState = {
  name: string;
  name_te: string;
  phone: string;
  contact_person: string;
  gstin: string;
  address: string;
  notes: string;
  is_active: boolean;
  selected: BuyerDemandCommodityCode[];
  lines: Record<BuyerDemandCommodityCode, LineDraft>;
};

function emptyLine(): LineDraft {
  return { corn_condition: "", quantity_quintals: "", requirement: "", requirement_te: "" };
}

function emptyForm(): FormState {
  return {
    name: "",
    name_te: "",
    phone: "",
    contact_person: "",
    gstin: "",
    address: "",
    notes: "",
    is_active: true,
    selected: [],
    lines: {
      paddy: emptyLine(),
      husk: emptyLine(),
      broken_rice: emptyLine(),
      paddy_waste: emptyLine(),
      corn: emptyLine(),
    },
  };
}

function formFromRow(row: BuyerDemand): FormState {
  const form = emptyForm();
  form.name = row.name;
  form.name_te = row.name_te ?? "";
  form.phone = row.phone ?? "";
  form.contact_person = row.contact_person ?? "";
  form.gstin = row.gstin ?? "";
  form.address = row.address ?? "";
  form.notes = row.notes ?? "";
  form.is_active = row.is_active;
  for (const line of row.commodities) {
    form.selected.push(line.commodity);
    form.lines[line.commodity] = {
      corn_condition: line.corn_condition ?? "",
      quantity_quintals: line.quantity_quintals ?? "",
      requirement: line.requirement ?? "",
      requirement_te: line.requirement_te ?? "",
    };
  }
  return form;
}

function blankToNull(value: string): string | null {
  const trimmed = value.trim();
  return trimmed || null;
}

export default function BuyerDemandsPage() {
  const { t } = useTranslation();
  const { role, canDelete } = useAuth();
  const canWrite = role === "OWNER" || role === "MANAGER";
  const queryClient = useQueryClient();
  const [q, setQ] = useState("");
  const [commodity, setCommodity] = useState<BuyerDemandCommodityCode | "">("");
  const [cornCondition, setCornCondition] = useState<CornCondition | "">("");
  const [activeOnly, setActiveOnly] = useState(true);
  const [page, setPage] = useState(1);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<BuyerDemand | null>(null);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [formError, setFormError] = useState<string | null>(null);

  const listQuery = useQuery({
    queryKey: ["buyer-demands", q, commodity, cornCondition, activeOnly, page],
    queryFn: () =>
      fetchBuyerDemands({
        q,
        commodity,
        cornCondition,
        isActive: activeOnly ? true : undefined,
        page,
      }),
  });

  const saveMutation = useMutation({
    mutationFn: (payload: BuyerDemandWrite) =>
      editing ? updateBuyerDemand(editing.id, payload) : createBuyerDemand(payload),
    onSuccess: async () => {
      setFormOpen(false);
      await queryClient.invalidateQueries({ queryKey: ["buyer-demands"] });
    },
    onError: (error: Error) => setFormError(error.message),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => deleteBuyerDemand(id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["buyer-demands"] });
    },
  });

  const commodityLabel = useMemo(
    () => (code: BuyerDemandCommodityCode) => t(COMMODITY_KEYS[code]),
    [t],
  );

  function openCreate() {
    setEditing(null);
    setForm(emptyForm());
    setFormError(null);
    setFormOpen(true);
  }

  function openEdit(row: BuyerDemand) {
    setEditing(row);
    setForm(formFromRow(row));
    setFormError(null);
    setFormOpen(true);
  }

  function toggleCommodity(code: BuyerDemandCommodityCode, checked: boolean) {
    setForm((current) => ({
      ...current,
      selected: checked
        ? [...current.selected, code]
        : current.selected.filter((item) => item !== code),
    }));
  }

  function updateLine(code: BuyerDemandCommodityCode, patch: Partial<LineDraft>) {
    setForm((current) => ({
      ...current,
      lines: { ...current.lines, [code]: { ...current.lines[code], ...patch } },
    }));
  }

  function submit() {
    setFormError(null);
    if (!form.name.trim()) {
      setFormError(t("buyerDemands.needName"));
      return;
    }
    if (form.selected.length === 0) {
      setFormError(t("buyerDemands.needCommodity"));
      return;
    }
    if (form.phone.trim() && !isValidIndianMobile(form.phone)) {
      setFormError(t("buyerDemands.needPhone"));
      return;
    }
    if (form.selected.includes("corn") && !form.lines.corn.corn_condition) {
      setFormError(t("buyerDemands.needCorn"));
      return;
    }
    for (const code of form.selected) {
      const qty = form.lines[code].quantity_quintals.trim();
      if (qty && !/^\d+(\.\d{1,2})?$/.test(qty)) {
        setFormError(t("buyerDemands.needQuantity"));
        return;
      }
    }
    const payload: BuyerDemandWrite = {
      name: form.name.trim(),
      name_te: blankToNull(form.name_te),
      phone: blankToNull(form.phone),
      contact_person: blankToNull(form.contact_person),
      gstin: blankToNull(form.gstin),
      address: blankToNull(form.address),
      notes: blankToNull(form.notes),
      is_active: form.is_active,
      commodities: form.selected.map((code) => {
        const line = form.lines[code];
        return {
          commodity: code,
          corn_condition: code === "corn" ? (line.corn_condition as CornCondition) : null,
          quantity_quintals: blankToNull(line.quantity_quintals),
          requirement: blankToNull(line.requirement),
          requirement_te: blankToNull(line.requirement_te),
        };
      }),
    };
    saveMutation.mutate(payload);
  }

  const rows = listQuery.data?.items ?? [];
  const total = listQuery.data?.total ?? 0;
  const pageSize = listQuery.data?.page_size ?? 20;

  return (
    <MuiPageShell
      title={t("buyerDemands.title")}
      description={t("buyerDemands.description")}
      actions={
        canWrite ? (
          <Button variant="contained" onClick={openCreate}>
            {t("buyerDemands.add")}
          </Button>
        ) : null
      }
    >
      <Stack spacing={2}>
        <Stack direction={{ xs: "column", md: "row" }} spacing={2} alignItems={{ md: "center" }}>
          <TextField
            label={t("buyerDemands.search")}
            value={q}
            onChange={(event) => {
              setPage(1);
              setQ(event.target.value);
            }}
            size="small"
            fullWidth
          />
          <TextField
            select
            label={t("buyerDemands.commodity")}
            value={commodity}
            onChange={(event) => {
              setPage(1);
              const next = event.target.value as BuyerDemandCommodityCode | "";
              setCommodity(next);
              if (next !== "corn") setCornCondition("");
            }}
            size="small"
            sx={{ minWidth: 220 }}
          >
            <MenuItem value="">{t("buyerDemands.allCommodities")}</MenuItem>
            {BUYER_DEMAND_COMMODITIES.map((code) => (
              <MenuItem key={code} value={code}>
                {commodityLabel(code)}
              </MenuItem>
            ))}
          </TextField>
          {commodity === "corn" && (
            <TextField
              select
              label={t("buyerDemands.cornCondition")}
              value={cornCondition}
              onChange={(event) => {
                setPage(1);
                setCornCondition(event.target.value as CornCondition | "");
              }}
              size="small"
              sx={{ minWidth: 180 }}
            >
              <MenuItem value="">{t("buyerDemands.anyCondition")}</MenuItem>
              <MenuItem value="wet">{t("buyerDemands.corn.wet")}</MenuItem>
              <MenuItem value="dry">{t("buyerDemands.corn.dry")}</MenuItem>
              <MenuItem value="both">{t("buyerDemands.corn.both")}</MenuItem>
            </TextField>
          )}
          <FormControlLabel
            control={
              <Checkbox
                checked={activeOnly}
                onChange={(event) => {
                  setPage(1);
                  setActiveOnly(event.target.checked);
                }}
              />
            }
            label={t("buyerDemands.activeOnly")}
          />
        </Stack>

        {listQuery.isError && <Alert severity="error">{t("buyerDemands.loadFailed")}</Alert>}

        <ResponsiveTable>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>{t("buyerDemands.who")}</TableCell>
                <TableCell>{t("buyerDemands.phone")}</TableCell>
                <TableCell>{t("buyerDemands.wants")}</TableCell>
                <TableCell>{t("buyerDemands.requirement")}</TableCell>
                {canWrite && <TableCell align="right">{t("buyerDemands.actions")}</TableCell>}
              </TableRow>
            </TableHead>
            <TableBody>
              {rows.map((row) => (
                <TableRow key={row.id} hover>
                  <TableCell>
                    <Typography fontWeight={600}>{row.name}</Typography>
                    {row.name_te && (
                      <Typography variant="body2" className="font-telugu" color="text.secondary">
                        {row.name_te}
                      </Typography>
                    )}
                    {row.contact_person && (
                      <Typography variant="caption" color="text.secondary" display="block">
                        {row.contact_person}
                      </Typography>
                    )}
                    {!row.is_active && <Chip size="small" label={t("buyerDemands.inactive")} />}
                  </TableCell>
                  <TableCell>{row.phone ?? "—"}</TableCell>
                  <TableCell>
                    <Stack direction="row" spacing={0.5} useFlexGap flexWrap="wrap">
                      {row.commodities.map((line) => (
                        <Chip
                          key={line.id}
                          size="small"
                          label={
                            line.commodity === "corn" && line.corn_condition
                              ? `${commodityLabel(line.commodity)} · ${t(CORN_KEYS[line.corn_condition])}${
                                  line.quantity_quintals ? ` · ${line.quantity_quintals}` : ""
                                }`
                              : `${commodityLabel(line.commodity)}${
                                  line.quantity_quintals ? ` · ${line.quantity_quintals}` : ""
                                }`
                          }
                        />
                      ))}
                    </Stack>
                  </TableCell>
                  <TableCell>
                    {row.commodities
                      .map((line) => line.requirement)
                      .filter(Boolean)
                      .join(" · ") || "—"}
                  </TableCell>
                  {canWrite && (
                    <TableCell align="right">
                      <Button size="small" onClick={() => openEdit(row)}>
                        {t("buyerDemands.edit")}
                      </Button>
                      {canDelete && (
                        <Button
                          size="small"
                          color="error"
                          onClick={() => {
                            if (window.confirm(t("buyerDemands.deleteConfirm"))) {
                              deleteMutation.mutate(row.id);
                            }
                          }}
                        >
                          {t("buyerDemands.delete")}
                        </Button>
                      )}
                    </TableCell>
                  )}
                </TableRow>
              ))}
              {!listQuery.isLoading && rows.length === 0 && (
                <TableRow>
                  <TableCell colSpan={canWrite ? 5 : 4}>
                    <Typography color="text.secondary">{t("buyerDemands.empty")}</Typography>
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </ResponsiveTable>

        <Stack direction="row" spacing={1} alignItems="center">
          <Button disabled={page <= 1} onClick={() => setPage((current) => current - 1)}>
            {t("buyerDemands.prev")}
          </Button>
          <Typography variant="body2">
            {t("buyerDemands.page")} {page} / {Math.max(1, Math.ceil(total / pageSize))}
          </Typography>
          <Button disabled={page * pageSize >= total} onClick={() => setPage((current) => current + 1)}>
            {t("buyerDemands.next")}
          </Button>
        </Stack>
      </Stack>

      <PremiumDialogChrome
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editing ? t("buyerDemands.edit") : t("buyerDemands.add")}
        maxWidth="md"
        actions={
          <>
            <Button onClick={() => setFormOpen(false)}>{t("common.cancel")}</Button>
            <Button variant="contained" onClick={submit} disabled={saveMutation.isPending}>
              {t("common.save")}
            </Button>
          </>
        }
      >
        <Box sx={{ maxHeight: "70vh", overflow: "auto", pt: 1 }}>
        <Stack spacing={2}>
          {formError && <Alert severity="error">{formError}</Alert>}
          <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
            <TextField
              label={t("buyerDemands.name")}
              value={form.name}
              onChange={(event) => setForm({ ...form, name: event.target.value })}
              required
              fullWidth
            />
            <TextField
              label={t("buyerDemands.nameTe")}
              value={form.name_te}
              onChange={(event) => setForm({ ...form, name_te: event.target.value })}
              fullWidth
              slotProps={{ htmlInput: { className: "font-telugu" } }}
            />
          </Stack>
          <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
            <TextField
              label={t("buyerDemands.phone")}
              value={form.phone}
              onChange={(event) => setForm({ ...form, phone: sanitizePhoneInput(event.target.value) })}
              fullWidth
            />
            <TextField
              label={t("buyerDemands.contactPerson")}
              value={form.contact_person}
              onChange={(event) => setForm({ ...form, contact_person: event.target.value })}
              fullWidth
            />
          </Stack>
          <TextField
            label={t("buyerDemands.gstin")}
            value={form.gstin}
            onChange={(event) => setForm({ ...form, gstin: event.target.value })}
            fullWidth
          />
          <TextField
            label={t("buyerDemands.address")}
            value={form.address}
            onChange={(event) => setForm({ ...form, address: event.target.value })}
            fullWidth
            multiline
            minRows={2}
          />
          <Typography variant="subtitle2">{t("buyerDemands.wants")}</Typography>
          {BUYER_DEMAND_COMMODITIES.map((code) => {
            const checked = form.selected.includes(code);
            const line = form.lines[code];
            return (
              <Stack key={code} spacing={1}>
                <FormControlLabel
                  control={
                    <Checkbox checked={checked} onChange={(event) => toggleCommodity(code, event.target.checked)} />
                  }
                  label={commodityLabel(code)}
                />
                {checked && (
                  <Stack direction={{ xs: "column", sm: "row" }} spacing={1} sx={{ pl: 4 }}>
                    {code === "corn" && (
                      <TextField
                        select
                        label={t("buyerDemands.cornCondition")}
                        value={line.corn_condition}
                        onChange={(event) =>
                          updateLine(code, { corn_condition: event.target.value as CornCondition })
                        }
                        required
                        sx={{ minWidth: 160 }}
                      >
                        <MenuItem value="wet">{t("buyerDemands.corn.wet")}</MenuItem>
                        <MenuItem value="dry">{t("buyerDemands.corn.dry")}</MenuItem>
                        <MenuItem value="both">{t("buyerDemands.corn.both")}</MenuItem>
                      </TextField>
                    )}
                    <TextField
                      label={t("buyerDemands.quantity")}
                      value={line.quantity_quintals}
                      onChange={(event) => updateLine(code, { quantity_quintals: event.target.value })}
                      placeholder="120.50"
                    />
                    <TextField
                      label={t("buyerDemands.requirement")}
                      value={line.requirement}
                      onChange={(event) => updateLine(code, { requirement: event.target.value })}
                      fullWidth
                    />
                    <TextField
                      label={t("buyerDemands.requirementTe")}
                      value={line.requirement_te}
                      onChange={(event) => updateLine(code, { requirement_te: event.target.value })}
                      fullWidth
                      slotProps={{ htmlInput: { className: "font-telugu" } }}
                    />
                  </Stack>
                )}
              </Stack>
            );
          })}
          <TextField
            label={t("buyerDemands.notes")}
            value={form.notes}
            onChange={(event) => setForm({ ...form, notes: event.target.value })}
            fullWidth
            multiline
            minRows={2}
          />
          <FormControlLabel
            control={
              <Checkbox
                checked={form.is_active}
                onChange={(event) => setForm({ ...form, is_active: event.target.checked })}
              />
            }
            label={t("buyerDemands.active")}
          />
        </Stack>
        </Box>
      </PremiumDialogChrome>
    </MuiPageShell>
  );
}
