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
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import { Add } from "@mui/icons-material";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { MuiPageShell } from "@/components/shell/mui-page-shell";
import {
  PremiumDialog,
  PremiumDialogActions,
  PremiumDialogContent,
  PremiumDialogTitle,
} from "@/components/ui/premium-dialog";
import { Button as PremiumButton } from "@/components/ui/premium";
import { formatInr } from "@/features/procurements/api";
import {
  CREDIBILITY_OPTIONS,
  PAYMENT_TERM_OPTIONS,
  createRiceMiller,
  credibilityLabel,
  searchRiceMillers,
  termLabel,
  type RiceMillerSummary,
} from "@/features/rice-millers/api";
import { useAuth } from "@/hooks/use-auth";
import { useAutoTeluguName } from "@/hooks/use-auto-telugu-name";
import { useLocale } from "@/i18n/use-translation";
import { pickBilingual } from "@/lib/bilingual";
import { normalizeIndianMobile, sanitizePhoneInput } from "@/lib/validation/phone";
import { TOUCH_FIELD_SX } from "@/features/field-services/work-details";

function moistureLabel(row: RiceMillerSummary): string {
  if (!row.moisture_min_pct && !row.moisture_max_pct) return "—";
  return `${row.moisture_min_pct ?? "?"}–${row.moisture_max_pct ?? "?"}%`;
}

