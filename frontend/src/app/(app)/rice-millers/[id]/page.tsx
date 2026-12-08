"use client";

import {
  Alert,
  Box,
  Button,
  Card,
  Chip,
  CircularProgress,
  MenuItem,
  Stack,
  Tab,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Tabs,
  TextField,
  Typography,
} from "@mui/material";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { MuiPageShell } from "@/components/shell/mui-page-shell";
import { formatInr } from "@/features/procurements/api";
import { TOUCH_FIELD_SX } from "@/features/field-services/work-details";
import {
  CREDIBILITY_OPTIONS,
  DEDUCTION_BASES,
  DEDUCTION_KINDS,
  PAYMENT_TERM_OPTIONS,
  addDeductionPattern,
  addMillerPayment,
  addMoistureBand,
  addPaddyType,
  credibilityLabel,
  deleteDeductionPattern,
  deleteMillerPayment,
  deleteMoistureBand,
  deletePaddyType,
  deleteRiceMiller,
  fetchRiceMiller,
  termLabel,
  updateRiceMiller,
  type RiceMillerDetail,
} from "@/features/rice-millers/api";
import { useAuth } from "@/hooks/use-auth";
import { useLocale } from "@/i18n/use-translation";
import { pickBilingual } from "@/lib/bilingual";
import { normalizeIndianMobile, sanitizePhoneInput } from "@/lib/validation/phone";

function errText(error: unknown): string {
  return error instanceof Error ? error.message : "Request failed";
}

export default function RiceMillerDetailPage() {
  const params = useParams<{ id: string }>();
  const millerId = params.id;
  const router = useRouter();
  const locale = useLocale();
  const { hasPermission, canDelete } = useAuth();
  const canEdit = hasPermission("rice_millers:update");
  const queryClient = useQueryClient();
  const [tab, setTab] = useState(0);

  const query = useQuery({
    queryKey: ["rice-miller", millerId],
    queryFn: () => fetchRiceMiller(millerId),
  });

  const refresh = async () => {
    await queryClient.invalidateQueries({ queryKey: ["rice-miller", millerId] });
    await queryClient.invalidateQueries({ queryKey: ["rice-millers"] });
  };

  const miller = query.data;

  return (
    <MuiPageShell
      title={miller ? pickBilingual(locale, miller.name, miller.name_te) : "Rice miller"}
      description="Paddy they accept, moisture, payment terms and history, deduction patterns, and credibility."
      actions={
        <Button component={Link} href="/rice-millers" variant="outlined">
          Back to search
        </Button>
      }
    >
      {query.isLoading && (
        <Box sx={{ display: "flex", justifyContent: "center", py: 6 }}>
          <CircularProgress />
        </Box>
      )}
      {query.isError && <Alert severity="error">{errText(query.error)}</Alert>}
      {miller && (
        <Stack spacing={2}>
          <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
            <Chip label={miller.phone ?? "No phone"} />
            <Chip label={credibilityLabel(miller.credibility_rating)} />
            {miller.credibility_score && <Chip label={`Score ${miller.credibility_score}`} />}
            <Chip label={termLabel(miller.payment_terms)} />
            <Chip label={`Received ${formatInr(miller.payments_received_inr)}`} color="success" />
            <Chip label={`Paid ${formatInr(miller.payments_paid_inr)}`} />
            {!miller.is_active && <Chip label="Inactive" color="warning" />}
          </Stack>
          <Tabs value={tab} onChange={(_, value) => setTab(value)} variant="scrollable">
            <Tab label="Contact" />
            <Tab label="Paddy" />
            <Tab label="Moisture" />
            <Tab label="Deductions" />
            <Tab label="Payments" />
          </Tabs>
          {tab === 0 && (
            <ContactTab miller={miller} canEdit={canEdit} canDelete={canDelete} onSaved={refresh} onDeleted={() => router.push("/rice-millers")} />
          )}
          {tab === 1 && <PaddyTab miller={miller} canEdit={canEdit} canDelete={canDelete} onSaved={refresh} />}
          {tab === 2 && <MoistureTab miller={miller} canEdit={canEdit} canDelete={canDelete} onSaved={refresh} />}
          {tab === 3 && <DeductionTab miller={miller} canEdit={canEdit} canDelete={canDelete} onSaved={refresh} />}
          {tab === 4 && <PaymentTab miller={miller} canEdit={canEdit} canDelete={canDelete} onSaved={refresh} />}
        </Stack>
      )}
    </MuiPageShell>
  );
}

