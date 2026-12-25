"use client";

import { useEffect, useId, useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { RotateCcw, ShieldCheck, SlidersHorizontal } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { StatusIndicator } from "@/components/ui/status-indicator";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/components/ui/toast";

interface FormValues {
  name: string;
  email: string;
  team: string;
  notes: string;
  confirmed: boolean;
}

type FieldName = "name" | "email" | "team" | "confirmed";
type FormErrors = Partial<Record<FieldName, string>>;

const TEAM_OPTIONS = ["Platform", "Frontend", "Backend", "Design"];
const FIELD_ORDER: FieldName[] = ["name", "email", "team", "confirmed"];

const INITIAL_VALUES: FormValues = {
  name: "",
  email: "",
  team: "",
  notes: "",
  confirmed: false,
};

function validate(values: FormValues): FormErrors {
  const errors: FormErrors = {};
  if (values.name.trim().length < 2) {
    errors.name = "Enter at least 2 characters.";
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(values.email.trim())) {
    errors.email = "Enter a valid email address.";
  }
  if (!values.team) {
    errors.team = "Choose a team.";
  }
  if (!values.confirmed) {
    errors.confirmed = "Confirm that you understand this preview.";
  }
  return errors;
}

function FormDemo() {
  const { toast } = useToast();
  const baseId = useId().replace(/:/g, "");
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const [values, setValues] = useState<FormValues>(INITIAL_VALUES);
  const [errors, setErrors] = useState<FormErrors>({});
  const [submitting, setSubmitting] = useState(false);
  const [validated, setValidated] = useState(false);

  useEffect(() => {
    return () => {
      if (timerRef.current) {
        clearTimeout(timerRef.current);
      }
    };
  }, []);

  const fieldId = (field: string) => `${baseId}-${field}`;
  const errorId = (field: FieldName) => `${baseId}-${field}-error`;

  function setField<K extends keyof FormValues>(field: K, value: FormValues[K]) {
    setValues((current) => ({ ...current, [field]: value }));
    setValidated(false);
    if (field !== "notes") {
      setErrors((current) => {
        const key = field as FieldName;
        if (!(key in current)) {
          return current;
        }
        const next = { ...current };
        delete next[key];
        return next;
      });
    }
  }

  function describedBy(field: FieldName, hasHint = false): string | undefined {
    const ids = [
      hasHint ? `${baseId}-${field}-hint` : null,
      errors[field] ? errorId(field) : null,
    ].filter((id): id is string => id !== null);
    return ids.length > 0 ? ids.join(" ") : undefined;
  }

  function fieldError(field: FieldName): ReactNode {
    const message = errors[field];
    if (!message) {
      return null;
    }
    return (
      <p id={errorId(field)} role="alert" className="text-xs leading-5 text-danger">
        {message}
      </p>
    );
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextErrors = validate(values);
    setErrors(nextErrors);

    const firstInvalid = FIELD_ORDER.find((field) => nextErrors[field]);
    if (firstInvalid) {
      document.getElementById(fieldId(firstInvalid))?.focus();
      return;
    }

    setSubmitting(true);
    timerRef.current = setTimeout(() => {
      setSubmitting(false);
      setValidated(true);
      toast({
        variant: "success",
        title: "Form validated",
        description: "The preview passed validation. Values stayed in this tab.",
      });
    }, 600);
  }

  function handleReset() {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
    }
    setValues(INITIAL_VALUES);
    setErrors({});
    setSubmitting(false);
    setValidated(false);
  }

  return (
    <Card className="overflow-hidden">
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <SlidersHorizontal
            aria-hidden="true"
            className="size-4 text-muted-foreground"
            strokeWidth={1.75}
          />
          Preview form
        </CardTitle>
        <CardDescription>
          Inputs, select, textarea and checkbox with inline validation and accessible error links.
          Nothing is sent or saved.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form noValidate onSubmit={handleSubmit} className="space-y-5">
          <div className="grid gap-5 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor={fieldId("name")}>
                Full name{" "}
                <span aria-hidden="true" className="text-danger">
                  *
                </span>
              </Label>
              <Input
                id={fieldId("name")}
                name="name"
                autoComplete="name"
                placeholder="Ada Lovelace"
                value={values.name}
                onChange={(event) => setField("name", event.target.value)}
                aria-required="true"
                aria-invalid={Boolean(errors.name)}
                aria-describedby={describedBy("name")}
              />
              {fieldError("name")}
            </div>

            <div className="space-y-2">
              <Label htmlFor={fieldId("email")}>
                Work email{" "}
                <span aria-hidden="true" className="text-danger">
                  *
                </span>
              </Label>
              <Input
                id={fieldId("email")}
                name="email"
                type="email"
                autoComplete="email"
                placeholder="ada@example.com"
                value={values.email}
                onChange={(event) => setField("email", event.target.value)}
                aria-required="true"
                aria-invalid={Boolean(errors.email)}
                aria-describedby={describedBy("email", true)}
              />
              <p id={`${baseId}-email-hint`} className="text-xs leading-5 text-muted-foreground">
                Checked in the browser only.
              </p>
              {fieldError("email")}
            </div>
          </div>

          <div className="space-y-2">
            <Label htmlFor={fieldId("team")}>
              Team{" "}
              <span aria-hidden="true" className="text-danger">
                *
              </span>
            </Label>
            <Select
              id={fieldId("team")}
              name="team"
              value={values.team}
              onChange={(event) => setField("team", event.target.value)}
              aria-required="true"
              aria-invalid={Boolean(errors.team)}
              aria-describedby={describedBy("team")}
            >
              <option value="" disabled>
                Select a team
              </option>
              {TEAM_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </Select>
            {fieldError("team")}
          </div>

          <div className="space-y-2">
            <Label htmlFor={fieldId("notes")}>
              Notes <span className="font-normal text-muted-foreground">(optional)</span>
            </Label>
            <Textarea
              id={fieldId("notes")}
              name="notes"
              rows={3}
              placeholder="Add context for this preview..."
              value={values.notes}
              onChange={(event) => setField("notes", event.target.value)}
            />
          </div>

          <div className="space-y-2">
            <div className="flex items-start gap-2.5">
              <Checkbox
                id={fieldId("confirmed")}
                checked={values.confirmed}
                onCheckedChange={(checked) => setField("confirmed", checked === true)}
                aria-invalid={Boolean(errors.confirmed)}
                aria-describedby={describedBy("confirmed")}
                className="mt-0.5"
              />
              <Label
                htmlFor={fieldId("confirmed")}
                className="text-sm leading-5 font-normal text-muted-foreground"
              >
                I understand this is a local preview. Nothing is sent or saved.
              </Label>
            </div>
            {fieldError("confirmed")}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4">
            <div className="min-h-5">
              {validated ? (
                <div className="flex flex-wrap items-center gap-2">
                  <StatusIndicator variant="success" label="Preview validated" />
                  <span className="text-xs text-muted-foreground">Nothing was saved.</span>
                </div>
              ) : (
                <p className="text-xs leading-5 text-muted-foreground">
                  Preview only. Values stay in this browser tab.
                </p>
              )}
            </div>
            <div className="flex items-center gap-2">
              <Button type="button" variant="ghost" size="sm" onClick={handleReset}>
                <RotateCcw aria-hidden="true" className="size-3.5" />
                Reset
              </Button>
              <Button type="submit" size="sm" loading={submitting}>
                <ShieldCheck aria-hidden="true" className="size-3.5" />
                Validate preview
              </Button>
            </div>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

export { FormDemo };
