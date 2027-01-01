import type {GlassEngine, GlassView, Rgba} from './engine'

/** Polling completion does not wait for the driver as LINK_STATUS can. */
export function programComplete(gl: WebGL2RenderingContext, program: WebGLProgram,
                                parallel: KHR_parallel_shader_compile): Promise<boolean> {
  return new Promise(resolve => {
    const poll = () => {
      if (gl.isContextLost()) return resolve(false)
      if (gl.getProgramParameter(program, parallel.COMPLETION_STATUS_KHR)) return resolve(true)
      requestAnimationFrame(poll)
    }
    requestAnimationFrame(poll)
  })
}

/** Keep mounted views registered while CSS supplies the pre-render appearance. */
export function deferredEngine(starting: Promise<GlassEngine | null>,
                               color: (css: string) => Rgba,
                               failed: () => void): GlassEngine {
  let backend: GlassEngine | null = null
  let broken = false
  let prepare = false
  const views = new Set<GlassView>()
  const drivers = new Set<{step: (dt: number) => boolean; stop?: () => void}>()
  void starting.catch(error => {
    console.warn('[liquid-glass] initialization failed', error)
    return null
  }).then(ready => {
    backend = ready
    if (!ready) {
      broken = true
      for (const view of views) view.lost()
      views.clear()
      drivers.clear()
      failed()
      return
    }
    if (prepare) ready.prepare()
    for (const view of views) ready.add(view)
    views.clear()
    for (const driver of drivers) driver.stop = ready.drive(driver.step)
    drivers.clear()
    ready.wake()
  })
  return {
    add(view) { if (backend) backend.add(view); else if (!broken) views.add(view) },
    remove(view) { views.delete(view); backend?.remove(view) },
    prepare() { prepare = true; backend?.prepare() },
    wake() { backend?.wake() },
    light(view, how) { backend?.light(view, how) },
    lit(view) { return backend?.lit(view) ?? false },
    resolveColor(css) { return backend ? backend.resolveColor(css) : color(css) },
    drive(step) {
      if (backend) return backend.drive(step)
      if (broken) return () => {}
      const driver: {step: (dt: number) => boolean; stop?: () => void} = {step}
      drivers.add(driver)
      return () => { drivers.delete(driver); driver.stop?.() }
    },
  }
}