function ContactTab({
  miller,
  canEdit,
  canDelete,
  onSaved,
  onDeleted,
}: {
  miller: RiceMillerDetail;
  canEdit: boolean;
  canDelete: boolean;
  onSaved: () => Promise<void>;
  onDeleted: () => void;
}) {
  const [phone, setPhone] = useState(miller.phone ?? "");
  const [alt, setAlt] = useState(miller.alternate_phone ?? "");
  const [contact, setContact] = useState(miller.contact_person ?? "");
  const [contactTe, setContactTe] = useState(miller.contact_person_te ?? "");
  const [email, setEmail] = useState(miller.email ?? "");
  const [address, setAddress] = useState(miller.address ?? "");
  const [addressTe, setAddressTe] = useState(miller.address_te ?? "");
  const [gstin, setGstin] = useState(miller.gstin ?? "");
  const [terms, setTerms] = useState(miller.payment_terms ?? "");
  const [custom, setCustom] = useState(miller.payment_terms_custom ?? "");
  const [notes, setNotes] = useState(miller.payment_notes ?? "");
  const [notesTe, setNotesTe] = useState(miller.payment_notes_te ?? "");
  const [rating, setRating] = useState(miller.credibility_rating);
  const [score, setScore] = useState(miller.credibility_score ?? "");
  const [credNotes, setCredNotes] = useState(miller.credibility_notes ?? "");
  const [active, setActive] = useState(miller.is_active);

  useEffect(() => {
    setPhone(miller.phone ?? "");
    setAlt(miller.alternate_phone ?? "");
    setContact(miller.contact_person ?? "");
    setContactTe(miller.contact_person_te ?? "");
    setEmail(miller.email ?? "");
    setAddress(miller.address ?? "");
    setAddressTe(miller.address_te ?? "");
    setGstin(miller.gstin ?? "");
    setTerms(miller.payment_terms ?? "");
    setCustom(miller.payment_terms_custom ?? "");
    setNotes(miller.payment_notes ?? "");
    setNotesTe(miller.payment_notes_te ?? "");
    setRating(miller.credibility_rating);
    setScore(miller.credibility_score ?? "");
    setCredNotes(miller.credibility_notes ?? "");
    setActive(miller.is_active);
  }, [miller]);

  const save = useMutation({
    mutationFn: () =>
      updateRiceMiller(miller.id, {
        phone: phone.trim() ? normalizeIndianMobile(phone) : null,
        alternate_phone: alt.trim() ? normalizeIndianMobile(alt) : null,
        contact_person: contact.trim() || null,
        contact_person_te: contactTe.trim() || null,
        email: email.trim() || null,
        address: address.trim() || null,
        address_te: addressTe.trim() || null,
        gstin: gstin.trim() || null,
        payment_terms: terms || null,
        payment_terms_custom: terms === "custom" ? custom.trim() : custom.trim() || null,
        payment_notes: notes.trim() || null,
        payment_notes_te: notesTe.trim() || null,
        credibility_rating: rating,
        credibility_score: score.trim() || null,
        credibility_notes: credNotes.trim() || null,
        is_active: active,
      }),
    onSuccess: onSaved,
  });
  const remove = useMutation({
    mutationFn: () => deleteRiceMiller(miller.id),
    onSuccess: onDeleted,
  });

  return (
    <Card sx={{ p: 2 }}>
      <Stack spacing={2}>
        <Stack direction={{ xs: "column", md: "row" }} spacing={2}>
          <TextField label="Phone" value={phone} onChange={(e) => setPhone(sanitizePhoneInput(e.target.value))} disabled={!canEdit} sx={TOUCH_FIELD_SX} fullWidth />
          <TextField label="Alternate phone" value={alt} onChange={(e) => setAlt(sanitizePhoneInput(e.target.value))} disabled={!canEdit} sx={TOUCH_FIELD_SX} fullWidth />
        </Stack>
        <Stack direction={{ xs: "column", md: "row" }} spacing={2}>
          <TextField label="Contact person" value={contact} onChange={(e) => setContact(e.target.value)} disabled={!canEdit} fullWidth />
          <TextField label="Contact (Telugu)" value={contactTe} onChange={(e) => setContactTe(e.target.value)} disabled={!canEdit} fullWidth />
        </Stack>
        <TextField label="Email" value={email} onChange={(e) => setEmail(e.target.value)} disabled={!canEdit} />
        <TextField label="Address" value={address} onChange={(e) => setAddress(e.target.value)} disabled={!canEdit} multiline minRows={2} />
        <TextField label="Address (Telugu)" value={addressTe} onChange={(e) => setAddressTe(e.target.value)} disabled={!canEdit} multiline minRows={2} />
        <TextField label="GSTIN" value={gstin} onChange={(e) => setGstin(e.target.value.toUpperCase())} disabled={!canEdit} inputProps={{ maxLength: 15 }} />
        <TextField select label="Payment terms" value={terms} onChange={(e) => setTerms(e.target.value)} disabled={!canEdit}>
          <MenuItem value="">Not set</MenuItem>
          {PAYMENT_TERM_OPTIONS.map((option) => (
            <MenuItem key={option.value} value={option.value}>{option.label}</MenuItem>
          ))}
        </TextField>
        <TextField label="Custom terms" value={custom} onChange={(e) => setCustom(e.target.value)} disabled={!canEdit || terms !== "custom"} />
        <TextField label="Payment notes" value={notes} onChange={(e) => setNotes(e.target.value)} disabled={!canEdit} multiline minRows={2} />
        <TextField label="Payment notes (Telugu)" value={notesTe} onChange={(e) => setNotesTe(e.target.value)} disabled={!canEdit} multiline minRows={2} />
        <Stack direction={{ xs: "column", md: "row" }} spacing={2}>
          <TextField select label="Credibility" value={rating} onChange={(e) => setRating(e.target.value)} disabled={!canEdit} fullWidth>
            {CREDIBILITY_OPTIONS.map((option) => (
              <MenuItem key={option.value} value={option.value}>{option.label}</MenuItem>
            ))}
          </TextField>
          <TextField label="Score 0–100" value={score} onChange={(e) => setScore(e.target.value)} disabled={!canEdit} fullWidth />
        </Stack>
        <TextField label="Credibility notes" value={credNotes} onChange={(e) => setCredNotes(e.target.value)} disabled={!canEdit} multiline minRows={2} />
        <TextField select label="Status" value={active ? "active" : "inactive"} onChange={(e) => setActive(e.target.value === "active")} disabled={!canEdit}>
          <MenuItem value="active">Active</MenuItem>
          <MenuItem value="inactive">Inactive</MenuItem>
        </TextField>
        {(save.isError || remove.isError) && <Alert severity="error">{errText(save.error ?? remove.error)}</Alert>}
        <Stack direction="row" spacing={1}>
          {canEdit && (
            <Button variant="contained" onClick={() => save.mutate()} disabled={save.isPending || (terms === "custom" && !custom.trim())}>
              {save.isPending ? "Saving…" : "Save contact"}
            </Button>
          )}
          {canDelete && (
            <Button
              color="error"
              onClick={() => {
                if (window.confirm("Soft-delete this miller? It will leave search results.")) {
                  remove.mutate();
                }
              }}
              disabled={remove.isPending}
            >
              Delete miller
            </Button>
          )}
        </Stack>
      </Stack>
    </Card>
  );
}

