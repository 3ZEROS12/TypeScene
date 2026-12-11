<script setup lang="ts">
import { onUnmounted, ref } from 'vue'
import { BaseButton, BasePage, Collapse, Toast } from '@/base'
import { APP_NAME, UPSTREAM_GITHUB } from '@/core/config/env.ts'
import ConflictNoticeText from '@/components/dialog/ConflictNoticeText.vue'

const title = `${APP_NAME} — 使用帮助与常见问题`
useSeoMeta({
  title,
  description: 'TypeScene 单词说文构词、文章微注、情景剧场、三套护眼主题与 AI Agent 定制指南。',
  ogTitle: title,
  ogDescription: 'TypeScene 单词说文构词、文章微注、情景剧场、三套护眼主题与 AI Agent 定制指南。',
})

const agentPromptRecipes = [
  {
    id: 'dict',
    title: '1. 让 AI 帮我配一本专属词库',
    tag: '词库扩展',
    prompt:
      '请先读取 AGENTS.md 和 docs/agent/dicts.md，围绕“计算机保研英语面试与高频项目表达”为我创建一本 30 词的词库，写入 dicts/en/word/ 并登记到 list/word.local.json，然后运行 validate-custom 校验脚本确认无误。',
  },
  {
    id: 'scene',
    title: '2. 让 AI 帮我写一幕个人情景剧场',
    tag: '情景创作',
    prompt:
      '请先读取 AGENTS.md 和 docs/agent/scenes.md，以“图书馆插座位被强占”为主题在 custom_scenes.json 新增一幕 4 轮情景剧场，署名写我的名字，提供冷静/反讽/硬气三档回应、意译+直译对比、句式公式卡片与 3 个结局，并运行 validate-custom 校验通过。',
  },
  {
    id: 'setting',
    title: '3. 让 AI 用大白话帮我调好全部设置',
    tag: '偏好调优',
    prompt:
      '请先读取 AGENTS.md 和 docs/agent/settings.md，帮我修改 config/user-settings.json：切换为柔雾深炭护眼主题、开启说文构词与情景句式公式、默认关闭文章行间微注、单词字号调大到 54，记得更新 _revision 并运行 validate-custom 校验。',
  },
]

const copiedRecipeId = ref<string | null>(null)
let copyResetTimer: ReturnType<typeof setTimeout> | null = null

onUnmounted(() => {
  if (copyResetTimer) {
    clearTimeout(copyResetTimer)
    copyResetTimer = null
  }
})

function markCopied(recipeId: string) {
  copiedRecipeId.value = recipeId
  if (copyResetTimer) clearTimeout(copyResetTimer)
  copyResetTimer = setTimeout(() => {
    copiedRecipeId.value = null
    copyResetTimer = null
  }, 1500)
}

async function copyAgentPrompt(recipeId: string, promptText: string) {
  try {
    if (navigator?.clipboard?.writeText) {
      await navigator.clipboard.writeText(promptText)
      markCopied(recipeId)
      Toast.success('已复制示例指令，直接粘贴发给你的 AI Agent 即可')
      return
    }
  } catch {
    // fallback below
  }
  const textarea = document.createElement('textarea')
  textarea.value = promptText
  textarea.style.position = 'fixed'
  textarea.style.opacity = '0'
  document.body.appendChild(textarea)
  textarea.select()
  document.execCommand('copy')
  document.body.removeChild(textarea)
  markCopied(recipeId)
  Toast.success('已复制示例指令，直接粘贴发给你的 AI Agent 即可')
}
</script>

