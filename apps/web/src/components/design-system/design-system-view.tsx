"use client";

import { Blocks, Layers, Palette } from "lucide-react";

import { ComponentsPanel } from "@/components/design-system/components-panel";
import { FeedbackPanel } from "@/components/design-system/feedback-panel";
import { FoundationsPanel } from "@/components/design-system/foundations-panel";
import { Page, PageHeader } from "@/components/layout/page";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

function DesignSystemView() {
  return (
    <Page>
      <PageHeader
        eyebrow="Design system"
        title="RepoMind interface system"
        description="Semantic tokens, reusable components and accessible interaction patterns for a premium developer intelligence platform. Use the theme menu in the top bar to check every surface in dark and light mode."
        actions={
          <>
            <Badge variant="outline" className="h-8 px-3 text-xs">
              Dark + light
            </Badge>
            <Badge variant="brand" className="h-8 px-3 text-xs">
              v0.1.0
            </Badge>
          </>
        }
      />

      <Tabs defaultValue="foundations">
        <TabsList aria-label="Design system sections" className="w-full sm:w-fit">
          <TabsTrigger value="foundations">
            <Palette aria-hidden="true" />
            Foundations
          </TabsTrigger>
          <TabsTrigger value="components">
            <Blocks aria-hidden="true" />
            Components
          </TabsTrigger>
          <TabsTrigger value="feedback">
            <Layers aria-hidden="true" />
            Feedback &amp; states
          </TabsTrigger>
        </TabsList>

        <TabsContent value="foundations">
          <FoundationsPanel />
        </TabsContent>
        <TabsContent value="components">
          <ComponentsPanel />
        </TabsContent>
        <TabsContent value="feedback">
          <FeedbackPanel />
        </TabsContent>
      </Tabs>
    </Page>
  );
}

export { DesignSystemView };
