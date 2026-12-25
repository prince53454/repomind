"use client";

import { useState } from "react";
import Link from "next/link";
import { KeyRound } from "lucide-react";

import { useAuth } from "@/components/providers/auth-provider";
import { useToast } from "@/components/ui/toast";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

function ForgotPasswordView() {
  const { requestPasswordReset } = useAuth();
  const { toast } = useToast();
  const [email, setEmail] = useState("");
  const [resetToken, setResetToken] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      const result = await requestPasswordReset(email);
      setResetToken(result.resetToken);
      toast({
        title: "Reset requested",
        description: result.resetToken
          ? "Development reset token returned."
          : "If the account exists, an email was sent.",
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to request reset.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="mx-auto flex w-full max-w-md flex-col gap-4">
      <Card>
        <CardHeader>
          <CardTitle className="text-xl">Forgot password</CardTitle>
          <CardDescription>Request a password reset token.</CardDescription>
        </CardHeader>
        <CardContent>
          {resetToken ? (
            <div className="space-y-3">
              <p className="break-all rounded-lg border border-border bg-muted/30 px-3 py-2 font-mono text-xs">
                {resetToken}
              </p>
              <Button asChild className="w-full">
                <Link href={`/auth/reset-password?token=${encodeURIComponent(resetToken)}`}>
                  Reset password
                </Link>
              </Button>
            </div>
          ) : (
            <form className="space-y-4" onSubmit={handleSubmit}>
              <div className="space-y-1.5">
                <Label htmlFor="reset-email">Email</Label>
                <Input
                  id="reset-email"
                  type="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  required
                />
              </div>
              {error ? (
                <p className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                  {error}
                </p>
              ) : null}
              <Button type="submit" className="w-full" disabled={isSubmitting}>
                <KeyRound aria-hidden="true" className="size-3.5" />
                {isSubmitting ? "Requesting..." : "Request reset"}
              </Button>
            </form>
          )}
        </CardContent>
      </Card>
      <p className="text-center text-sm">
        <Link href="/auth/login" className="text-primary hover:underline">
          Back to sign in
        </Link>
      </p>
    </div>
  );
}

export { ForgotPasswordView };
