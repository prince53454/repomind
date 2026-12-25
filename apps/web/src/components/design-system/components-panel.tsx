"use client";

import { useEffect, useRef, useState } from "react";
import { Plus } from "lucide-react";

import { ComponentTable } from "@/components/design-system/component-table";
import { FormDemo } from "@/components/design-system/form-demo";
import { OverlaysDemo } from "@/components/design-system/overlays-demo";
import { Section, SectionHeader } from "@/components/layout/page";
import { Badge, type BadgeProps } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useToast } from "@/components/ui/toast";

type BadgeVariant = NonNullable<BadgeProps["variant"]>;

const BADGE_ITEMS: { label: string; variant: BadgeVariant }[] = [
  { label: "Default", variant: "default" },
  { label: "Secondary", variant: "secondary" },
  { label: "Outline", variant: "outline" },
  { label: "Brand", variant: "brand" },
  { label: "Success", variant: "success" },
  { label: "Warning", variant: "warning" },
  { label: "Danger", variant: "danger" },
  { label: "Info", variant: "info" },
];

function ComponentsPanel() {
  const { toast } = useToast();
  const [running, setRunning] = useState(false);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) {
        clearTimeout(timerRef.current);
      }
    };
  }, []);

  function notifyButton(label: string) {
    toast({
      variant: "default",
      title: "Button pressed",
      description: `The ${label} variant works. This preview has no side effects.`,
    });
  }

  function runAsyncAction() {
    setRunning(true);
    if (timerRef.current) {
      clearTimeout(timerRef.current);
    }
    timerRef.current = setTimeout(() => {
      setRunning(false);
      toast({
        variant: "success",
        title: "Action complete",
        description: "The button loading state finished after a short delay.",
      });
    }, 900);
  }

  return (
    <div className="space-y-8">
      <Section>
        <SectionHeader
          title="Buttons and badges"
          description="One button family covers every emphasis level. Buttons keep a visible focus ring, a short press motion and a clear disabled state."
        />
        <Card className="py-5">
          <CardContent className="space-y-6 px-5">
            <div className="space-y-3">
              <p className="text-[11px] font-medium tracking-[0.12em] text-muted-foreground uppercase">
                Variants
              </p>
              <div className="flex flex-wrap items-center gap-2">
                <Button onClick={() => notifyButton("Primary")}>Primary</Button>
                <Button variant="brand" onClick={() => notifyButton("Brand")}>
                  Brand
                </Button>
                <Button variant="secondary" onClick={() => notifyButton("Secondary")}>
                  Secondary
                </Button>
                <Button variant="outline" onClick={() => notifyButton("Outline")}>
                  Outline
                </Button>
                <Button variant="ghost" onClick={() => notifyButton("Ghost")}>
                  Ghost
                </Button>
                <Button variant="destructive" onClick={() => notifyButton("Destructive")}>
                  Destructive
                </Button>
                <Button variant="link" onClick={() => notifyButton("Link")}>
                  Link
                </Button>
              </div>
            </div>

            <div className="space-y-3 border-t border-border pt-5">
              <p className="text-[11px] font-medium tracking-[0.12em] text-muted-foreground uppercase">
                Sizes and states
              </p>
              <div className="flex flex-wrap items-center gap-2">
                <Button variant="outline" size="sm" onClick={() => notifyButton("Small")}>
                  Small
                </Button>
                <Button variant="outline" onClick={() => notifyButton("Default size")}>
                  Default
                </Button>
                <Button variant="outline" size="lg" onClick={() => notifyButton("Large")}>
                  Large
                </Button>
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Button
                      variant="outline"
                      size="icon"
                      aria-label="Icon button"
                      onClick={() => notifyButton("Icon")}
                    >
                      <Plus aria-hidden="true" className="size-4" />
                    </Button>
                  </TooltipTrigger>
                  <TooltipContent side="top">Icon buttons keep an accessible label</TooltipContent>
                </Tooltip>
                <Button variant="outline" disabled>
                  Disabled
                </Button>
                <Button loading={running} onClick={runAsyncAction}>
                  Run async action
                </Button>
              </div>
            </div>

            <div className="space-y-3 border-t border-border pt-5">
              <p className="text-[11px] font-medium tracking-[0.12em] text-muted-foreground uppercase">
                Badge tones
              </p>
              <div className="flex flex-wrap items-center gap-2">
                {BADGE_ITEMS.map((item) => (
                  <Badge key={item.variant} variant={item.variant}>
                    {item.label}
                  </Badge>
                ))}
              </div>
            </div>
          </CardContent>
        </Card>
      </Section>

      <Section>
        <SectionHeader
          title="Inputs and forms"
          description="Fields use a recessed surface, subtle border and a brand focus ring. Error text is linked to its control with aria-describedby."
        />
        <FormDemo />
      </Section>

      <Section>
        <SectionHeader
          title="Dropdowns, modals and tooltips"
          description="Overlays share elevated surfaces, small borders and short entrance motion. All of them close with Escape."
        />
        <OverlaysDemo />
      </Section>

      <Section>
        <SectionHeader
          title="Tables"
          description="Tables stay readable on small screens with horizontal scroll and hidden secondary columns. Row menus and the details dialog are live."
        />
        <ComponentTable />
      </Section>
    </div>
  );
}

export { ComponentsPanel };
