/**
 * Role model shared across the web app. The backend already distinguishes
 * candidate / recruiter / reviewer / admin; this centralizes how the frontend
 * groups those roles, where each role "lives", and how it is labeled.
 */
export type AccountRole = "candidate" | "recruiter" | "reviewer" | "admin";

/** Who may use the candidate (interviewee) workspace. */
export const CANDIDATE_ROLES: AccountRole[] = ["candidate", "admin"];

/** Who may use the recruiter / reviewer (interviewer) workspace. */
export const RECRUITER_ROLES: AccountRole[] = ["recruiter", "reviewer", "admin"];

/** Internal / build tooling. */
export const ADMIN_ROLES: AccountRole[] = ["admin"];

/** Everyone who is signed in. */
export const ALL_ROLES: AccountRole[] = [
  "candidate",
  "recruiter",
  "reviewer",
  "admin",
];

export function isRecruiterSide(role: string | undefined): boolean {
  return role === "recruiter" || role === "reviewer";
}

/** The landing route a given role should be sent to after auth. */
export function roleHome(role: string | undefined): string {
  return isRecruiterSide(role) ? "/recruiter" : "/dashboard";
}

export function hasRole(
  role: string | undefined,
  allowed: AccountRole[],
): boolean {
  return !!role && allowed.includes(role as AccountRole);
}

export function roleLabel(role: string | undefined): string {
  switch (role) {
    case "recruiter":
      return "Recruiter";
    case "reviewer":
      return "Reviewer";
    case "admin":
      return "Administrator";
    default:
      return "Candidate";
  }
}

/** Short tag shown next to the workspace name in the sidebar. */
export function workspaceLabel(role: string | undefined): string {
  return isRecruiterSide(role) ? "Hiring workspace" : "Candidate workspace";
}
