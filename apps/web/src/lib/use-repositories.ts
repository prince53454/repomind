"use client";

import { useAsync, type AsyncState } from "./use-api";
import { api, type Organization, type Repository, type Workspace } from "./api-client";

export type RepoOption = {
  id: string;
  name: string;
  defaultBranch: string;
  organizationId: string;
  organizationName: string;
  workspaceId: string;
  workspaceName: string;
};

export async function loadRepoOptions(): Promise<RepoOption[]> {
  const orgs: Organization[] = await api.organizations();
  const options: RepoOption[] = [];
  for (const org of orgs) {
    const workspaces: Workspace[] = await api.workspaces(org.id);
    for (const ws of workspaces) {
      const repos: Repository[] = await api.repositories(org.id, ws.id);
      for (const repo of repos) {
        options.push({
          id: repo.id,
          name: repo.name,
          defaultBranch: repo.default_branch,
          organizationId: org.id,
          organizationName: org.name,
          workspaceId: ws.id,
          workspaceName: ws.name,
        });
      }
    }
  }
  return options;
}

export function useRepositoryOptions(): AsyncState<RepoOption[]> {
  return useAsync<RepoOption[]>(loadRepoOptions, []);
}
