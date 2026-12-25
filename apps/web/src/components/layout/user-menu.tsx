"use client";

import Link from "next/link";
import { ChevronDown, Cpu, LogIn, Palette, Plug, Settings, UserCog } from "lucide-react";

import { usePreviewSession, type PreviewAccess } from "@/components/providers/preview-session";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useToast } from "@/components/ui/toast";

const ACCESS_LABEL: Record<PreviewAccess, string> = {
  admin: "Admin preview",
  member: "Member preview",
  "signed-out": "Signed out",
};

function isPreviewAccess(value: string): value is PreviewAccess {
  return value === "admin" || value === "member" || value === "signed-out";
}

function UserMenu() {
  const { access, setAccess, displayName, email } = usePreviewSession();
  const { toast } = useToast();

  const handleAccessChange = (value: string) => {
    if (!isPreviewAccess(value) || value === access) return;
    setAccess(value);
    if (value === "signed-out") {
      toast({
        variant: "info",
        title: "Preview signed out",
        description: "Protected routes now show the sign-in placeholder.",
      });
    } else if (value === "member") {
      toast({
        title: "Member preview enabled",
        description: "Admin-only routes now show the role placeholder.",
      });
    } else {
      toast({
        title: "Admin preview enabled",
        description: "Protected settings, security and admin routes are available.",
      });
    }
  };

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="sm"
          className="h-8 gap-1.5 px-1.5 sm:px-2"
          aria-label="Open account and preview access menu"
        >
          <span
            aria-hidden="true"
            className="flex size-6 shrink-0 items-center justify-center rounded-full border border-border-strong bg-muted text-[10px] font-semibold text-foreground"
          >
            PO
          </span>
          <span className="hidden max-w-28 truncate text-xs font-medium text-foreground lg:inline">
            {displayName}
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
              PO
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-medium text-foreground normal-case">
                {displayName}
              </span>
              <span className="block truncate text-xs font-normal text-muted-foreground">
                {email}
              </span>
            </span>
          </span>
          <span className="mt-2.5 flex items-center gap-2">
            <Badge variant="outline" className="text-[10px]">
              Preview session
            </Badge>
            <span className="text-[11px] font-normal text-muted-foreground normal-case">
              {ACCESS_LABEL[access]}
            </span>
          </span>
        </DropdownMenuLabel>

        <DropdownMenuSeparator />

        <DropdownMenuGroup>
          <DropdownMenuItem asChild>
            <Link href="/auth/login">
              <LogIn aria-hidden="true" />
              Sign in
            </Link>
          </DropdownMenuItem>
          <DropdownMenuItem asChild>
            <Link href="/auth/account">
              <UserCog aria-hidden="true" />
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
              <UserCog aria-hidden="true" />
              Admin preview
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

        <DropdownMenuLabel>Preview access</DropdownMenuLabel>
        <DropdownMenuRadioGroup value={access} onValueChange={handleAccessChange}>
          <DropdownMenuRadioItem value="admin">Admin preview</DropdownMenuRadioItem>
          <DropdownMenuRadioItem value="member">Member preview</DropdownMenuRadioItem>
          <DropdownMenuRadioItem value="signed-out">Signed out</DropdownMenuRadioItem>
        </DropdownMenuRadioGroup>

        <DropdownMenuSeparator />
        <p className="px-2 py-1.5 text-[11px] leading-4 text-muted-foreground">
          Access is local preview state for route guards. It is not real authentication.
        </p>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export { UserMenu };
