"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ChevronDown,
  Cpu,
  LogIn,
  LogOut,
  Palette,
  Plug,
  Settings,
  UserPlus,
  UserRound,
} from "lucide-react";

import { useAuth } from "@/components/providers/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useToast } from "@/components/ui/toast";

function initials(name: string): string {
  const value = name.trim();
  if (!value) return "RM";
  return value
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

function UserMenu() {
  const router = useRouter();
  const { user, isLoading, isAuthenticated, logout } = useAuth();
  const { toast } = useToast();
  const displayName = user?.full_name || user?.email || "Guest";
  const avatar = initials(user?.full_name || user?.email || "RepoMind");

  async function handleLogout() {
    try {
      await logout();
      toast({ title: "Signed out", description: "Your session has ended." });
      router.replace("/auth/login");
      router.refresh();
    } catch (error) {
      toast({
        title: "Sign out failed",
        description: error instanceof Error ? error.message : "Unable to end this session.",
      });
    }
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="sm"
          className="h-8 gap-1.5 px-1.5 sm:px-2"
          aria-label="Open account menu"
        >
          <span
            aria-hidden="true"
            className="flex size-6 shrink-0 items-center justify-center rounded-full border border-border-strong bg-muted text-[10px] font-semibold text-foreground"
          >
            {avatar}
          </span>
          <span className="hidden max-w-28 truncate text-xs font-medium text-foreground lg:inline">
            {isLoading ? "Loading…" : displayName}
          </span>
          <ChevronDown aria-hidden="true" className="size-3.5 text-muted-foreground" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-72">
        <DropdownMenuLabel className="p-2 tracking-normal normal-case">
          <span className="flex items-center gap-2.5">
            <span
              aria-hidden="true"
              className="flex size-8 shrink-0 items-center justify-center rounded-full border border-border-strong bg-muted text-xs font-semibold text-foreground"
            >
              {avatar}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-medium text-foreground normal-case">
                {displayName}
              </span>
              <span className="block truncate text-xs font-normal text-muted-foreground">
                {user?.email ?? (isLoading ? "Checking session…" : "Not signed in")}
              </span>
            </span>
          </span>
          <span className="mt-2.5 flex items-center gap-2">
            <Badge variant="outline" className="text-[10px]">
              {isAuthenticated ? "Authenticated" : "Guest"}
            </Badge>
          </span>
        </DropdownMenuLabel>

        <DropdownMenuSeparator />

        {isAuthenticated ? (
          <>
            <DropdownMenuGroup>
              <DropdownMenuItem asChild>
                <Link href="/auth/account">
                  <UserRound aria-hidden="true" />
                  Account
                </Link>
              </DropdownMenuItem>
              <DropdownMenuItem asChild>
                <Link href="/settings">
                  <Settings aria-hidden="true" />
                  Workspace settings
                </Link>
              </DropdownMenuItem>
              <DropdownMenuItem asChild>
                <Link href="/settings/models">
                  <Cpu aria-hidden="true" />
                  Model routes
                </Link>
              </DropdownMenuItem>
              <DropdownMenuItem asChild>
                <Link href="/settings/integrations">
                  <Plug aria-hidden="true" />
                  Integrations
                </Link>
              </DropdownMenuItem>
              <DropdownMenuItem asChild>
                <Link href="/admin">
                  <UserRound aria-hidden="true" />
                  Organization admin
                </Link>
              </DropdownMenuItem>
              <DropdownMenuItem asChild>
                <Link href="/design-system">
                  <Palette aria-hidden="true" />
                  Design system
                </Link>
              </DropdownMenuItem>
            </DropdownMenuGroup>
            <DropdownMenuSeparator />
            <DropdownMenuItem onSelect={() => void handleLogout()}>
              <LogOut aria-hidden="true" />
              Sign out
            </DropdownMenuItem>
          </>
        ) : (
          <DropdownMenuGroup>
            <DropdownMenuItem asChild>
              <Link href="/auth/login">
                <LogIn aria-hidden="true" />
                Sign in
              </Link>
            </DropdownMenuItem>
            <DropdownMenuItem asChild>
              <Link href="/auth/register">
                <UserPlus aria-hidden="true" />
                Create account
              </Link>
            </DropdownMenuItem>
          </DropdownMenuGroup>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export { UserMenu };
