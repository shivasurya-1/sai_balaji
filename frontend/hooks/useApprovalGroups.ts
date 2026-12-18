"use client";

// Approval rules per group of employees: the groups (in the order they are tried), the dropdown options, the fallback role,
// and the two editors - a group's "who it covers" form and one workflow's levels. Every save goes to the server, which
// validates and audit-logs it; the list is refetched afterwards.

import { useState } from "react";
import { API } from "@/lib/api/endpoints";
import { useFetch } from "@/hooks/useFetch";
import clientApi from "@/lib/clientApi";
import { tr } from "@/lib/i18n/tr";
import { blankGroup, blankLevel, groupToForm, levelsProblem } from "@/lib/approvalGroups";
import type {
  ApprovalGroup, ApprovalGroupForm, ApprovalGroupPage, ApprovalRoutingSettings, GroupLevel, GroupWorkflowType, LevelsDraft,
} from "@/types/approvalGroups";

export interface GroupEditState { id: string | null; form: ApprovalGroupForm }

const messageOf = (err: unknown, fallback: string): string =>
  (err as { response?: { data?: { message?: string } } })?.response?.data?.message || fallback;

export function useApprovalGroups() {
  const groupsUrl = `${API.settings.approvalGroups.list}?page_size=100`;
  const groupsFetch = useFetch<ApprovalGroupPage>(groupsUrl);
  const routingFetch = useFetch<ApprovalRoutingSettings>(API.settings.approvalGroups.routing);
  const [groupEdit, setGroupEdit] = useState<GroupEditState | null>(null);
  const [levelsDraft, setLevelsDraft] = useState<LevelsDraft | null>(null);
  const [saving, setSaving] = useState(false);
  const [apiError, setApiError] = useState("");

  const results = groupsFetch.data?.results;
  const groups: ApprovalGroup[] = Array.isArray(results) ? results : [];
  const options = routingFetch.data?.options ?? null;

  async function run(action: () => Promise<unknown>, fallback: string, after: () => void): Promise<void> {
    setSaving(true);
    setApiError("");
    try {
      await action();
      after();
      groupsFetch.refetch();
    } catch (err: unknown) {
      setApiError(messageOf(err, tr(fallback)));
    }
    setSaving(false);
  }

  const openNewGroup = () => { setApiError(""); setGroupEdit({ id: null, form: blankGroup((groups.at(-1)?.priority ?? 0) + 10) }); };
  const openGroup = (group: ApprovalGroup) => { setApiError(""); setGroupEdit({ id: group.id, form: groupToForm(group) }); };
  const changeGroup = (patch: Partial<ApprovalGroupForm>) => setGroupEdit(previous => previous ? { ...previous, form: { ...previous.form, ...patch } } : previous);

  function saveGroup() {
    if (!groupEdit) return Promise.resolve();
    const { id, form } = groupEdit;
    const request = id ? () => clientApi.patch(API.settings.approvalGroups.detail(id), form) : () => clientApi.post(API.settings.approvalGroups.list, form);
    return run(request, "Could not save the group.", () => setGroupEdit(null));
  }

  function deleteGroup(group: ApprovalGroup) {
    return run(() => clientApi.delete(API.settings.approvalGroups.detail(group.id)), "Could not delete the group.", () => setGroupEdit(null));
  }

  function openLevels(group: ApprovalGroup, workflow: GroupWorkflowType) {
    setApiError("");
    const rows = group.levels[workflow] ?? [];
    setLevelsDraft({ groupId: group.id, groupName: group.name, workflow, rows: rows.length ? rows.map(row => ({ ...row })) : [blankLevel(1)] });
  }

  function changeLevel(index: number, patch: Partial<GroupLevel>) {
    setLevelsDraft(previous => previous ? { ...previous, rows: previous.rows.map((row, at) => at === index ? { ...row, ...patch } : row) } : previous);
  }

  const addLevel = () => setLevelsDraft(previous => previous ? { ...previous, rows: [...previous.rows, blankLevel(previous.rows.length + 1)] } : previous);
  const removeLevel = (index: number) => setLevelsDraft(previous => previous
    ? { ...previous, rows: previous.rows.filter((_, at) => at !== index).map((row, at) => ({ ...row, level: at + 1 })) }
    : previous);

  function saveLevels(clearAll = false) {
    if (!levelsDraft) return Promise.resolve();
    const rows = clearAll ? [] : levelsDraft.rows;
    const problem = levelsProblem(rows);
    if (problem) { setApiError(tr(problem)); return Promise.resolve(); }
    const body = { workflow_type: levelsDraft.workflow, levels: rows.map(row => ({
      level: row.level, approver_kind: row.approver_kind, approver_user: row.approver_user,
      approver_position: row.approver_position, approver_template: row.approver_template, is_inform_only: row.is_inform_only,
    })) };
    return run(() => clientApi.put(API.settings.approvalGroups.levels(levelsDraft.groupId), body), "Could not save the levels.", () => setLevelsDraft(null));
  }

  function saveFallback(templateId: string) {
    return run(() => clientApi.patch(API.settings.approvalGroups.routing, { fallback_template: templateId || null }), "Could not save the fallback.", routingFetch.refetch);
  }

  return {
    groups, options, fallbackTemplate: routingFetch.data?.fallback_template ?? "", loading: groupsFetch.loading || routingFetch.loading,
    error: groupsFetch.error, saving, apiError, groupEdit, levelsDraft,
    openNewGroup, openGroup, changeGroup, closeGroup: () => setGroupEdit(null), saveGroup, deleteGroup,
    openLevels, changeLevel, addLevel, removeLevel, closeLevels: () => setLevelsDraft(null), saveLevels, saveFallback,
  };
}

export type ApprovalGroupsState = ReturnType<typeof useApprovalGroups>;
