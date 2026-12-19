"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/use-auth";
import { hasRole, roleHome, type AccountRole } from "@/lib/roles";

/**
 * Page guard that enforces the candidate / recruiter workflow split.
 *
 * - Not signed in  → /login
 * - Signed in, wrong role → that role's own home (candidates can't open the
 *   recruiter workspace, recruiters can't open the candidate workspace).
 *
 * Returns `authorized` so a page can hold rendering until the role is confirmed,
 * avoiding a flash of content the user will be redirected away from.
 */
export function useRoleGuard(allowed: AccountRole[]) {
  const router = useRouter();
  const { user, loading } = useAuth();
  const authorized = !!user && hasRole(user.role, allowed);

  useEffect(() => {
    if (loading) return;
    if (!user) {
      router.replace("/login");
      return;
    }
    if (!hasRole(user.role, allowed)) {
      router.replace(roleHome(user.role));
    }
  }, [loading, user, allowed, router]);

  return { user, loading, authorized };
}
