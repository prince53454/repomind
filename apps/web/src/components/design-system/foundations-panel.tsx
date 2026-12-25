import { Card, CardContent } from "@/components/ui/card";
import { Section, SectionHeader } from "@/components/layout/page";
import { cn } from "@/lib/utils";

const COLOR_TOKENS = [
  { name: "--background", label: "Background", className: "bg-background", use: "App canvas" },
  { name: "--sidebar", label: "Sidebar", className: "bg-sidebar", use: "Navigation rail" },
  { name: "--card", label: "Card", className: "bg-card", use: "Primary surface" },
  { name: "--popover", label: "Popover", className: "bg-popover", use: "Menus and dialogs" },
  { name: "--field", label: "Field", className: "bg-field", use: "Input surface" },
  { name: "--muted", label: "Muted", className: "bg-muted", use: "Subtle fills" },
  { name: "--primary", label: "Primary", className: "bg-primary", use: "High emphasis action" },
  { name: "--brand", label: "Brand", className: "bg-brand", use: "Focus and active states" },
  { name: "--success", label: "Success", className: "bg-success", use: "Healthy and positive" },
  { name: "--warning", label: "Warning", className: "bg-warning", use: "Degraded and attention" },
  { name: "--danger", label: "Danger", className: "bg-danger", use: "Failure and destructive" },
  { name: "--info", label: "Info", className: "bg-info", use: "Neutral information" },
];

const TYPE_SPECIMENS = [
  {
    name: "Display",
    meta: "Geist Sans · 36px / 600",
    className: "text-3xl font-semibold tracking-[-0.03em] text-foreground sm:text-4xl",
    sample: "Developer intelligence, with clarity.",
  },
  {
    name: "Heading",
    meta: "Geist Sans · 24px / 600",
    className: "text-2xl font-semibold tracking-[-0.025em] text-foreground",
    sample: "Workspace overview",
  },
  {
    name: "Subheading",
    meta: "Geist Sans · 16px / 600",
    className: "text-base font-semibold tracking-tight text-foreground",
    sample: "Foundation inventory",
  },
  {
    name: "Body",
    meta: "Geist Sans · 15px / 24px",
    className: "text-[0.9375rem] leading-6 text-foreground",
    sample: "Clear hierarchy helps engineers scan status, ownership and next steps without noise.",
  },
  {
    name: "Caption",
    meta: "Geist Sans · 12px / 16px",
    className: "text-xs leading-4 text-muted-foreground",
    sample: "Secondary metadata and helper copy.",
  },
  {
    name: "Eyebrow",
    meta: "Geist Sans · 11px / 500",
    className: "text-[11px] font-medium tracking-[0.16em] text-muted-foreground uppercase",
    sample: "Local workspace",
  },
  {
    name: "Mono",
    meta: "Geist Mono · 13px / 20px",
    className: "font-mono text-[13px] leading-5 text-foreground",
    sample: "GET /api/v1/health/ready",
  },
];

const SPACING_SCALE = [
  { token: "1", px: 4, className: "w-1" },
  { token: "2", px: 8, className: "w-2" },
  { token: "3", px: 12, className: "w-3" },
  { token: "4", px: 16, className: "w-4" },
  { token: "6", px: 24, className: "w-6" },
  { token: "8", px: 32, className: "w-8" },
  { token: "12", px: 48, className: "w-12" },
  { token: "16", px: 64, className: "w-16" },
];

const RADIUS_SCALE = [
  { name: "md", label: "8px", className: "rounded-md" },
  { name: "lg", label: "10px", className: "rounded-lg" },
  { name: "xl", label: "14px", className: "rounded-xl" },
  { name: "2xl", label: "18px", className: "rounded-2xl" },
];

const GRID_COLUMNS = Array.from({ length: 12 }, (_, index) => index);

