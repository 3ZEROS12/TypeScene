<script setup lang="ts">
import { UPSTREAM_GITHUB } from '@/core/config/env.ts'

const milestones = [
  {
    tag: 'v1.5 · 深度质检与双译词注',
    title: '情景剧场双语直译、全站查词、深色统一与备份离线闭环',
    items: [
      '校园情景剧场上线 285 句“地道意译 + 逐字直译”双语对照与上下文智能词性消歧的单词浅色微注，并打通情景页与素材本点击即查词',
      '设置页恢复 9 项直达分区（含新增「情景设置」与默认侧边栏展开/首条例句开关），彻底修复 Switch 开关文字与圆钮重叠',
      '数据导出与恢复现已完整包含情景解锁结局、练习模式与个人素材本；补齐 PWA 离线 Service Worker 与音频短语编码回退机制',
      '全面清除残留外部导流窗口并统一单词/文章主页、结算卡与进度条的深色护眼主题对比度，同步校准帮助文档指引',
    ],
  },
  {
    tag: 'v1.4 · 统一体验',
    title: '文章与单词统一沉浸栏 & 帮助/设置精简重构',
    items: [
      '文章练习界面对齐单词模块：去除常驻底部栏与右侧溢出，控制按钮收入左侧边栏，右上角按需展开文章原声音频条，右侧保留可折叠竖排进度条',
      '重写帮助页面，聚焦说文构词、行间微注、情景剧场与本地数据防丢失',
      '将设置页按「基础 / 学习模块 / 系统」三大区块直观分组，并归拢旧版同步与兼容工具',
    ],
  },
  {
    tag: 'v1.3 · 品牌独立',
    title: 'TypeScene（type___）视觉系统、三套护眼配色与双端封装',
    items: [
      '上线暖纸白（默认）、护眼灰绿与柔雾深炭三套低对比护眼配色，消除夜间眩光',
      '极简 type___ 欢迎页支持跳过启动直达上次学习模块，并完全移除弹窗、网盘与统计脚本',
      '新增 GitHub Pages 自动部署流程与 Windows 单文件免环境便携包',
    ],
  },
  {
    tag: 'v1.2 · 语境阅读',
    title: '文章行间生僻词微注与全局点击查词',
    items: [
      '长难词上方淡色标注核心中文义，辅助连贯阅读不抢正文视线',
      '任意点击文章、释义与情景对话中的英文单词即可即时查词与发音',
    ],
  },
  {
    tag: 'v1.1 · 情景实战',
    title: '校园情景剧场 & 情绪词典 & 个人素材本',
    items: [
      '支持跟打 / 挖空 / 盲打三种递进训练，含 Tab 偷看、Esc 重选与 4–5 轮动态多结局',
      '上线分级情绪词典与我的素材本，打通高频地道口语表达积累闭环',
    ],
  },
  {
    tag: 'v1.0 · 说文联动',
    title: '5,514 条说文构词拆解 & 跨词书同族拓展',
    items: [
      '核心常用义大字突出、生僻延伸义折叠收起，释义区直接平铺展示词根拆解与核心画面',
      '跨词书自动匹配同族关联词，配合精简说文记忆流减少重复机械打字',
    ],
  },
]
</script>

<template>
  <div class="ts-log-list">
    <div v-for="m in milestones" :key="m.tag" class="ts-log-card">
      <div class="ts-log-head">
        <span class="ts-log-tag">{{ m.tag }}</span>
        <span class="ts-log-title">{{ m.title }}</span>
      </div>
      <ul>
        <li v-for="item in m.items" :key="item">{{ item }}</li>
      </ul>
    </div>

    <div class="ts-log-upstream">
      基础打字练习引擎与 FSRS 调度核心承袭自开源项目
      <a :href="UPSTREAM_GITHUB" target="_blank" rel="noopener noreferrer">zyronon/TypeWords</a>
      （GNU GPL v3.0），上游历史变更可在原仓库发布记录中查阅。
    </div>
  </div>
</template>

<style scoped lang="scss">
.ts-log-list {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.ts-log-card {
  border: 1px solid var(--color-line);
  background: var(--color-second);
  border-radius: 0.65rem;
  padding: 0.75rem 0.95rem;

  ul {
    margin: 0.45rem 0 0;
    padding-left: 1.15rem;
    font-size: 0.85rem;
    color: var(--color-sub-text);
    line-height: 1.65;
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
  }
}

.ts-log-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}

.ts-log-tag {
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--color-article);
  background: var(--color-card-active);
  border: 1px solid var(--color-line);
  border-radius: 0.35rem;
  padding: 0.08rem 0.45rem;
}

.ts-log-title {
  font-size: 0.92rem;
  font-weight: 600;
  color: var(--color-main-text);
}

.ts-log-upstream {
  font-size: 0.82rem;
  color: var(--color-sub-text);
  line-height: 1.6;
  padding: 0.25rem 0.15rem 0;
}
</style>
