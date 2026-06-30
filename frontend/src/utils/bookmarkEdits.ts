import type { Bookmark, UserEdit } from "@/api/client";

export function editsForBookmark(bookmark: Bookmark, edits: UserEdit[]): UserEdit[] {
  return edits.filter((edit) => {
    if (edit.wiki_url !== bookmark.wiki_url) return false;
    if (bookmark.bookmark_type === "user") {
      return (
        edit.source === "user" &&
        edit.username.localeCompare(bookmark.title, undefined, { sensitivity: "accent" }) === 0
      );
    }
    if (bookmark.bookmark_type === "article") {
      if (edit.page_id && edit.page_id === bookmark.target_id) return true;
      return (
        edit.source === "article" &&
        edit.title.localeCompare(bookmark.title, undefined, { sensitivity: "accent" }) === 0
      );
    }
    return false;
  });
}