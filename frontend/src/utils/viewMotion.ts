import { gsap } from 'gsap'
import { onBeforeUnmount, onMounted, ref } from 'vue'

export const MOTION_ALLOWED = '(prefers-reduced-motion: no-preference)'

type Select = (selector: string) => HTMLElement[]
type Animate = (select: Select) => void

export function useViewMotion(enter?: Animate) {
  const motionRoot = ref<HTMLElement | null>(null)
  let media: ReturnType<typeof gsap.matchMedia> | undefined
  let enabled = false
  let update: gsap.Context | undefined

  const select: Select = selector => Array.from(motionRoot.value?.querySelectorAll<HTMLElement>(selector) ?? [])

  onMounted(() => {
    const root = motionRoot.value
    if (!root) return
    media = gsap.matchMedia(root)
    media.add(MOTION_ALLOWED, () => {
      enabled = true
      enter?.(select)
      return () => {
        enabled = false
        update?.revert()
        update = undefined
      }
    })
  })

  onBeforeUnmount(() => media?.revert())

  function animate(run: Animate) {
    if (!enabled) return
    update?.revert()
    update = gsap.context(() => run(select))
  }

  return { motionRoot, animate }
}