function FoundationsPanel() {
  return (
    <div className="space-y-8">
      <Section>
        <SectionHeader
          title="Color tokens"
          description="Semantic roles replace raw colors. Every component reads these tokens, so the dark and light themes stay consistent."
        />
        <Card className="py-5">
          <CardContent className="px-5">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-6">
              {COLOR_TOKENS.map((token) => (
                <div
                  key={token.name}
                  className="overflow-hidden rounded-lg border border-border bg-background"
                >
                  <div className={cn("h-14 w-full border-b border-border", token.className)} />
                  <div className="space-y-0.5 p-2.5">
                    <p className="text-xs font-medium text-foreground">{token.label}</p>
                    <p className="font-mono text-[10px] text-muted-foreground">{token.name}</p>
                    <p className="pt-0.5 text-[11px] leading-4 text-muted-foreground">
                      {token.use}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </Section>

      <Section>
        <SectionHeader
          title="Typography scale"
          description="Geist Sans for interface copy and Geist Mono for code, identifiers and metrics. Headings are tightly tracked; body copy keeps a relaxed line height."
        />
        <Card className="py-5">
          <CardContent className="px-5">
            <div className="divide-y divide-border">
              {TYPE_SPECIMENS.map((specimen) => (
                <div
                  key={specimen.name}
                  className="grid gap-2 py-4 first:pt-0 last:pb-0 md:grid-cols-[10rem_minmax(0,1fr)] md:items-baseline md:gap-6"
                >
                  <div className="space-y-1">
                    <p className="text-xs font-medium text-foreground">{specimen.name}</p>
                    <p className="font-mono text-[10px] text-muted-foreground">{specimen.meta}</p>
                  </div>
                  <p className={specimen.className}>{specimen.sample}</p>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </Section>

      <Section>
        <SectionHeader
          title="Spacing, radius and layout grid"
          description="A 4px base unit keeps rhythm predictable. Cards and overlays share one radius family, and pages align to a 4 / 8 / 12 column grid."
        />
        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="py-5">
            <CardContent className="space-y-4 px-5">
              <div className="space-y-1">
                <h3 className="text-sm font-semibold tracking-tight text-foreground">
                  Spacing scale
                </h3>
                <p className="text-sm leading-6 text-muted-foreground">
                  Use scale steps for padding, gaps and section spacing. Do not mix arbitrary
                  values.
                </p>
              </div>
              <dl className="space-y-2.5">
                {SPACING_SCALE.map((step) => (
                  <div key={step.token} className="flex items-center gap-3">
                    <dt className="w-16 font-mono text-[11px] text-muted-foreground">
                      space-{step.token}
                    </dt>
                    <dd className="flex flex-1 items-center gap-3">
                      <div className="flex h-5 items-center">
                        <div
                          className={cn("h-1.5 rounded-full bg-brand/70", step.className)}
                          aria-hidden="true"
                        />
                      </div>
                      <span className="font-mono text-[11px] text-muted-foreground">
                        {step.px}px
                      </span>
                    </dd>
                  </div>
                ))}
              </dl>
            </CardContent>
          </Card>

          <Card className="py-5">
            <CardContent className="space-y-5 px-5">
              <div className="space-y-1">
                <h3 className="text-sm font-semibold tracking-tight text-foreground">
                  Layout grid and radius
                </h3>
                <p className="text-sm leading-6 text-muted-foreground">
                  The app shell uses a fixed sidebar and a fluid content area. Grids collapse in
                  steps and tables scroll horizontally on small screens.
                </p>
              </div>

              <div className="rounded-lg border border-border bg-muted/20 p-3">
                <div
                  aria-hidden="true"
                  className="grid grid-cols-4 gap-1.5 sm:grid-cols-8 lg:grid-cols-12"
                >
                  {GRID_COLUMNS.map((column) => (
                    <div
                      key={column}
                      className={cn(
                        "h-14 rounded-md border border-brand/20 bg-brand-subtle",
                        column >= 4 && "hidden sm:block",
                        column >= 8 && "hidden lg:block",
                      )}
                    />
                  ))}
                </div>
                <p className="mt-2.5 text-[11px] leading-4 text-muted-foreground">
                  4 columns · mobile &nbsp;|&nbsp; 8 · tablet &nbsp;|&nbsp; 12 · desktop
                  &nbsp;|&nbsp; 16–24px gutters
                </p>
              </div>

              <div className="grid grid-cols-4 gap-3">
                {RADIUS_SCALE.map((radius) => (
                  <div key={radius.name}>
                    <div
                      aria-hidden="true"
                      className={cn(
                        "h-12 border border-border-strong bg-muted/40",
                        radius.className,
                      )}
                    />
                    <p className="mt-1.5 font-mono text-[10px] text-muted-foreground">
                      {radius.name} · {radius.label}
                    </p>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>
      </Section>
    </div>
  );
}

export { FoundationsPanel };
