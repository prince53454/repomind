import type { Metadata } from "next";

import { RegisterView } from "@/app/auth/register/register-view";

export const metadata: Metadata = {
  title: "Register",
};

export default function RegisterPage() {
  return <RegisterView />;
}
