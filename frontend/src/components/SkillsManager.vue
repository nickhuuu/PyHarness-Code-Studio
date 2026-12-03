<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  BookMarked,
  CheckCircle2,
  Code2,
  Eye,
  FileCode2,
  FilePlus2,
  FileText,
  FolderGit2,
  Globe,
  Play,
  Plus,
  Save,
  Trash2,
  X,
} from 'lucide-vue-next'
import type { SkillDetail, SkillItem, SkillScope } from '@/types/protocol'
import { highlightCode, renderMarkdown } from '@/utils/markdown'

/**
 * Global / Workspace 多文件 Skills 技能包管理视图：
 * - 左侧按来源分组展示（标注工作区覆盖与附属脚本/模板数量）；
 * - 右侧支持切换查看与编辑 SKILL.md、scripts/*、references/*，并可一键引用至对话。
 */
const props = defineProps<{
  workspaceSkills: SkillItem[]
  globalSkills: SkillItem[]
  selectedSkill: SkillDetail | null
  activeFilePath: string
  activeFileLanguage: string
  draftContent: string
  isDirty: boolean
  saving: boolean
  error: string | null
  saveNotice: string | null
}>()

const emit = defineEmits<{
  'update:draftContent': [value: string]
  select: [scope: SkillScope, slug: string]
  selectFile: [relativePath: string]
  save: []
  create: [
    scope: SkillScope,
    payload: { slug: string; name: string; description: string; body: string },
  ]
  createExtraFile: [relativePath: string, initialContent: string]
  deleteExtraFile: [relativePath: string]
  delete: []
  useInChat: [skillName: string]
}>()

const viewMode = ref<'split' | 'edit' | 'preview'>('split')
const showCreateForm = ref(false)
const showCreateFileForm = ref(false)

const newScope = ref<SkillScope>('workspace')
const newSlug = ref('')
const newName = ref('')
const newDescription = ref('')
const newBody = ref('# 执行规范\n\n请在此描述触发条件、必跑脚本与关键检查步骤。')

const newExtraPath = ref('scripts/check.py')
const newExtraContent = ref('"""Skill 附属可执行脚本。"""\n\nprint("check ok")\n')

const isMarkdownFile = computed(
  () => props.activeFilePath === 'SKILL.md' || props.activeFilePath.endsWith('.md'),
)

