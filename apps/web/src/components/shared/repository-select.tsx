"use client";

import { Select } from "@/components/ui/select";
import type { RepoOption } from "@/lib/use-repositories";

interface RepositorySelectProps {
  options: RepoOption[];
  value: string;
  onChange: (value: string) => void;
  label?: string;
  className?: string;
}

export function RepositorySelect({
  options,
  value,
  onChange,
  label = "Repository",
  className,
}: RepositorySelectProps) {
  return (
    <Select
      aria-label={label}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      className={className}
    >
      {options.length === 0 && <option value="">No repositories</option>}
      {options.map((option) => (
        <option key={option.id} value={option.id}>
          {option.organizationName} / {option.workspaceName} / {option.name}
        </option>
      ))}
    </Select>
  );
}
