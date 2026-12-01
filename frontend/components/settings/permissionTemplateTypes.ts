import type { DataScope } from "@/types/orgStructure";

export interface PermissionTemplate {
  id:                   string;
  name:                 string;
  description:          string;
  can_manage_team:      boolean;
  can_manage_branch:    boolean;
  data_scope:           DataScope;
  permission_codenames: string[];
  position_count:       number;
  created_at:           string;
  updated_at:           string;
}
