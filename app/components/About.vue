<script setup lang="ts">
import { APP_NAME, UPSTREAM_GITHUB, UPSTREAM_NAME } from '@/core/config/env.ts'
import { withAppBaseURL } from '@/core/utils/base-url.ts'
</script>

<template>
  <div class="about-editorial">
    <div class="about-hero">
      <div class="about-brand-line">
        <span class="about-code">type___</span>
        <h1>{{ APP_NAME }}</h1>
        <img
          :src="withAppBaseURL('/imgs/brand/pixel-rose.png')"
          alt=""
          aria-hidden="true"
          class="about-rose-mark"
        />
      </div>
      <p class="about-lead">
        面向长时间阅读与输入打磨的纸墨护眼英语学习工具。去掉营销弹窗、网盘导流与追踪脚本，专注把词汇理解、文章语境和真实情绪表达做深。
      </p>
    </div>

    <div class="about-grid">
      <div class="about-block">
        <div class="about-block-title">核心重构</div>
        <ul>
          <li><strong>三套护眼配色</strong>：护眼灰绿（默认）、暖纸白与低对比柔雾深炭，减少长时间刷词刺眼感。</li>
          <li><strong>FSRS-6 科学记忆曲线 + 持久真乱序</strong>：按天稳定调度、防雪崩抖动与 7 天复习看板，刷新不还原词序。</li>
          <li><strong>说文构词联动</strong>：5,514 条词根词缀拆解、跨词书同族线索提示，以及核心释义优先展示。</li>
          <li><strong>行间生僻词微注</strong>：文章练习在长难词上方淡色标注释义，不打断行文视线。</li>
          <li><strong>情景剧场 + 情绪词典</strong>：4–5 轮分支对话与动态结局判定，配合地道口语输出词表。</li>
        </ul>
      </div>

      <div class="about-block">
        <div class="about-block-title">开源协议与致谢</div>
        <p class="about-meta">
          <strong>{{ APP_NAME }}</strong> 基于开源项目
          <a :href="UPSTREAM_GITHUB" target="_blank" rel="noopener noreferrer">{{ UPSTREAM_NAME }}</a>
          （作者：zyronon）深度重构而来，继续遵循 <strong>GNU GPL v3.0</strong> 协议自由使用与传播。
        </p>
        <p class="about-meta">
          所有词书进度、情景素材本与主题偏好均默认保存在你的本地设备中，不采集行为统计，不弹广告或外部引流窗口。
        </p>
        <div class="about-links">
          <RouterLink to="/help" class="about-link-btn">常见问题与防丢失说明</RouterLink>
          <RouterLink to="/?welcome=1" class="about-link-btn">查看极简欢迎页</RouterLink>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped lang="scss">
.about-editorial {
  width: 100%;
  max-width: 44rem;
  color: var(--color-main-text);
  line-height: 1.7;
}

.about-hero {
  padding-bottom: 1.25rem;
  border-bottom: 1px solid var(--color-line);
}

.about-brand-line {
  display: flex;
  align-items: baseline;
  gap: 0.75rem;
  margin-bottom: 0.5rem;

  h1 {
    margin: 0;
    font-size: 1.65rem;
    font-weight: 700;
    color: var(--color-article);
    letter-spacing: -0.02em;
  }
}

.about-code {
  font-family: var(--word-font-family);
  font-size: 0.95rem;
  color: var(--color-select-bg);
  background: var(--color-card-active);
  border: 1px solid var(--color-line);
  padding: 0.12rem 0.55rem;
  border-radius: 0.4rem;
}

.about-rose-mark {
  width: 24px;
  height: 24px;
  object-fit: contain;
  image-rendering: pixelated;
  margin-left: 0.15rem;
}

.about-lead {
  margin: 0;
  color: var(--color-sub-text);
  font-size: 0.95rem;
}

.about-grid {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
  margin-top: 1.25rem;
}

.about-block {
  padding: 1rem 1.15rem;
  border: 1px solid var(--color-line);
  border-radius: 0.75rem;
  background: var(--color-card-bg);

  ul {
    margin: 0;
    padding-left: 1.15rem;
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
    font-size: 0.92rem;
  }
}

.about-block-title {
  font-size: 0.95rem;
  font-weight: 700;
  color: var(--color-article);
  margin-bottom: 0.6rem;
}

.about-meta {
  margin: 0 0 0.6rem;
  font-size: 0.92rem;
}

.about-links {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
  margin-top: 0.85rem;
}

.about-link-btn {
  display: inline-flex;
  align-items: center;
  padding: 0.4rem 0.8rem;
  border-radius: 0.5rem;
  border: 1px solid var(--color-line);
  background: var(--color-second);
  color: var(--color-main-text);
  font-size: 0.85rem;
  transition: border-color 0.15s ease, background-color 0.15s ease;

  &:hover {
    border-color: var(--color-select-bg);
    background: var(--color-third);
  }
}
</style>
