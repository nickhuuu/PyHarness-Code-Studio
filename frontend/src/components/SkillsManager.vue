<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  BookMarked,
  CheckCircle2,
  Code2,
  Eye,
  FolderGit2,
  Globe,
  Plus,
  Save,
  Trash2,
  X,
} from 'lucide-vue-next'
import type { SkillDetail, SkillItem, SkillScope } from '@/types/protocol'
import { renderMarkdown } from '@/utils/markdown'

/**
 * Global / Workspace Skills 管理视图：
 * 左侧按来源分组列出 Skills 并标注同名覆盖关系；右侧支持预览、编辑、新建与删除 SKILL.md。
 */
const props = defineProps<{
  workspaceSkills: SkillItem[]
  globalSkills: SkillItem[]
  selectedSkill: SkillDetail | null
  draftContent: string
  isDirty: boolean
  saving: boolean
  error: string | null
  saveNotice: string | null
}>()

const emit = defineEmits<{
  'update:draftContent': [value: string]
  select: [scope: SkillScope, slug: string]
  save: []
  create: [
    scope: SkillScope,
    payload: { slug: string; name: string; description: string; body: string },
  ]
  delete: []
}>()

const viewMode = ref<'split' | 'edit' | 'preview'>('split')
const showCreateForm = ref(false)
const newScope = ref<SkillScope>('workspace')
const newSlug = ref('')
const newName = ref('')
const newDescription = ref('')
const newBody = ref('# 执行规范\n\n请在此描述触发条件与关键执行步骤。')

const previewBody = computed(() => {
  // 去掉 YAML Frontmatter 后渲染 Markdown 预览
  return props.draftContent.replace(/^---[\s\S]*?---\s*/, '')
})

function handleEditorKeydown(event: KeyboardEvent) {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
    event.preventDefault()
    if (props.isDirty && !props.saving) {
      emit('save')
    }
  }
}

function submitCreate() {
  if (!newSlug.value.trim() || !newName.value.trim() || !newDescription.value.trim()) return
  emit('create', newScope.value, {
    slug: newSlug.value.trim().toLowerCase(),
    name: newName.value.trim(),
    description: newDescription.value.trim(),
    body: newBody.value,
  })
  showCreateForm.value = false
  newSlug.value = ''
  newName.value = ''
  newDescription.value = ''
}
</script>

