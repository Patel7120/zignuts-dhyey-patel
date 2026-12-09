import type { MeOut, ProjectSummary } from "./types";

/** Permission codes from docs/SPEC.md "RBAC". */
export type Permission =
  | "project.view_all"
  | "project.create"
  | "project.assign_manager"
  | "project.add_member.any"
  | "project.add_member.managed"
  | "project.be_manager"
  | "user.list"
  | "time.log"
  | "assistant.ask";

/**
 * The single gate for showing actions in the UI. Never compare role strings.
 * UX only: the backend is the security boundary.
 */
export function can(me: MeOut | null | undefined, perm: Permission): boolean {
  return !!me && me.permissions.includes(perm);
}

/** Add member: `.any`, or `.managed` while managing this project. */
export function canAddMember(me: MeOut | null | undefined, project: ProjectSummary): boolean {
  if (!me) return false;
  if (can(me, "project.add_member.any")) return true;
  return can(me, "project.add_member.managed") && project.manager?.id === me.id;
}