<template>
  <BasePage>
    <div class="help-page">
      <header class="help-header">
        <div>
          <h1>使用帮助与常见问题</h1>
          <p class="help-subtitle">
            专注说文构词、语境微注与情绪情景实战 · 全部数据默认保存在本地，无账号强制、无弹窗推广、无行为追踪
          </p>
        </div>
        <div class="help-quick-links">
          <RouterLink to="/setting?tab=data" class="help-pill-link">数据导出与恢复</RouterLink>
          <RouterLink to="/setting?tab=about" class="help-pill-link">关于与更新记录</RouterLink>
        </div>
      </header>

      <section class="help-section">
        <div class="help-section-title">核心模块用法</div>
        <div class="help-section-card">
          <Collapse
            q="单词模块：说文构词、同组词拓展与复习节奏怎么调？"
            :a="[
              '核心义优先：默认以大字展示最常用义，低频或偏门延伸义自动折叠；如需一次看全，可在「设置 → 单词设置」中开启“总是展开全部次要释义”。',
              '说文与同族线索：释义下方会平铺展示词根拆解、核心画面与跨词书同族词，点击同族词即可弹出即时查词浮层，不打断当前节奏。',
              '默写不剧透线索：在闭眼/默写阶段仍可查看概念与语素含义提示（不暴露英文拼写），也可按需在设置中关闭。',
              '精简记忆流与复习比：智能模式默认使用「跟写 + 默认 5 词乱序即拼（支持 3 / 5 / 7 / 10 词可调）+ 最终默写」；复习词比例、跟写遍数和“无到期词时随机复习”均可到「设置 → 单词设置 / 记忆曲线」调节。',
            ]"
          />

          <div class="help-divider"></div>

          <Collapse
            q="文章模块：行间微注、点词查词与原声音频在哪控制？"
            :a="[
              '行间生僻词微注：阅读与打字时，长难词上方会自动浮现淡色小字释义（默写模式或代码类文章自动隐藏）；默认「标准辅助」仅过滤约 600 个基础常用词，贴合初中+阅读，可在「设置 → 文章设置」切换高频全注或仅进阶词。',
              '查词与右键菜单：任意点击英文单词即可弹出释义并跟读；右键单词或句子可从当前词开始练习、单独朗读或加入收藏词书。',
              '原声音频与功能按钮：为避免底部工具栏遮挡正文，文章练习的功能键（目录、默写、译文、下句、重播、练习设置）全部收纳在左侧边栏下方；若当前文章自带原声音频，点击左侧「音频」按钮即可按需展开或收起悬浮音频条。',
            ]"
          />

          <div class="help-divider"></div>

          <Collapse
            q="场景模块：校园情景剧场与情绪词典怎么玩出最大价值？"
            :a="[
              '三大练习模式 + 灵活节奏控制：支持「跟打」「挖空」与「盲打」三种强度；不想逐字慢打时，可直接点选项右上角「直发」或按 Alt+1~4 / Ctrl+Enter 跳过打字推进剧情；选错语气可按 Ctrl+Z「撤回上轮」，或直接点击右侧竖排进度条上已完成的圆角胶囊节点退回那一轮重选。',
              '可泛化句式骨架 + 词注 + 双译：每条表达除了避坑对比，还拆出「公式」句型骨架（如 Fuck + [借口/规则] / Forget + [借口]）、安全降级写法和 2 组换词套用例句；并附带极浅单词微注、“意译 + 直译”双语对照及全站点击单词查词，可在左侧边栏功能区或就地「情景设置」弹窗随时开关。',
              '多轮情绪博弈与动态结局：每个场景含 4–5 轮交互，系统会根据当前“火药味”与“主动权”推进剧情并给出多种结局——并非所有冲突都能和气收场，敢怼或失控也有对应分支。',
              '情绪词典与素材本：实战结束后的地道表达（含公式骨架与换词套用）会自动收录进「我的素材本」，支持设为重点与反复速刷；也可以随时从「情绪词典」入口单刷脏话分寸与高频情绪短语。',
            ]"
          />
        </div>
      </section>

      <section class="help-section">
        <div class="help-section-title">护眼主题与沉浸界面</div>
        <div class="help-section-card">
          <Collapse
            q="三套纸墨护眼配色有什么区别，如何切换？"
            :a="[
              '护眼灰绿（默认）：低饱和鼠尾草豆沙绿纸底配深林青字，适合白天自然光下长时段刷词精读。',
              '暖纸白：微暖米白纸张配深碳墨字，消除纯白 #FFFFFF 长时间注视导致的眩光。',
              '柔雾深炭：低对比暖灰深炭配柔雾灰白文字，夜灯环境不刺眼、不泛光晕。',
              '切换方式：点击学习主页面右上角主题图标、按快捷键（默认 Ctrl+Q），或前往「设置 → 外观与通用」随时切换。',
            ]"
          />

          <div class="help-divider"></div>

          <Collapse
            q="如何跳过欢迎页直接学习，或随时回到极简欢迎页？"
            :a="[
              '默认设置是「继续上次学习」，每次打开 TypeScene 会直接跳转回你上次停留的单词、文章或场景主页。',
              '如果你想改成固定进入某一个模块，或每次都先看极简欢迎页，可前往「设置 → 外观与通用 → 启动页偏好」切换。',
              '在任何页面点击左侧导航栏左上角的 t_ TypeScene 标志，都可随时返回欢迎页。',
            ]"
          />

          <div class="help-divider"></div>

          <Collapse
            q="练习界面右侧进度条怎么隐藏，学习计时怎么暂停？"
            :a="[
              '单词练习与文章练习现在采用同一套沉浸布局：功能按键统一落在左侧导航栏「设置」上方，右侧边保留极简竖排进度条，不再出现常驻底部大框遮挡内容。',
              '想进一步腾出视口，可按「显隐进度条」快捷键（可在「设置 → 快捷键」查看或修改）一键收起右侧进度条。',
              '点击右侧进度条底部的分钟数即可暂停/恢复当前练习计时。',
            ]"
          />
        </div>
      </section>

      <section class="help-section">
        <div class="help-section-title">输入与音频排查</div>
        <div class="help-section-card">
          <Collapse q="无法输入，按下键盘没有反应？">
            <ConflictNoticeText type="keyboard" />
          </Collapse>

          <div class="help-divider"></div>

          <Collapse q="按退格/删除键却返回了上一页？">
            <ConflictNoticeText type="del" />
          </Collapse>

          <div class="help-divider"></div>

          <Collapse
            q="单词发音、TTS 音色、文章朗读和按键音效在哪里调整？"
            :a="[
              '在「设置 → 声音与音效」可以调节全局总音量与总倍速，也可展开分别微调单词、例句、文章朗读、键盘音效与对错提示音。',
              '练习单词或文章时，无需离开当前进度，直接点击左侧边栏功能区中的「音效」或「练习设置」即可就地弹窗修改。',
              '若例句朗读没有声音，请检查「声音与音效 → 单词与例句发音 → TTS 语音」中是否选中了可用的本地英文语音。',
            ]"
          />

          <div class="help-divider"></div>

          <Collapse
            q="能否创建个人词典、导入词表或添加自定义文章？"
            :a="[
              '自定义词典：进入「单词」页面点击「创建个人词典」，在详情页即可单个添加单词或按 xlsx 模板批量导入。',
              '自定义书籍与文章：进入「文章」页面点击「创建个人书籍」，进入书籍管理页即可粘贴长文并一键分句。',
            ]"
          />
        </div>
      </section>

      <section class="help-section">
        <div class="help-section-title">用你自己的 AI Agent 定制 TypeScene</div>
        <div class="help-section-card help-agent-card">
          <p class="help-agent-intro">
            TypeScene 不内置需要填 API Key 的聊天框，而是在根目录准备了一套专供外部 AI Agent（如
            <strong>Claude Code、Cursor、Codex、Antigravity、Gemini CLI</strong>）阅读的定制说明书（<code>AGENTS.md</code>、<code>docs/agent/</code> 与零依赖校验脚本）。把 TypeScene 文件夹交给你的 AI，下面这 3 条指令可直接复制使用，改完刷新页面即可热生效：
          </p>
          <div class="help-agent-grid">
            <div v-for="recipe in agentPromptRecipes" :key="recipe.id" class="agent-recipe-item">
              <div class="agent-recipe-head">
                <span class="agent-recipe-title">{{ recipe.title }}</span>
                <div class="agent-recipe-actions">
                  <span class="agent-recipe-tag">{{ recipe.tag }}</span>
                  <BaseButton size="small" type="info" @click="copyAgentPrompt(recipe.id, recipe.prompt)">
                    {{ copiedRecipeId === recipe.id ? '已复制 ✓' : '复制指令' }}
                  </BaseButton>
                </div>
              </div>
              <p class="agent-recipe-prompt">{{ recipe.prompt }}</p>
            </div>
          </div>
        </div>
      </section>

      <section class="help-section">
        <div class="help-section-title">本地数据、便携版与开源说明</div>
        <div class="help-section-card">
          <Collapse
            q="是否完全免费、无广告？为什么我的学习数据都在本地？"
            :a="[
              'TypeScene 完全免费开源，没有任何付费解锁、会员弹窗、公众号/群聊导流或第三方访问统计脚本。',
              '所有词书进度、FSRS 记忆曲线参数、情景剧场结局解锁与素材本全部保存在当前设备浏览器的 IndexedDB 与 localStorage 中，断网也能正常刷词和情景实战。',
            ]"
          />

          <div class="help-divider"></div>

          <Collapse
            q="如何防止学习记录丢失，以及在多台电脑之间迁移数据？"
            :a="[
              '正常情况下进度会长期保存在当前浏览器中（应用已自动向浏览器申请持久化存储保护，更新版本或重启电脑都不会丢失）。',
              '但请避开几种常见清理场景：浏览器清缓存时勾选“Cookie 和其他网站数据”、在无痕/隐私窗口关闭浏览器，或苹果 Safari / iOS 未添加到主屏幕（PWA）且超过 7 天未打开，均可能导致本地存储被系统回收。',
              '网页版与 Windows 便携版导出的 .zip 备份完全互通。你可以在「设置 → 数据与备份」随时查看本地存储状态、上次备份时间，并一键导出或导入恢复。',
            ]"
          />

          <div class="help-divider"></div>

          <Collapse
            q="Windows 便携版、网页 PWA 与平板外接键盘有什么注意事项？"
            :a="[
              'Windows 便携版（TypeScene.exe）：双击即可在本地起服务并打开浏览器，系统托盘支持一键打开或退出；请不要随意删除同目录下的 app 文件夹。',
              'PWA 与平板使用：浏览器打开后可安装为桌面应用离线使用；平板连接实体蓝牙键盘即可练习，Android 平板建议在浏览器开启“桌面版网站”模式以获得完整快捷键支持。',
            ]"
          />

          <div class="help-divider"></div>

          <Collapse q="关于 TypeScene 与 GNU GPL v3.0 开源协议">
            <div class="help-about-body">
              <p>
                <strong>TypeScene</strong> 基于
                <a :href="UPSTREAM_GITHUB" target="_blank" rel="noopener noreferrer">zyronon/TypeWords</a>
                深度重构与再设计，继续遵循 <strong>GNU GPL v3.0</strong> 开源协议自由使用与修改。
              </p>
              <p>
                你可以在 <RouterLink to="/setting?tab=about">设置 → 关于</RouterLink> 查看完整特性说明与重构日志，或回到
                <RouterLink to="/?welcome=1">极简欢迎页</RouterLink>。
              </p>
            </div>
          </Collapse>
        </div>
      </section>
    </div>
  </BasePage>