export default function RiceMillersPage() {
  const locale = useLocale();
  const { hasPermission } = useAuth();
  const canCreate = hasPermission("rice_millers:create");
  const queryClient = useQueryClient();

  const [q, setQ] = useState("");
  const [paddyType, setPaddyType] = useState("");
  const [moisture, setMoisture] = useState("");
  const [minScore, setMinScore] = useState("");
  const [terms, setTerms] = useState("");
  const [rating, setRating] = useState("");
  const [includeInactive, setIncludeInactive] = useState(false);
  const [applied, setApplied] = useState({
    q: "",
    paddy_type: "",
    moisture_pct: "",
    min_credibility_score: "",
    payment_terms: "",
    credibility_rating: "",
    includeInactive: false,
  });

  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [nameTe, setNameTe] = useState("");
  const [phone, setPhone] = useState("");
  const [contact, setContact] = useState("");
  const [paymentTerms, setPaymentTerms] = useState("");
  const [paymentCustom, setPaymentCustom] = useState("");
  const [credibility, setCredibility] = useState("unrated");
  const [score, setScore] = useState("");
  const { onTeluguChange } = useAutoTeluguName(name, nameTe, setNameTe);

  const listQuery = useQuery({
    queryKey: ["rice-millers", applied],
    queryFn: () =>
      searchRiceMillers({
        q: applied.q,
        paddy_type: applied.paddy_type,
        moisture_pct: applied.moisture_pct,
        min_credibility_score: applied.min_credibility_score,
        payment_terms: applied.payment_terms || undefined,
        credibility_rating: applied.credibility_rating || undefined,
        is_active: applied.includeInactive ? undefined : true,
        pageSize: 50,
        sort: "-credibility_score",
      }),
  });

  const createMut = useMutation({
    mutationFn: () =>
      createRiceMiller({
        name: name.trim(),
        name_te: nameTe.trim() || null,
        phone: phone.trim() ? normalizeIndianMobile(phone) : null,
        contact_person: contact.trim() || null,
        payment_terms: paymentTerms || null,
        payment_terms_custom: paymentTerms === "custom" ? paymentCustom.trim() : null,
        credibility_rating: credibility,
        credibility_score: score.trim() || null,
      }),
    onSuccess: async () => {
      setOpen(false);
      setName("");
      setNameTe("");
      setPhone("");
      setContact("");
      setPaymentTerms("");
      setPaymentCustom("");
      setCredibility("unrated");
      setScore("");
      await queryClient.invalidateQueries({ queryKey: ["rice-millers"] });
    },
  });

  const rows = listQuery.data?.items ?? [];

  return (
    <MuiPageShell
      title="Rice millers"
      description="Find mills that can take our paddy — by variety, moisture, payment terms, deductions, and credibility."
      actions={
        canCreate ? (
          <Button variant="contained" startIcon={<Add />} onClick={() => setOpen(true)}>
            Add miller
          </Button>
        ) : null
      }
    >
      <Stack spacing={2}>
        <Card sx={{ p: 2 }}>
          <Stack spacing={2}>
            <Stack direction={{ xs: "column", md: "row" }} spacing={2}>
              <TextField
                label="Name or phone"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                fullWidth
                sx={TOUCH_FIELD_SX}
              />
              <TextField
                label="Paddy type"
                placeholder="BPT 5204, Hamsa…"
                value={paddyType}
                onChange={(e) => setPaddyType(e.target.value)}
                fullWidth
                sx={TOUCH_FIELD_SX}
              />
              <TextField
                label="Moisture %"
                value={moisture}
                onChange={(e) => setMoisture(e.target.value)}
                sx={{ ...TOUCH_FIELD_SX, minWidth: 120 }}
              />
            </Stack>
            <Stack direction={{ xs: "column", md: "row" }} spacing={2} alignItems={{ md: "center" }}>
              <TextField
                select
                label="Payment terms"
                value={terms}
                onChange={(e) => setTerms(e.target.value)}
                sx={{ ...TOUCH_FIELD_SX, minWidth: 180 }}
              >
                <MenuItem value="">Any</MenuItem>
                {PAYMENT_TERM_OPTIONS.map((option) => (
                  <MenuItem key={option.value} value={option.value}>
                    {option.label}
                  </MenuItem>
                ))}
              </TextField>
              <TextField
                select
                label="Credibility"
                value={rating}
                onChange={(e) => setRating(e.target.value)}
                sx={{ ...TOUCH_FIELD_SX, minWidth: 160 }}
              >
                <MenuItem value="">Any</MenuItem>
                {CREDIBILITY_OPTIONS.map((option) => (
                  <MenuItem key={option.value} value={option.value}>
                    {option.label}
                  </MenuItem>
                ))}
              </TextField>
              <TextField
                label="Min score"
                value={minScore}
                onChange={(e) => setMinScore(e.target.value)}
                sx={{ ...TOUCH_FIELD_SX, width: 120 }}
              />
              <Button
                variant="outlined"
                onClick={() =>
                  setApplied({
                    q,
                    paddy_type: paddyType,
                    moisture_pct: moisture,
                    min_credibility_score: minScore,
                    payment_terms: terms,
                    credibility_rating: rating,
                    includeInactive,
                  })
                }
              >
                Search
              </Button>
              <Button
                onClick={() => {
                  const next = !includeInactive;
                  setIncludeInactive(next);
                  setApplied((prev) => ({ ...prev, includeInactive: next }));
                }}
                color={includeInactive ? "primary" : "inherit"}
              >
                {includeInactive ? "Including inactive" : "Active only"}
              </Button>
            </Stack>
          </Stack>
        </Card>

        {listQuery.isLoading && (
          <Box sx={{ display: "flex", justifyContent: "center", py: 4 }}>
            <CircularProgress />
          </Box>
        )}
        {listQuery.isError && (
          <Alert severity="error">
            {listQuery.error instanceof Error ? listQuery.error.message : "Could not load millers"}
          </Alert>
        )}
        {!listQuery.isLoading && rows.length === 0 && !listQuery.isError && (
          <Alert severity="info">No millers match this search. Add one, or widen the filters.</Alert>
        )}

        {rows.length > 0 && (
          <TableContainer component={Card} sx={{ overflowX: "auto" }}>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Miller</TableCell>
                  <TableCell>Contact</TableCell>
                  <TableCell>Paddy</TableCell>
                  <TableCell>Moisture</TableCell>
                  <TableCell>Terms</TableCell>
                  <TableCell>Credibility</TableCell>
                  <TableCell align="right">Received</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {rows.map((row) => {
                  const labels = locale === "te" && row.paddy_labels_te.length ? row.paddy_labels_te : row.paddy_labels;
                  return (
                    <TableRow key={row.id} hover>
                      <TableCell>
                        <Link href={`/rice-millers/${row.id}`}>
                          <Typography fontWeight={600}>
                            {pickBilingual(locale, row.name, row.name_te)}
                          </Typography>
                        </Link>
                        {!row.is_active && <Chip size="small" label="Inactive" />}
                      </TableCell>
                      <TableCell>
                        {row.phone ?? "—"}
                        {row.contact_person ? (
                          <Typography variant="body2" color="text.secondary">
                            {pickBilingual(locale, row.contact_person, row.contact_person_te)}
                          </Typography>
                        ) : null}
                      </TableCell>
                      <TableCell>{labels.length ? labels.join(", ") : "—"}</TableCell>
                      <TableCell>{moistureLabel(row)}</TableCell>
                      <TableCell>
                        {termLabel(row.payment_terms)}
                        {row.payment_terms === "custom" && row.payment_terms_custom ? (
                          <Typography variant="body2" color="text.secondary">
                            {row.payment_terms_custom}
                          </Typography>
                        ) : null}
                      </TableCell>
                      <TableCell>
                        {credibilityLabel(row.credibility_rating)}
                        {row.credibility_score ? ` · ${row.credibility_score}` : ""}
                        <Typography variant="body2" color="text.secondary">
                          {row.deduction_pattern_count} deduction
                          {row.deduction_pattern_count === 1 ? "" : "s"}
                        </Typography>
                      </TableCell>
                      <TableCell align="right">{formatInr(row.payments_received_inr)}</TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </TableContainer>
        )}
      </Stack>

      <PremiumDialog open={open} onClose={() => setOpen(false)} maxWidth="sm">
        <PremiumDialogTitle>Add rice miller</PremiumDialogTitle>
        <PremiumDialogContent>
          <Stack spacing={2} sx={{ pt: 1 }}>
            <TextField label="Name" required value={name} onChange={(e) => setName(e.target.value)} sx={TOUCH_FIELD_SX} />
            <TextField
              label="Name (Telugu)"
              value={nameTe}
              onChange={(e) => onTeluguChange(e.target.value)}
              sx={TOUCH_FIELD_SX}
            />
            <TextField
              label="Phone"
              value={phone}
              onChange={(e) => setPhone(sanitizePhoneInput(e.target.value))}
              inputProps={{ inputMode: "numeric", maxLength: 10 }}
              sx={TOUCH_FIELD_SX}
            />
            <TextField label="Contact person" value={contact} onChange={(e) => setContact(e.target.value)} sx={TOUCH_FIELD_SX} />
            <TextField
              select
              label="Payment terms"
              value={paymentTerms}
              onChange={(e) => setPaymentTerms(e.target.value)}
              sx={TOUCH_FIELD_SX}
            >
              <MenuItem value="">Not set</MenuItem>
              {PAYMENT_TERM_OPTIONS.map((option) => (
                <MenuItem key={option.value} value={option.value}>
                  {option.label}
                </MenuItem>
              ))}
            </TextField>
            {paymentTerms === "custom" && (
              <TextField
                label="Custom terms"
                required
                value={paymentCustom}
                onChange={(e) => setPaymentCustom(e.target.value)}
                sx={TOUCH_FIELD_SX}
              />
            )}
            <TextField
              select
              label="Credibility"
              value={credibility}
              onChange={(e) => setCredibility(e.target.value)}
              sx={TOUCH_FIELD_SX}
            >
              {CREDIBILITY_OPTIONS.map((option) => (
                <MenuItem key={option.value} value={option.value}>
                  {option.label}
                </MenuItem>
              ))}
            </TextField>
            <TextField
              label="Credibility score (0–100)"
              value={score}
              onChange={(e) => setScore(e.target.value)}
              sx={TOUCH_FIELD_SX}
            />
            {createMut.isError && (
              <Alert severity="error">
                {createMut.error instanceof Error ? createMut.error.message : "Could not save"}
              </Alert>
            )}
          </Stack>
        </PremiumDialogContent>
        <PremiumDialogActions>
          <PremiumButton variant="secondary" size="sm" onClick={() => setOpen(false)}>
            Cancel
          </PremiumButton>
          <PremiumButton
            onClick={() => createMut.mutate()}
            disabled={!name.trim() || (paymentTerms === "custom" && !paymentCustom.trim()) || createMut.isPending}
          >
            {createMut.isPending ? "Saving…" : "Save"}
          </PremiumButton>
        </PremiumDialogActions>
      </PremiumDialog>
    </MuiPageShell>
  );
}
