import { defineStore } from "pinia";
import { ref } from "vue";

import type { UserEdit } from "@/api/client";

function wsUrl(): string {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/api/feed/ws`;
}

export const useFeedStore = defineStore("feed", () => {
  const connected = ref(false);
  const newCount = ref(0);
  let socket: WebSocket | null = null;
  let onEditCallback: ((edit: UserEdit) => void) | null = null;
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

  function connect(onEdit?: (edit: UserEdit) => void) {
    if (onEdit) onEditCallback = onEdit;
    if (socket?.readyState === WebSocket.OPEN || socket?.readyState === WebSocket.CONNECTING) {
      return;
    }

    socket = new WebSocket(wsUrl());

    socket.onopen = () => {
      connected.value = true;
    };

    socket.onclose = () => {
      connected.value = false;
      socket = null;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      reconnectTimer = setTimeout(() => connect(), 5000);
    };

    socket.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === "connected") return;
        const edit = data as UserEdit;
        newCount.value += 1;
        onEditCallback?.(edit);
      } catch {
        /* ignore malformed messages */
      }
    };
  }

  function disconnect() {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    socket?.close();
    socket = null;
    connected.value = false;
  }

  function clearBadge() {
    newCount.value = 0;
  }

  return { connected, newCount, connect, disconnect, clearBadge };
});