const previewMarkdownBody = computed(() => {
  if (props.activeFilePath === 'SKILL.md') {
    return props.draftContent.replace(/^---[\s\S]*?---\s*/, '')
  }
  return props.draftContent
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

function submitCreateFile() {
  if (!newExtraPath.value.trim()) return
  emit('createExtraFile', newExtraPath.value.trim(), newExtraContent.value)
  showCreateFileForm.value = false
  newExtraPath.value = 'scripts/helper.py'
  newExtraContent.value = '"""Skill 附属可执行脚本。"""\n\nprint("ok")\n'
}
</script>

<template>
  <div class="flex min-h-0 flex-1 overflow-hidden">
    <!-- 左侧：按来源分组的 Skill 技能包列表 -->
    <div class="flex w-80 shrink-0 flex-col border-r border-violet-500/20 bg-[#090d1b]/80 p-3.5">
      <div class="mb-3 flex items-center justify-between">
        <div class="flex items-center gap-2">
          <BookMarked class="h-4 w-4 text-fuchsia-400" />
          <h2 class="text-sm font-semibold text-slate-100">Skills 技能包</h2>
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
            Workspace 专属（优先）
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
              <div v-if="item.extra_files_count > 0" class="mt-1.5 flex items-center gap-1 text-[10px] text-emerald-300/90">
                <FileCode2 class="h-3 w-3" />
                含 {{ item.extra_files_count }} 个附属脚本/模板
              </div>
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
              <div v-if="item.extra_files_count > 0" class="mt-1.5 flex items-center gap-1 text-[10px] text-emerald-300/90">
                <FileCode2 class="h-3 w-3" />
                含 {{ item.extra_files_count }} 个附属脚本/模板
              </div>
            </button>
            <div v-if="globalSkills.length === 0" class="px-2 py-2 text-xs text-slate-500">
              暂无全局 Skill
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 右侧：多文件 Skill 技能包预览与源码编辑器 -->
    <div class="flex min-w-0 flex-1 flex-col bg-[#060914]/60">
      <template v-if="selectedSkill">
        <!-- 顶部工具条 -->
        <div
          class="flex flex-wrap items-center justify-between gap-2.5 border-b border-slate-800/80 px-5 py-3"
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
                {{ selectedSkill.scope === 'workspace' ? 'Workspace' : 'Global' }}
              </span>
              <span
                v-if="isDirty"
                class="rounded-full bg-amber-500/20 px-2 py-0.5 text-[10px] text-amber-300"
              >
                未保存
              </span>
            </div>
            <div class="font-mono-code mt-0.5 truncate text-[11px] text-slate-500">
              {{ selectedSkill.file_path }}
            </div>
          </div>

          <div class="flex flex-wrap items-center gap-2">
            <button
              type="button"
              class="flex items-center gap-1 rounded-lg border border-cyan-400/45 bg-cyan-500/15 px-2.5 py-1.5 text-xs font-medium text-cyan-200 transition hover:bg-cyan-500/25"
              @click="emit('useInChat', selectedSkill.name)"
            >
              <Play class="h-3.5 w-3.5" />
              在对话中引用
            </button>

            <div class="flex rounded-lg border border-slate-700/80 bg-slate-950/90 p-0.5 text-xs">
              <button
                type="button"
                class="rounded-md px-2 py-1 transition"
                :class="viewMode === 'split' ? 'bg-violet-500/30 text-white' : 'text-slate-400'"
                @click="viewMode = 'split'"
              >
                双栏
              </button>
              <button
                type="button"
                class="flex items-center gap-1 rounded-md px-2 py-1 transition"
                :class="viewMode === 'edit' ? 'bg-violet-500/30 text-white' : 'text-slate-400'"
                @click="viewMode = 'edit'"
              >
                <Code2 class="h-3.5 w-3.5" />
                编辑
              </button>
              <button
                type="button"
                class="flex items-center gap-1 rounded-md px-2 py-1 transition"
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
              class="btn-aurora flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs"
              @click="emit('save')"
            >
              <Save class="h-3.5 w-3.5" />
              保存
            </button>

            <button
              type="button"
              title="删除整个 Skill 目录"
              :disabled="saving"
              class="rounded-lg border border-rose-500/35 bg-rose-500/10 p-1.5 text-rose-300 transition hover:bg-rose-500/25 disabled:opacity-40"
              @click="emit('delete')"
            >
              <Trash2 class="h-4 w-4" />
            </button>
          </div>
        </div>

        <!-- Skill 技能包内文件切换条（SKILL.md + scripts/* + references/*） -->
        <div
          class="flex flex-wrap items-center gap-1.5 border-b border-slate-800/80 bg-[#080c19]/90 px-4 py-2"
        >
          <button
            type="button"
            class="font-mono-code flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[11px] transition"
            :class="
              activeFilePath === 'SKILL.md'
                ? 'border-violet-400/60 bg-violet-500/25 text-violet-100'
                : 'border-slate-800 bg-slate-900/60 text-slate-400 hover:text-slate-200'
            "
            @click="emit('selectFile', 'SKILL.md')"
          >
            <FileText class="h-3.5 w-3.5 text-violet-300" />
            SKILL.md
          </button>

          <div
            v-for="extra in selectedSkill.extra_files"
            :key="extra"
            class="group flex items-center rounded-lg border text-[11px] transition"
            :class="
              activeFilePath === extra
                ? 'border-cyan-400/60 bg-cyan-500/20 text-cyan-100'
                : 'border-slate-800 bg-slate-900/60 text-slate-400 hover:text-slate-200'
            "
          >
            <button
              type="button"
              class="font-mono-code flex items-center gap-1.5 px-2.5 py-1"
              @click="emit('selectFile', extra)"
            >
              <FileCode2
                class="h-3.5 w-3.5"
                :class="extra.startsWith('scripts/') ? 'text-emerald-400' : 'text-sky-400'"
              />
              {{ extra }}
            </button>
            <button
              type="button"
              title="删除该附属文件"
              class="pr-1.5 text-slate-500 opacity-0 transition group-hover:opacity-100 hover:text-rose-400"
              @click="emit('deleteExtraFile', extra)"
            >
              <X class="h-3 w-3" />
            </button>
          </div>

          <button
            type="button"
            class="ml-auto flex items-center gap-1 rounded-lg border border-dashed border-emerald-500/40 bg-emerald-500/10 px-2.5 py-1 text-[11px] text-emerald-300 transition hover:bg-emerald-500/20"
            @click="showCreateFileForm = true"
          >
            <FilePlus2 class="h-3.5 w-3.5" />
            新增脚本 / 模板
          </button>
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
              源码编辑 · {{ activeFilePath }}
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
              {{ isMarkdownFile ? 'Markdown 实时预览' : `代码高亮预览（${activeFileLanguage}）` }}
            </div>
            <div class="min-h-0 flex-1 overflow-y-auto p-5">
              <template v-if="isMarkdownFile">
                <div
                  v-if="activeFilePath === 'SKILL.md'"
                  class="mb-4 rounded-xl border border-violet-500/25 bg-violet-950/20 p-3 text-xs"
                >
                  <div class="text-slate-400">
                    触发描述：<span class="text-slate-100">{{ selectedSkill.description }}</span>
                  </div>
                </div>
                <div class="orion-prose" v-html="renderMarkdown(previewMarkdownBody)" />
              </template>
              <pre
                v-else
                class="hljs font-mono-code overflow-x-auto rounded-xl border border-slate-800 bg-[#090d1a] p-4 text-xs leading-relaxed"
              ><code v-html="highlightCode(draftContent, activeFileLanguage)" /></pre>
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
              <label class="mb-1 block text-slate-300">目录标识（slug）</label>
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
              placeholder="简要说明该 Skill 适用场景、脚本能力与规范"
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
          <button type="button" class="btn-aurora rounded-lg px-4 py-1.5 text-xs" @click="submitCreate">
            创建并打开
          </button>
        </div>
      </div>
    </div>

    <!-- 新增 Skill 附属脚本 / 参考模板弹窗 -->
    <div
      v-if="showCreateFileForm"
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
    >
      <div class="neon-border w-full max-w-lg p-5">
        <div class="mb-4 flex items-center justify-between">
          <h3 class="text-aurora text-base font-bold">新增 Skill 附属脚本 / 参考模板</h3>
          <button
            type="button"
            class="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
            @click="showCreateFileForm = false"
          >
            <X class="h-4 w-4" />
          </button>
        </div>

        <div class="space-y-3 text-xs">
          <div>
            <label class="mb-1 block text-slate-300">相对路径（建议放于 scripts/ 或 references/ 下）</label>
            <input
              v-model="newExtraPath"
              type="text"
              placeholder="例如：scripts/check_style.py 或 references/guide.md"
              class="font-mono-code w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 outline-none focus:border-cyan-400"
            />
          </div>
          <div>
            <label class="mb-1 block text-slate-300">初始内容</label>
            <textarea
              v-model="newExtraContent"
              rows="6"
              class="font-mono-code w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-slate-100 outline-none focus:border-cyan-400"
            />
          </div>
        </div>

        <div class="mt-5 flex justify-end gap-2">
          <button
            type="button"
            class="rounded-lg border border-slate-700 px-3.5 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
            @click="showCreateFileForm = false"
          >
            取消
          </button>
          <button
            type="button"
            class="btn-aurora rounded-lg px-4 py-1.5 text-xs"
            @click="submitCreateFile"
          >
            创建文件
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
