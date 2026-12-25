"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { MailCheck } from "lucide-react";

import { useAuth } from "@/components/providers/auth-provider";
import { useToast } from "@/components/ui/toast";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

function VerifyEmailView() {
  const searchParams = useSearchParams();
  const { verifyEmail } = useAuth();
  const { toast } = useToast();
  const [token, setToken] = useState(searchParams.get("token") ?? "");
  const [status, setStatus] = useState<"idle" | "verifying" | "success" | "error">("idle");
  const [error, setError] = useState<string | null>(null);

  async function verify(value: string) {
    setStatus("verifying");
    setError(null);
    try {
      await verifyEmail(value);
      setStatus("success");
      toast({ title: "Email verified", description: "You can now sign in." });
    } catch (err) {
      setStatus("error");
      setError(err instanceof Error ? err.message : "Unable to verify email.");
    }
  }

  useEffect(() => {
    const initialToken = searchParams.get("token");
    if (initialToken) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      void verify(initialToken);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await verify(token);
  }

  return (
    <div className="mx-auto flex w-full max-w-md flex-col gap-4">
      <Card>
        <CardHeader>
          <CardTitle className="text-xl">Verify email</CardTitle>
          <CardDescription>Paste the verification token you received.</CardDescription>
        </CardHeader>
        <CardContent>
          {status === "success" ? (
            <div className="space-y-3">
              <p className="rounded-lg border border-success/30 bg-success/10 px-3 py-2 text-sm text-success">
                Email verified successfully.
              </p>
              <Button asChild className="w-full">
                <Link href="/auth/login">Sign in</Link>
              </Button>
            </div>
          ) : (
            <form className="space-y-4" onSubmit={handleSubmit}>
              <div className="space-y-1.5">
                <Label htmlFor="verify-token">Verification token</Label>
                <Input
                  id="verify-token"
                  value={token}
                  onChange={(event) => setToken(event.target.value)}
                  required
                />
              </div>
              {error ? (
                <p className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                  {error}
                </p>
              ) : null}
              <Button type="submit" className="w-full" disabled={status === "verifying"}>
                <MailCheck aria-hidden="true" className="size-3.5" />
                {status === "verifying" ? "Verifying..." : "Verify email"}
              </Button>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

export { VerifyEmailView };