function PaddyTab({ miller, canEdit, canDelete, onSaved }: ChildProps) {
  const locale = useLocale();
  const [variety, setVariety] = useState("");
  const [varietyTe, setVarietyTe] = useState("");
  const add = useMutation({
    mutationFn: () => addPaddyType(miller.id, { variety_name: variety.trim(), variety_name_te: varietyTe.trim() || null }),
    onSuccess: async () => {
      setVariety("");
      setVarietyTe("");
      await onSaved();
    },
  });
  const remove = useMutation({ mutationFn: (id: string) => deletePaddyType(miller.id, id), onSuccess: onSaved });
  return (
    <Card sx={{ p: 2 }}>
      <Stack spacing={2}>
        {miller.paddy_types.length === 0 && <Typography color="text.secondary">No paddy types yet.</Typography>}
        {miller.paddy_types.map((row) => (
          <Stack key={row.id} direction="row" justifyContent="space-between" alignItems="center">
            <Typography>
              {pickBilingual(locale, row.variety_name || row.crop_type_name, row.variety_name_te || row.crop_type_name_te)}
            </Typography>
            {canDelete && (
              <Button size="small" color="error" onClick={() => remove.mutate(row.id)}>Remove</Button>
            )}
          </Stack>
        ))}
        {canEdit && (
          <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
            <TextField label="Variety" placeholder="BPT 5204" value={variety} onChange={(e) => setVariety(e.target.value)} />
            <TextField label="Variety (Telugu)" value={varietyTe} onChange={(e) => setVarietyTe(e.target.value)} />
            <Button variant="contained" disabled={!variety.trim() || add.isPending} onClick={() => add.mutate()}>Add</Button>
          </Stack>
        )}
        {add.isError && <Alert severity="error">{errText(add.error)}</Alert>}
      </Stack>
    </Card>
  );
}

