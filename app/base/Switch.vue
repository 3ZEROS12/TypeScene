<script setup lang="ts">
import { ref, computed, watch } from 'vue'

interface IProps {
  modelValue: boolean
  disabled?: boolean
  width?: number // 开关宽度，默认 40px
  activeText?: string // 开启状态显示文字
  inactiveText?: string // 关闭状态显示文字
  type?: 'primary' | 'info'
}

const props = withDefaults(defineProps<IProps>(), {
  activeText: '开',
  inactiveText: '关',
  type: 'primary',
})

const emit = defineEmits(['update:modelValue', 'change'])

const isChecked = ref(props.modelValue)

watch(
  () => props.modelValue,
  val => {
    isChecked.value = val
  }
)

const toggle = () => {
  if (props.disabled) return
  isChecked.value = !isChecked.value
  emit('update:modelValue', isChecked.value)
  emit('change', isChecked.value)
}

const onKeydown = (e: KeyboardEvent) => {
  if (e.code === 'Space' || e.key === ' ') {
    e.preventDefault()
    toggle()
  }
}

const switchWidth = computed(() => props.width ?? 48)
const switchHeight = computed(() => Math.max(20, Math.round(switchWidth.value / 2)))
const ballSize = computed(() => Math.max(14, switchHeight.value - 6))
</script>

<template>
  <div
    class="switch"
    :class="{ checked: isChecked, disabled: disabled, [type]: true }"
    :tabindex="disabled ? -1 : 0"
    role="switch"
    :aria-checked="isChecked"
    @click="toggle"
    @keydown="onKeydown"
    :style="{ width: switchWidth + 'px', height: switchHeight + 'px', borderRadius: switchHeight + 'px' }"
  >
    <transition name="fade">
      <span class="text left" v-if="isChecked && activeText">{{ activeText }}</span>
    </transition>
    <div
      class="ball"
      :style="{
        width: ballSize + 'px',
        height: ballSize + 'px',
        transform: isChecked
          ? 'translate(' + (switchWidth - ballSize - 3) + 'px, -50%)'
          : 'translate(3px, -50%)',
      }"
    ></div>
    <transition name="fade">
      <span class="text right" v-if="!isChecked && inactiveText">{{ inactiveText }}</span>
    </transition>
  </div>
</template>

<style scoped lang="scss">
.switch {
  box-sizing: border-box;
  display: inline-flex;
  align-items: center;
  cursor: pointer;
  user-select: none;
  outline: none;
  position: relative;
  flex-shrink: 0;
  border: 1px solid transparent;
  transition:
    background-color 0.22s ease,
    border-color 0.22s ease;

  .ball {
    position: absolute;
    left: 0;
    top: 50%;
    border-radius: 9999px;
    background: #fff;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.16);
    transition: transform 0.22s ease;
  }

  .text {
    position: absolute;
    top: 50%;
    transform: translateY(-50%);
    font-size: 11px;
    line-height: 1;
    font-weight: 500;
    pointer-events: none;
    user-select: none;

    &.left {
      left: 7px;
    }

    &.right {
      right: 7px;
    }
  }

  &.primary {
    background: var(--color-third);
    border-color: var(--color-line);

    .ball {
      background: #fff;
    }

    .text {
      color: var(--color-sub-text);
    }

    &.checked {
      background: var(--btn-primary);
      border-color: var(--btn-primary);

      .text {
        color: #fff;
      }
    }
  }

  &.info {
    background: var(--color-card-bg);
    border-color: var(--color-line);

    .ball {
      background: var(--color-third);
    }

    .text {
      color: var(--color-sub-text);
    }

    &.checked {
      background: var(--btn-primary);
      border-color: var(--btn-primary);

      .ball {
        background: #fff;
      }

      .text {
        color: #fff;
      }
    }
  }

  &.disabled {
    cursor: not-allowed;
    opacity: 0.6;
  }
}
</style>
