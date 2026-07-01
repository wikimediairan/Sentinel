import type { I18nFunction, I18nMessageKey } from "@wikimedia/codex";

import { translate } from "@/i18n";

/** Maps Codex message keys to vue-i18n paths under `codex.*`. */
const CODEX_I18N_KEYS: Partial<Record<I18nMessageKey, string>> = {
  "cdx-breadcrumb-navigation-label": "codex.breadcrumbNavigation",
  "cdx-breadcrumb-overflow-label": "codex.breadcrumbOverflow",
  "cdx-chip-input-chip-added": "codex.chipAdded",
  "cdx-chip-input-chip-removed": "codex.chipRemoved",
  "cdx-dialog-close-button-label": "codex.dialogClose",
  "cdx-input-chip-aria-description": "codex.inputChipAria",
  "cdx-label-optional-flag": "codex.optional",
  "cdx-message-dismiss-button-label": "codex.messageDismiss",
  "cdx-popover-close-button-label": "codex.popoverClose",
  "cdx-search-input-search-button-label": "codex.searchButton",
  "cdx-table-pager-button-first-page": "codex.tablePagerFirst",
  "cdx-table-pager-button-last-page": "codex.tablePagerLast",
  "cdx-table-pager-button-next-page": "codex.tablePagerNext",
  "cdx-table-pager-button-prev-page": "codex.tablePagerPrev",
  "cdx-table-pager-items-per-page-current": "codex.tableItemsPerPageCurrent",
  "cdx-table-pager-items-per-page-default": "codex.tableItemsPerPageDefault",
  "cdx-table-pagination-status-message-determinate-long": "codex.tablePaginationLong",
  "cdx-table-pagination-status-message-determinate-short": "codex.tablePaginationShort",
  "cdx-table-pagination-status-message-indeterminate-short": "codex.tablePaginationIndeterminateShort",
  "cdx-table-pagination-status-message-indeterminate-long": "codex.tablePaginationIndeterminateLong",
  "cdx-table-pagination-status-message-indeterminate-final": "codex.tablePaginationIndeterminateFinal",
  "cdx-table-pagination-status-message-pending": "codex.tablePaginationPending",
  "cdx-table-select-all-label": "codex.tableSelectAll",
  "cdx-table-select-row-label": "codex.tableSelectRow",
  "cdx-table-sort-caption": "codex.tableSortCaption",
  "cdx-typeahead-search-search-results-label": "codex.typeaheadResults",
};

export const codexI18nFunction: I18nFunction = (messageKey, ...params) => {
  const i18nKey = CODEX_I18N_KEYS[messageKey];
  if (!i18nKey) return null;
  if (params.length === 0) {
    return translate(i18nKey);
  }
  return translate(i18nKey, ...(params as [string, ...string[]]));
};