</template>

<style scoped lang="scss">
.help-page {
  width: 100%;
  max-width: 52rem;
  margin: 0 auto;
  padding: 0.5rem 0 2.5rem;
  color: var(--color-main-text);
}

.help-header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: flex-end;
  gap: 1rem;
  padding-bottom: 1.15rem;
  margin-bottom: 1.5rem;
  border-bottom: 1px solid var(--color-line);

  h1 {
    margin: 0 0 0.35rem;
    font-size: 1.55rem;
    font-weight: 700;
    color: var(--color-article);
    letter-spacing: -0.02em;
  }
}

.help-subtitle {
  margin: 0;
  font-size: 0.9rem;
  color: var(--color-sub-text);
  line-height: 1.6;
}

.help-quick-links {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.help-pill-link {
  display: inline-flex;
  align-items: center;
  padding: 0.38rem 0.78rem;
  border-radius: 0.5rem;
  border: 1px solid var(--color-line);
  background: var(--color-card-bg);
  color: var(--color-main-text);
  font-size: 0.84rem;
  text-decoration: none;
  transition:
    border-color 0.15s ease,
    background-color 0.15s ease;

  &:hover {
    border-color: var(--color-select-bg);
    background: var(--color-third);
  }
}

.help-section {
  margin-bottom: 1.5rem;
}

.help-section-title {
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--color-sub-text);
  letter-spacing: 0.03em;
  margin: 0 0 0.5rem 0.25rem;
}