<template>
  <div class="flex min-h-0 flex-1 overflow-hidden">
    <!-- 左侧：按来源分组的 Skill 列表 -->
    <div class="flex w-80 shrink-0 flex-col border-r border-violet-500/20 bg-[#090d1b]/80 p-3.5">
      <div class="mb-3 flex items-center justify-between">
        <div class="flex items-center gap-2">
          <BookMarked class="h-4 w-4 text-fuchsia-400" />
          <h2 class="text-sm font-semibold text-slate-100">Skills 资产库</h2>
        </div>
        <button
          type="button"
          class="btn-aurora flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs"
          @click="showCreateForm = true"
        >
          <Plus class="h-3.5 w-3.5" />
          新建 Skill
        </button>
      </div>

      <div class="min-h-0 flex-1 space-y-5 overflow-y-auto pr-1">
        <!-- Workspace Skills 分组 -->
        <div>
          <div class="mb-2 flex items-center gap-1.5 px-1 text-[11px] font-semibold tracking-wider text-cyan-300 uppercase">
            <FolderGit2 class="h-3.5 w-3.5" />
            Workspace 专属（优先级高）
            <span class="ml-auto font-mono-code text-slate-400">{{ workspaceSkills.length }}</span>
          </div>
          <div class="space-y-1.5">
            <button
              v-for="item in workspaceSkills"
              :key="`ws-${item.slug}`"
              type="button"
              class="w-full rounded-xl border p-2.5 text-left transition"
              :class="
                selectedSkill?.scope === 'workspace' && selectedSkill?.slug === item.slug
                  ? 'border-cyan-400/55 bg-gradient-to-r from-cyan-500/20 to-violet-500/20'
                  : 'border-slate-800/80 bg-slate-900/50 hover:border-cyan-500/35'
              "
              @click="emit('select', 'workspace', item.slug)"
            >
              <div class="flex items-center justify-between gap-2">
                <span class="font-mono-code truncate text-xs font-semibold text-cyan-200">
                  {{ item.name }}
                </span>
                <span class="rounded bg-cyan-500/15 px-1.5 py-0.5 text-[10px] text-cyan-300">
                  workspace
                </span>
              </div>
              <p class="mt-1 line-clamp-2 text-[11px] text-slate-400">
                {{ item.description }}
              </p>
            </button>
            <div v-if="workspaceSkills.length === 0" class="px-2 py-2 text-xs text-slate-500">
              当前工作区暂无专属 Skill
            </div>
          </div>
        </div>

        <!-- Global Skills 分组 -->
        <div>
          <div class="mb-2 flex items-center gap-1.5 px-1 text-[11px] font-semibold tracking-wider text-fuchsia-300 uppercase">
            <Globe class="h-3.5 w-3.5" />
            Global 全局共享
            <span class="ml-auto font-mono-code text-slate-400">{{ globalSkills.length }}</span>
          </div>
          <div class="space-y-1.5">
            <button
              v-for="item in globalSkills"
              :key="`gl-${item.slug}`"
              type="button"
              class="w-full rounded-xl border p-2.5 text-left transition"
              :class="
                selectedSkill?.scope === 'global' && selectedSkill?.slug === item.slug
                  ? 'border-fuchsia-400/55 bg-gradient-to-r from-violet-500/20 to-fuchsia-500/20'
                  : 'border-slate-800/80 bg-slate-900/50 hover:border-fuchsia-500/35'
              "
              @click="emit('select', 'global', item.slug)"
            >
              <div class="flex items-center justify-between gap-2">
                <span class="font-mono-code truncate text-xs font-semibold text-fuchsia-200">
                  {{ item.name }}
                </span>
                <span
                  v-if="item.overridden_by_workspace"
                  class="rounded bg-amber-500/20 px-1.5 py-0.5 text-[10px] text-amber-300"
                >
                  已被工作区覆盖
                </span>
                <span v-else class="rounded bg-fuchsia-500/15 px-1.5 py-0.5 text-[10px] text-fuchsia-300">
                  global
                </span>
              </div>
              <p class="mt-1 line-clamp-2 text-[11px] text-slate-400">
                {{ item.description }}
              </p>
            </button>
            <div v-if="globalSkills.length === 0" class="px-2 py-2 text-xs text-slate-500">
              暂无全局 Skill
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 右侧：Skill 预览与源码编辑器 -->
    <div class="flex min-w-0 flex-1 flex-col bg-[#060914]/60">
      <template v-if="selectedSkill">
        <!-- 工具条 -->
        <div
          class="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/80 px-5 py-3"
        >
          <div class="min-w-0">
            <div class="flex items-center gap-2">
              <span class="font-mono-code text-sm font-bold text-slate-100">
                {{ selectedSkill.name }}
              </span>
              <span
                class="rounded-full px-2 py-0.5 text-[10px] font-medium"
                :class="
                  selectedSkill.scope === 'workspace'
                    ? 'bg-cyan-500/20 text-cyan-200'
                    : 'bg-fuchsia-500/20 text-fuchsia-200'
                "
              >
                {{ selectedSkill.scope === 'workspace' ? 'Workspace Skill' : 'Global Skill' }}
              </span>
              <span
                v-if="isDirty"
                class="rounded-full bg-amber-500/20 px-2 py-0.5 text-[10px] text-amber-300"
              >
                未保存修改
              </span>
            </div>
            <div class="font-mono-code mt-0.5 truncate text-[11px] text-slate-500">
              {{ selectedSkill.file_path }}
            </div>
          </div>

          <div class="flex items-center gap-2">
            <!-- 视图切换 -->
            <div class="flex rounded-lg border border-slate-700/80 bg-slate-950/90 p-0.5 text-xs">
              <button
                type="button"
                class="flex items-center gap-1 rounded-md px-2.5 py-1 transition"
                :class="viewMode === 'split' ? 'bg-violet-500/30 text-white' : 'text-slate-400'"
                @click="viewMode = 'split'"
              >
                双栏
              </button>
              <button
                type="button"
                class="flex items-center gap-1 rounded-md px-2.5 py-1 transition"
                :class="viewMode === 'edit' ? 'bg-violet-500/30 text-white' : 'text-slate-400'"
                @click="viewMode = 'edit'"
              >
                <Code2 class="h-3.5 w-3.5" />
                编辑
              </button>
              <button
                type="button"
                class="flex items-center gap-1 rounded-md px-2.5 py-1 transition"
                :class="viewMode === 'preview' ? 'bg-violet-500/30 text-white' : 'text-slate-400'"
                @click="viewMode = 'preview'"
              >
                <Eye class="h-3.5 w-3.5" />
                预览
              </button>
            </div>

            <button
              type="button"
              :disabled="!isDirty || saving"
              class="btn-aurora flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs"
              @click="emit('save')"
            >
              <Save class="h-3.5 w-3.5" />
              保存（Ctrl+S）
            </button>

            <button
              type="button"
              title="删除此 Skill"
              :disabled="saving"
              class="rounded-lg border border-rose-500/35 bg-rose-500/10 p-1.5 text-rose-300 transition hover:bg-rose-500/25 disabled:opacity-40"
              @click="emit('delete')"
            >
              <Trash2 class="h-4 w-4" />
            </button>
          </div>
        </div>

        <!-- 状态提示 -->
        <div
          v-if="error"
          class="border-b border-rose-500/30 bg-rose-950/40 px-5 py-2 text-xs text-rose-200"
        >
          {{ error }}
        </div>
        <div
          v-if="saveNotice"
          class="flex items-center gap-1.5 border-b border-emerald-500/30 bg-emerald-950/35 px-5 py-2 text-xs text-emerald-200"
        >
          <CheckCircle2 class="h-3.5 w-3.5 text-emerald-400" />
          {{ saveNotice }}
        </div>

        <!-- 编辑与实时预览区 -->
        <div class="grid min-h-0 flex-1" :class="viewMode === 'split' ? 'grid-cols-2' : 'grid-cols-1'">
          <div
            v-if="viewMode === 'split' || viewMode === 'edit'"
            class="flex min-h-0 flex-col border-r border-slate-800/80"
          >
            <div class="border-b border-slate-800/70 bg-slate-950/60 px-4 py-1.5 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
              SKILL.md 源码（含 YAML Frontmatter）
            </div>
            <textarea
              :value="draftContent"
              spellcheck="false"
              class="font-mono-code min-h-0 flex-1 resize-none bg-[#070a15] p-4 text-xs leading-relaxed text-cyan-100/90 outline-none"
              @input="emit('update:draftContent', ($event.target as HTMLTextAreaElement).value)"
              @keydown="handleEditorKeydown"
            />
          </div>

          <div
            v-if="viewMode === 'split' || viewMode === 'preview'"
            class="flex min-h-0 flex-col overflow-hidden"
          >
            <div class="border-b border-slate-800/70 bg-slate-950/60 px-4 py-1.5 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
              Markdown 实时预览
            </div>
            <div class="min-h-0 flex-1 overflow-y-auto p-5">
              <div class="mb-4 rounded-xl border border-violet-500/25 bg-violet-950/20 p-3 text-xs">
                <div class="text-slate-400">
                  描述：<span class="text-slate-100">{{ selectedSkill.description }}</span>
                </div>
              </div>
              <div class="orion-prose" v-html="renderMarkdown(previewBody)" />
            </div>
          </div>
        </div>
      </template>

      <div v-else class="flex flex-1 items-center justify-center text-sm text-slate-500">
        请从左侧选择一个 Skill 查看或编辑，或点击「新建 Skill」创建。
      </div>
    </div>

    <!-- 新建 Skill 弹窗 -->
    <div
      v-if="showCreateForm"
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
    >
      <div class="neon-border w-full max-w-lg p-5">
        <div class="mb-4 flex items-center justify-between">
          <h3 class="text-aurora text-base font-bold">新建 Agent Skill</h3>
          <button
            type="button"
            class="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
            @click="showCreateForm = false"
          >
            <X class="h-4 w-4" />
          </button>
        </div>

        <div class="space-y-3 text-xs">
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="mb-1 block text-slate-300">所属来源</label>
              <select
                v-model="newScope"
                class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-cyan-400"
              >
                <option value="workspace">Workspace 专属</option>
                <option value="global">Global 全局</option>
              </select>
            </div>
            <div>
              <label class="mb-1 block text-slate-300">目录标识（slug，小写英文）</label>
              <input
                v-model="newSlug"
                type="text"
                placeholder="例如：python-style"
                class="font-mono-code w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-cyan-400"
              />
            </div>
          </div>

          <div>
            <label class="mb-1 block text-slate-300">Skill 名称</label>
            <input
              v-model="newName"
              type="text"
              placeholder="例如：python-style"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-cyan-400"
            />
          </div>

          <div>
            <label class="mb-1 block text-slate-300">触发描述（模型据此按需加载）</label>
            <input
              v-model="newDescription"
              type="text"
              placeholder="简要说明该 Skill 适用场景与核心能力"
              class="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-cyan-400"
            />
          </div>

          <div>
            <label class="mb-1 block text-slate-300">指令正文（Markdown）</label>
            <textarea
              v-model="newBody"
              rows="5"
              class="font-mono-code w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-slate-100 outline-none focus:border-cyan-400"
            />
          </div>
        </div>

        <div class="mt-5 flex justify-end gap-2">
          <button
            type="button"
            class="rounded-lg border border-slate-700 px-3.5 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
            @click="showCreateForm = false"
          >
            取消
          </button>
          <button
            type="button"
            class="btn-aurora rounded-lg px-4 py-1.5 text-xs"
            @click="submitCreate"
          >
            创建并打开
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
