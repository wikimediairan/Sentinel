import { useToast } from "@wikimedia/codex";
import { defineStore } from "pinia";

type CodexToast = ReturnType<typeof useToast>;

let codexToast: CodexToast | null = null;

/** Call once from App.vue setup so the store can delegate to Codex toasts. */
export function bindCodexToast(): CodexToast {
  if (!codexToast) {
    codexToast = useToast();
  }
  return codexToast;
}

function toast(): CodexToast {
  if (!codexToast) {
    bindCodexToast();
  }
  return codexToast!;
}

export const useToastStore = defineStore("toast", () => {
  function success(message: string) {
    return toast().success(message);
  }

  function error(message: string) {
    return toast().error(message, { autoDismiss: 6000 });
  }

  function info(message: string) {
    return toast().info(message);
  }

  return { success, error, info };
});