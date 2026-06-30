<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useI18n } from "vue-i18n";

import { api, type Bookmark, type Note } from "@/api/client";
import { useToastStore } from "@/stores/toast";
import { formatRelativeTime } from "@/utils/format";

const props = defineProps<{ bookmark: Bookmark; embedded?: boolean }>();

const notes = ref<Note[]>([]);
const content = ref("");
const piiOk = ref(false);
const loading = ref(false);
const submitting = ref(false);
const replyingTo = ref<Note | null>(null);

const toast = useToastStore();
const { t } = useI18n();

const notesSupported = computed(() => props.bookmark.bookmark_type !== "edit");

interface NoteNode {
  note: Note;
  replies: NoteNode[];
}

const noteTree = computed((): NoteNode[] => {
  const byParent = new Map<string | null, Note[]>();
  for (const note of notes.value) {
    const key = note.parent_note_id;
    if (!byParent.has(key)) byParent.set(key, []);
    byParent.get(key)!.push(note);
  }
  function build(parentId: string | null): NoteNode[] {
    return (byParent.get(parentId) ?? []).map((note) => ({
      note,
      replies: build(note.id),
    }));
  }
  return build(null);
});

function noteTargetType(): "article" | "user" {
  return props.bookmark.bookmark_type === "article" ? "article" : "user";
}

async function loadNotes() {
  if (!notesSupported.value) return;
  loading.value = true;
  try {
    notes.value = await api.listNotes({
      target_type: noteTargetType(),
      target_wiki_url: props.bookmark.wiki_url,
      target_id: props.bookmark.target_id,
    });
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("notes.loadFailed"));
  } finally {
    loading.value = false;
  }
}

function startReply(note: Note) {
  replyingTo.value = note;
  content.value = "";
  piiOk.value = false;
}

function cancelReply() {
  replyingTo.value = null;
}

async function submitNote() {
  if (!piiOk.value) {
    toast.error(t("notes.piiRequired"));
    return;
  }
  submitting.value = true;
  const wasReply = !!replyingTo.value;
  try {
    await api.createNote({
      target_type: noteTargetType(),
      target_wiki_url: props.bookmark.wiki_url,
      target_id: props.bookmark.target_id,
      content: content.value,
      pii_attestation: true,
      parent_note_id: replyingTo.value?.id ?? null,
    });
    content.value = "";
    piiOk.value = false;
    replyingTo.value = null;
    await loadNotes();
    toast.success(wasReply ? t("notes.replyAdded") : t("notes.added"));
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("notes.saveFailed"));
  } finally {
    submitting.value = false;
  }
}

async function flagNote(note: Note) {
  if (!confirm(t("notes.flagConfirm"))) return;
  try {
    await api.flagNote(note.id);
    await loadNotes();
    toast.success(t("notes.flagged"));
  } catch (e) {
    toast.error(e instanceof Error ? e.message : t("notes.flagFailed"));
  }
}

onMounted(loadNotes);
watch(() => props.bookmark.id, () => {
  replyingTo.value = null;
  loadNotes();
});
</script>

<template>
  <div class="sentinel-stack-md" :class="embedded ? '' : 'sentinel-border-top'">
    <p class="sentinel-text-xs sentinel-font-medium sentinel-uppercase sentinel-text-muted">
      {{ t("notes.title") }}
    </p>

    <p v-if="!notesSupported" class="sentinel-text-sm sentinel-text-muted">
      {{ t("notes.editUnsupported") }}
    </p>

    <template v-else>
      <CdxProgressIndicator v-if="loading" />

      <ul v-else-if="noteTree.length" class="sentinel-notes-scroll sentinel-stack-sm">
        <template v-for="{ note, replies } in noteTree" :key="note.id">
          <li class="sentinel-note">
            <p>{{ note.content }}</p>
            <div class="sentinel-mt-sm sentinel-flex sentinel-flex--wrap sentinel-gap-sm sentinel-text-xs sentinel-text-muted">
              <span>{{ note.author_username }} · {{ formatRelativeTime(note.created_at) }}</span>
              <CdxButton weight="quiet" size="small" @click="startReply(note)">
                {{ t("notes.reply") }}
              </CdxButton>
              <CdxButton action="destructive" weight="quiet" size="small" @click="flagNote(note)">
                {{ t("notes.flag") }}
              </CdxButton>
            </div>
            <ul v-if="replies.length" class="sentinel-note-replies sentinel-stack-sm">
              <li v-for="{ note: reply } in replies" :key="reply.id" class="sentinel-note-reply">
                <p>{{ reply.content }}</p>
                <p class="sentinel-mt-sm sentinel-text-xs sentinel-text-muted">
                  {{ reply.author_username }} · {{ formatRelativeTime(reply.created_at) }}
                </p>
              </li>
            </ul>
          </li>
        </template>
      </ul>

      <p v-else class="sentinel-text-sm sentinel-text-muted">{{ t("notes.noNotes") }}</p>

      <form class="sentinel-stack-sm" @submit.prevent="submitNote">
        <p v-if="replyingTo" class="sentinel-text-xs sentinel-text-muted">
          {{ t("notes.replyTo", { name: replyingTo.author_username }) }}
          <CdxButton weight="quiet" size="small" @click="cancelReply">{{ t("common.cancel") }}</CdxButton>
        </p>
        <CdxField>
          <CdxTextArea
            v-model="content"
            :placeholder="replyingTo ? t('notes.replyPlaceholder') : t('notes.placeholder')"
            required
          />
        </CdxField>
        <CdxCheckbox v-model="piiOk">
          {{ t("notes.piiAttestation") }}
        </CdxCheckbox>
        <CdxButton action="progressive" weight="primary" size="small" type="submit" :disabled="submitting">
          {{ submitting ? t("common.saving") : replyingTo ? t("notes.postReply") : t("notes.addNote") }}
        </CdxButton>
      </form>
    </template>
  </div>
</template>