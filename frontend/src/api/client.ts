const API_BASE = "/api";

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = body.detail;
    const message =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail.map((d: { msg?: string }) => d.msg).join(", ")
          : detail?.message || response.statusText;
    throw new Error(message);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json();
}

export interface User {
  id: string;
  username: string;
  wiki_url: string;
  locale: string;
  role: "user" | "admin";
  status: "pending_approval" | "active" | "suspended" | "rejected";
  created_at: string;
  last_login: string | null;
}

export interface PendingStatus {
  status: User["status"];
  pending_count: number;
  queue_position: number | null;
}

export interface Bookmark {
  id: string;
  bookmark_type: "article" | "user" | "edit";
  wiki_url: string;
  target_id: string;
  target_url: string;
  title: string;
  tags: string[];
  collection_ids: string[];
  created_at: string;
  updated_at: string;
}

export interface Collection {
  id: string;
  name: string;
  description: string;
  is_shared: boolean;
  bookmark_count: number;
  is_owner: boolean;
  created_at: string;
  updated_at: string;
}

export interface Note {
  id: string;
  author_id: string;
  author_username: string;
  target_type: "article" | "user";
  target_wiki_url: string;
  target_id: string;
  content: string;
  status: string;
  parent_note_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface WikiOption {
  url: string;
  label: string;
}

export interface UserSettings {
  wiki_url: string;
  locale: string;
  supported_wikis: WikiOption[];
}

export interface AuditLog {
  id: string;
  admin_id: string;
  admin_username: string;
  action: string;
  target_type: string;
  target_id: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface UserEdit {
  revid: number;
  username: string;
  title: string;
  timestamp: string;
  comment: string;
  sizechange: number | null;
  wiki_url: string;
  diff_url: string;
  source: "user" | "article";
  page_id?: string | null;
  parent_revid?: number | null;
}

export interface DiffPreview {
  title: string;
  from_revid: number | null;
  to_revid: number | null;
  diff_html: string;
  diff_size: number | null;
  wiki_url: string;
}

function bookmarkQuery(params: {
  type?: string;
  collection_id?: string;
  tag?: string;
  q?: string;
}): string {
  const search = new URLSearchParams();
  if (params.type) search.set("type", params.type);
  if (params.collection_id) search.set("collection_id", params.collection_id);
  if (params.tag) search.set("tag", params.tag);
  if (params.q) search.set("q", params.q);
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

export const api = {
  me: () => request<User>("/auth/me"),
  pendingStatus: () => request<PendingStatus>("/auth/pending-status"),
  getSettings: () => request<UserSettings>("/settings"),
  updateSettings: (data: { wiki_url?: string; locale?: "en" | "fa" }) =>
    request<UserSettings>("/settings", {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
  oauthStart: () =>
    request<{ authorization_url: string; state: string }>("/auth/oauth/start", {
      method: "POST",
    }),
  logout: () => request<{ status: string }>("/auth/logout", { method: "POST" }),

  listBookmarks: (params?: { type?: string; collection_id?: string; tag?: string; q?: string }) =>
    request<Bookmark[]>(`/bookmarks${bookmarkQuery(params || {})}`),
  createBookmark: (data: {
    bookmark_type: string;
    query: string;
    wiki_url?: string;
    tags?: string[];
    collection_ids?: string[];
  }) =>
    request<Bookmark>("/bookmarks", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  updateBookmark: (
    id: string,
    data: { tags?: string[]; collection_ids?: string[] },
  ) =>
    request<Bookmark>(`/bookmarks/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
  deleteBookmark: (id: string) =>
    request<void>(`/bookmarks/${id}`, { method: "DELETE" }),

  listCollections: () => request<Collection[]>("/collections"),
  createCollection: (data: { name: string; description?: string; is_shared?: boolean }) =>
    request<Collection>("/collections", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  updateCollection: (
    id: string,
    data: { name?: string; description?: string; is_shared?: boolean },
  ) =>
    request<Collection>(`/collections/${id}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  deleteCollection: (id: string) =>
    request<void>(`/collections/${id}`, { method: "DELETE" }),
  addBookmarkToCollection: (collectionId: string, bookmarkId: string) =>
    request<void>(`/collections/${collectionId}/bookmarks/${bookmarkId}`, {
      method: "POST",
    }),
  removeBookmarkFromCollection: (collectionId: string, bookmarkId: string) =>
    request<void>(`/collections/${collectionId}/bookmarks/${bookmarkId}`, {
      method: "DELETE",
    }),

  listNotes: (params: {
    target_type: string;
    target_wiki_url: string;
    target_id: string;
  }) => {
    const search = new URLSearchParams(params);
    return request<Note[]>(`/notes?${search}`);
  },
  createNote: (data: {
    target_type: string;
    target_wiki_url: string;
    target_id: string;
    content: string;
    pii_attestation: boolean;
    parent_note_id?: string | null;
  }) =>
    request<Note>("/notes", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  flagNote: (id: string) =>
    request<Note>(`/notes/${id}/flag`, { method: "POST" }),
  deleteNote: (id: string) => request<void>(`/notes/${id}`, { method: "DELETE" }),

  userEdits: (refresh = false, source?: "user" | "article") => {
    const params = new URLSearchParams({ refresh: String(refresh) });
    if (source) params.set("source", source);
    return request<UserEdit[]>(`/feed/user-edits?${params}`);
  },

  getDiff: (revid: number, wikiUrl?: string, parentRevid?: number | null) => {
    const params = new URLSearchParams({ revid: String(revid) });
    if (wikiUrl) params.set("wiki_url", wikiUrl);
    if (parentRevid) params.set("parent_revid", String(parentRevid));
    return request<DiffPreview>(`/feed/diff?${params}`);
  },

  pendingUsers: () => request<User[]>("/admin/pending-users"),
  listUsers: (status?: "active" | "suspended") => {
    const params = status ? `?status=${status}` : "";
    return request<User[]>(`/admin/users${params}`);
  },
  approveUser: (id: string) =>
    request<User>(`/admin/users/${id}/approve`, { method: "POST" }),
  rejectUser: (id: string, reason: string) =>
    request<User>(`/admin/users/${id}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  suspendUser: (id: string, reason = "") =>
    request<User>(`/admin/users/${id}/suspend`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  reinstateUser: (id: string) =>
    request<User>(`/admin/users/${id}/reinstate`, { method: "POST" }),
  flaggedNotes: () => request<Note[]>("/admin/flagged-notes"),
  restoreNote: (id: string) =>
    request<Note>(`/admin/notes/${id}/restore`, { method: "POST" }),
  removeNote: (id: string) =>
    request<Note>(`/admin/notes/${id}/remove`, { method: "POST" }),
  auditLogs: (limit = 50) =>
    request<AuditLog[]>(`/admin/audit-logs?limit=${limit}`),
};