.help-section-card {
  background: var(--color-card-bg);
  border: 1px solid var(--color-line);
  border-radius: 0.75rem;
  padding: 0.25rem 1.15rem;

  :deep(.qa-item) {
    margin: 0.85rem 0;

    header {
      font-size: 1rem;
      font-weight: 600;
      color: var(--color-main-text);
      line-height: 1.5;
    }

    .content {
      margin-top: 0.65rem;
      font-size: 0.92rem;
      line-height: 1.7;
      color: var(--color-sub-text);

      p {
        margin: 0.35rem 0;
      }
    }
  }
}

.help-divider {
  border-bottom: 1px solid var(--color-line);
}

.help-about-body {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  padding-bottom: 0.25rem;

  p {
    margin: 0;
  }
}

.help-agent-card {
  padding: 1rem 1.15rem 1.15rem;
}

.help-agent-intro {
  margin: 0 0 0.85rem;
  font-size: 0.88rem;
  line-height: 1.65;
  color: var(--color-sub-text);

  code {
    padding: 0.08rem 0.35rem;
    border-radius: 0.28rem;
    background: var(--color-second);
    color: var(--color-main-text);
    font-size: 0.82rem;
  }
}

.help-agent-grid {
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
}

.agent-recipe-item {
  padding: 0.72rem 0.85rem;
  border-radius: 0.55rem;
  border: 1px solid var(--color-line);
  background: var(--color-second);
}

.agent-recipe-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  margin-bottom: 0.4rem;
}

.agent-recipe-title {
  font-size: 0.9rem;
  font-weight: 600;
  color: var(--color-main-text);
}

.agent-recipe-actions {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
}

.agent-recipe-tag {
  font-size: 0.72rem;
  color: var(--color-sub-text);
  padding: 0.1rem 0.4rem;
  border-radius: 0.3rem;
  border: 1px solid var(--color-line);
  background: var(--color-card-bg);
}

.agent-recipe-prompt {
  margin: 0;
  font-size: 0.82rem;
  line-height: 1.58;
  color: var(--color-font-2);
  user-select: text;
}
</style>
