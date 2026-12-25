import type { Metadata } from "next";

import { ForgotPasswordView } from "@/app/auth/forgot-password/forgot-password-view";

export const metadata: Metadata = {
  title: "Forgot password",
};

export default function ForgotPasswordPage() {
  return <ForgotPasswordView />;
}
