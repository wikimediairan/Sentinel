import { createRouter, createWebHistory } from "vue-router";

import { useAuthStore } from "@/stores/auth";
import AdminView from "@/views/AdminView.vue";
import DashboardView from "@/views/DashboardView.vue";
import LoginView from "@/views/LoginView.vue";
import PendingView from "@/views/PendingView.vue";
import SettingsView from "@/views/SettingsView.vue";
import SuspendedView from "@/views/SuspendedView.vue";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", name: "dashboard", component: DashboardView },
    { path: "/login", name: "login", component: LoginView },
    { path: "/pending", name: "pending", component: PendingView },
    { path: "/suspended", name: "suspended", component: SuspendedView },
    { path: "/settings", name: "settings", component: SettingsView },
    { path: "/admin", name: "admin", component: AdminView },
  ],
});

function homeRouteForUser(user: NonNullable<ReturnType<typeof useAuthStore>["user"]>) {
  if (user.status === "pending_approval") return { name: "pending" as const };
  return { name: "dashboard" as const };
}

router.beforeEach(async (to) => {
  const auth = useAuthStore();
  await auth.ensureAuth();

  const isLoggedIn = !!auth.user;

  if (isLoggedIn && to.name === "login") {
    return homeRouteForUser(auth.user!);
  }

  if (!isLoggedIn && to.name !== "login") {
    return { name: "login" };
  }

  if (auth.user?.status === "pending_approval" && to.name !== "pending") {
    return { name: "pending" };
  }

  if (auth.user?.status === "suspended" && to.name !== "suspended") {
    return { name: "suspended" };
  }

  if (
    auth.user?.status !== "active" &&
    auth.user?.role !== "admin" &&
    to.name === "dashboard"
  ) {
    if (auth.user?.status === "pending_approval") return { name: "pending" };
    if (auth.user?.status === "suspended") return { name: "suspended" };
  }

  if (to.name === "admin" && auth.user?.role !== "admin") {
    return { name: "dashboard" };
  }

  return true;
});

export default router;