function MoistureTab({ miller, canEdit, canDelete, onSaved }: ChildProps) {
  const [minPct, setMinPct] = useState("");
  const [maxPct, setMaxPct] = useState("");
  const add = useMutation({
    mutationFn: () => addMoistureBand(miller.id, { min_moisture_pct: minPct.trim(), max_moisture_pct: maxPct.trim() }),
    onSuccess: async () => {
      setMinPct("");
      setMaxPct("");
      await onSaved();
    },
  });
  const remove = useMutation({ mutationFn: (id: string) => deleteMoistureBand(miller.id, id), onSuccess: onSaved });
  return (
    <Card sx={{ p: 2 }}>
      <Stack spacing={2}>
        {miller.moisture_bands.map((row) => (
          <Stack key={row.id} direction="row" justifyContent="space-between">
            <Typography>{row.min_moisture_pct}% – {row.max_moisture_pct}%</Typography>
            {canDelete && <Button size="small" color="error" onClick={() => remove.mutate(row.id)}>Remove</Button>}
          </Stack>
        ))}
        {miller.moisture_bands.length === 0 && <Typography color="text.secondary">No moisture band yet.</Typography>}
        {canEdit && (
          <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
            <TextField label="Min %" value={minPct} onChange={(e) => setMinPct(e.target.value)} />
            <TextField label="Max %" value={maxPct} onChange={(e) => setMaxPct(e.target.value)} />
            <Button variant="contained" disabled={!minPct.trim() || !maxPct.trim() || add.isPending} onClick={() => add.mutate()}>Add</Button>
          </Stack>
        )}
        {add.isError && <Alert severity="error">{errText(add.error)}</Alert>}
      </Stack>
    </Card>
  );
}

function DeductionTab({ miller, canEdit, canDelete, onSaved }: ChildProps) {
  const locale = useLocale();
  const [name, setName] = useState("");
  const [kind, setKind] = useState("moisture");
  const [basis, setBasis] = useState("per_quintal");
  const [amount, setAmount] = useState("");
  const [threshold, setThreshold] = useState("");
  const add = useMutation({
    mutationFn: () =>
      addDeductionPattern(miller.id, {
        name: name.trim(),
        kind,
        basis,
        amount_inr: basis === "percent" ? null : amount.trim(),
        rate_percent: basis === "percent" ? amount.trim() : null,
        threshold_moisture_pct: threshold.trim() || null,
      }),
    onSuccess: async () => {
      setName("");
      setAmount("");
      setThreshold("");
      await onSaved();
    },
  });
  const remove = useMutation({ mutationFn: (id: string) => deleteDeductionPattern(miller.id, id), onSuccess: onSaved });
  return (
    <Card sx={{ p: 2 }}>
      <Stack spacing={2}>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Pattern</TableCell>
              <TableCell>Kind</TableCell>
              <TableCell>Basis</TableCell>
              <TableCell align="right">Rate</TableCell>
              <TableCell />
            </TableRow>
          </TableHead>
          <TableBody>
            {miller.deduction_patterns.map((row) => (
              <TableRow key={row.id}>
                <TableCell>{pickBilingual(locale, row.name, row.name_te)}</TableCell>
                <TableCell>{row.kind}</TableCell>
                <TableCell>{row.basis}</TableCell>
                <TableCell align="right">
                  {row.basis === "percent" ? `${row.rate_percent}%` : formatInr(row.amount_inr ?? "0")}
                  {row.threshold_moisture_pct ? ` above ${row.threshold_moisture_pct}%` : ""}
                </TableCell>
                <TableCell>
                  {canDelete && <Button size="small" color="error" onClick={() => remove.mutate(row.id)}>Remove</Button>}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        {canEdit && (
          <Stack spacing={1}>
            <TextField label="Name" value={name} onChange={(e) => setName(e.target.value)} />
            <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
              <TextField select label="Kind" value={kind} onChange={(e) => setKind(e.target.value)} fullWidth>
                {DEDUCTION_KINDS.map((option) => <MenuItem key={option.value} value={option.value}>{option.label}</MenuItem>)}
              </TextField>
              <TextField select label="Basis" value={basis} onChange={(e) => setBasis(e.target.value)} fullWidth>
                {DEDUCTION_BASES.map((option) => <MenuItem key={option.value} value={option.value}>{option.label}</MenuItem>)}
              </TextField>
              <TextField label={basis === "percent" ? "Percent" : "Amount INR"} value={amount} onChange={(e) => setAmount(e.target.value)} fullWidth />
              <TextField label="Above moisture %" value={threshold} onChange={(e) => setThreshold(e.target.value)} fullWidth />
            </Stack>
            <Button variant="contained" disabled={!name.trim() || !amount.trim() || add.isPending} onClick={() => add.mutate()}>Add pattern</Button>
          </Stack>
        )}
        {add.isError && <Alert severity="error">{errText(add.error)}</Alert>}
      </Stack>
    </Card>
  );
}

function PaymentTab({ miller, canEdit, canDelete, onSaved }: ChildProps) {
  const [paidOn, setPaidOn] = useState(() => new Date().toISOString().slice(0, 10));
  const [direction, setDirection] = useState<"received" | "paid">("received");
  const [amount, setAmount] = useState("");
  const [reference, setReference] = useState("");
  const add = useMutation({
    mutationFn: () =>
      addMillerPayment(miller.id, {
        paid_on: paidOn,
        direction,
        amount: amount.trim(),
        reference_no: reference.trim() || null,
      }),
    onSuccess: async () => {
      setAmount("");
      setReference("");
      await onSaved();
    },
  });
  const remove = useMutation({ mutationFn: (id: string) => deleteMillerPayment(miller.id, id), onSuccess: onSaved });
  return (
    <Card sx={{ p: 2 }}>
      <Stack spacing={2}>
        <Typography>
          Received {formatInr(miller.payments_received_inr)} · Paid {formatInr(miller.payments_paid_inr)}
        </Typography>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Date</TableCell>
              <TableCell>Direction</TableCell>
              <TableCell align="right">Amount</TableCell>
              <TableCell>Reference</TableCell>
              <TableCell />
            </TableRow>
          </TableHead>
          <TableBody>
            {miller.payments.map((row) => (
              <TableRow key={row.id}>
                <TableCell>{row.paid_on}</TableCell>
                <TableCell>{row.direction === "received" ? "Miller paid us" : "We paid miller"}</TableCell>
                <TableCell align="right">{formatInr(row.amount)}</TableCell>
                <TableCell>{row.reference_no ?? row.payment_mode_name ?? "—"}</TableCell>
                <TableCell>
                  {canDelete && <Button size="small" color="error" onClick={() => remove.mutate(row.id)}>Remove</Button>}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        {canEdit && (
          <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
            <TextField label="Date" type="date" value={paidOn} onChange={(e) => setPaidOn(e.target.value)} InputLabelProps={{ shrink: true }} />
            <TextField select label="Direction" value={direction} onChange={(e) => setDirection(e.target.value as "received" | "paid")}>
              <MenuItem value="received">Miller paid us</MenuItem>
              <MenuItem value="paid">We paid miller</MenuItem>
            </TextField>
            <TextField label="Amount INR" value={amount} onChange={(e) => setAmount(e.target.value)} />
            <TextField label="Reference" value={reference} onChange={(e) => setReference(e.target.value)} />
            <Button variant="contained" disabled={!amount.trim() || add.isPending} onClick={() => add.mutate()}>Record</Button>
          </Stack>
        )}
        {add.isError && <Alert severity="error">{errText(add.error)}</Alert>}
      </Stack>
    </Card>
  );
}

interface ChildProps {
  miller: RiceMillerDetail;
  canEdit: boolean;
  canDelete: boolean;
  onSaved: () => Promise<void>;
}
